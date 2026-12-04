#!/usr/bin/env python3
"""Export every current speech the app serves as JSON Lines, one speech per line.

    uv run python scripts/export_transcripts.py                  # from Neon (production)
    uv run python scripts/export_transcripts.py --source local   # from this Mac's database
    uv run python scripts/export_transcripts.py --output FILE

Each line:

    {"id": "2021-s045-p0123-r2", "date": "2023-03-14", "term": 9, "session": 45,
     "agenda_item": "Státní rozpočet 2024", "bill": "488", "speaker": "Jan Novák",
     "speaker_id": 1234, "party": "ANO", "role": "poslanec", "authorization": "unchecked",
     "text": "…", "url": "https://www.psp.cz/…#r2"}

- id: psp.cz term year (2021 for the 9th term, 2025 for the 10th; sitting numbers
  restart each term), sitting, transcript page and the speech's anchor on that page
  (one page holds several speeches). Stable across exports.
- text: the stored transcript, verbatim, including stenographers' notes such as
  "(Potlesk.)"; paragraphs are separated by a blank line.
- term: electoral term number (9, 10, …), not the term's starting year.
- bill: the agenda item's Bill.number as a string, or null when there is no bill.
- speaker_id: Person.id, the original psp.cz open-data id_osoba, or null when unknown.
- authorization: SpeechRevision.stage mapped from draft/edited/final to
  unchecked/corrected/authorized. For speeches spanning pages, this is the least
  final constituent page, as stored by the importer.
- agenda_item, party and role are null when unknown. party is the speaker's club
  on that day, role the speaker's function as printed before the name.

All current revisions (retired_at IS NULL) are read in one consistent, read-only
database snapshot, in order of date, term ID, sitting, page and numeric anchor.
Duplicate exported IDs abort the export and report the offending ID.

FILE.meta.json accompanies FILE with exported_at (export start, UTC), source
(production/local), git_commit (with -dirty for staged, unstaged or untracked
changes), speech_count, date_range (first/last non-null ISO dates, or null),
counts_by_term, counts_by_authorization and sha256 of the exact UTF-8 JSONL bytes,
computed during writing. Both files are prepared before publication and each is
replaced atomically. Connection strings are never printed, including on failure.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from dotenv import dotenv_values
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from rozprava import models
from rozprava.queries import common
from rozprava.settings import Settings

ROOT = Path(__file__).resolve().parent.parent
SR = models.SpeechRevision
AUTHORIZATION = {"draft": "unchecked", "edited": "corrected", "final": "authorized"}


class DuplicateSpeechIDError(ValueError):
    """Two current revisions would produce the same exported ID."""


@dataclass(frozen=True)
class ExportSummary:
    count: int
    first: dt.date | None
    last: dt.date | None
    by_term: dict[int, int]
    by_authorization: dict[str, int]
    sha256: str


def git_commit() -> str:
    """Identify this checkout, regardless of the caller's working directory."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    commit = git("rev-parse", "--verify", "HEAD")
    dirty = git("status", "--porcelain", "--untracked-files=normal")
    return commit + ("-dirty" if dirty else "")


def database_url(source: str) -> str:
    if source == "local":
        url = Settings().database_url
    else:
        env = ROOT / ".env.production"
        value = dotenv_values(env).get("DATABASE_URL") if env.exists() else None
        url = Settings(database_url=value, _env_file=None).database_url if value else None
    if not url:
        raise SystemExit(f"No DATABASE_URL for the {source} database.")
    return url


def role_of(label: str | None, name: str | None) -> str | None:
    """'Ministr kultury ČR Martin Baxa' -> 'ministr kultury ČR'; None if the label does
    not end with the speaker's name (or there is no label)."""
    if not label or not name or not label.endswith(name):
        return None
    role = label[: -len(name)].strip()
    return role[:1].lower() + role[1:] if role else None


def export(session: Session, out: BinaryIO) -> ExportSummary:
    terms = {t.id: t for t in session.scalars(select(models.Term))}
    people = {p.id: p for p in session.scalars(select(models.Person))}
    bills = {b.id: b for b in session.scalars(select(models.Bill))}
    items = {i.id: i for i in session.scalars(select(models.AgendaItem))}
    clubs = common.Clubs(session)
    rows = session.execute(
        select(
            SR.date,
            SR.term_id,
            SR.person_id,
            SR.label,
            SR.agenda_item_id,
            SR.text,
            SR.stage,
            models.Speech.sitting_number,
            models.Speech.page,
            models.Speech.anchor,
        )
        .join(models.Speech, models.Speech.id == SR.speech_id)
        .where(SR.retired_at.is_(None))
        .order_by(SR.date, SR.term_id, models.Speech.sitting_number, models.Speech.page)
        .order_by(models.Speech.anchor)  # SmallInteger: r2 sorts before r10.
        .execution_options(yield_per=2000)
    )
    count, first, last = 0, None, None
    seen: set[str] = set()
    by_term: Counter[int] = Counter()
    by_authorization: Counter[str] = Counter(dict.fromkeys(AUTHORIZATION.values(), 0))
    digest = hashlib.sha256()
    for date, term_id, person_id, label, item_id, text, stage, sitting, page, anchor in rows:
        term = terms[term_id]
        person = people.get(person_id) if person_id else None
        name = f"{person.forename} {person.surname}" if person else None
        item = items.get(item_id) if item_id else None
        bill = bills.get(item.bill_id) if item and item.bill_id else None
        agenda = common.agenda_view(item, bill, term.number)
        speech_id = f"{term.year}-s{sitting:03d}-p{page:04d}-r{anchor}"
        if speech_id in seen:
            raise DuplicateSpeechIDError(f"Duplicate speech ID: {speech_id}")
        seen.add(speech_id)
        authorization = AUTHORIZATION[stage]
        record = {
            "id": speech_id,
            "date": date.isoformat() if date else None,
            "term": term.number,
            "session": sitting,
            "agenda_item": agenda["short"] if agenda else None,
            "bill": str(bill.number) if bill else None,
            "speaker": name or label or common.UNKNOWN_SPEAKER,
            "speaker_id": person.id if person else None,
            "party": clubs.party_on(person_id, date),
            "role": role_of(label, name),
            "authorization": authorization,
            "text": text,
            "url": common.psp_page_url(term.year, sitting, page, anchor),
        }
        line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
        out.write(line)
        digest.update(line)
        count += 1
        by_term[term.number] += 1
        by_authorization[authorization] += 1
        if date:
            first = min(first or date, date)
            last = max(last or date, date)
    return ExportSummary(
        count,
        first,
        last,
        dict(sorted(by_term.items())),
        dict(by_authorization),
        digest.hexdigest(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--source", choices=["production", "local"], default="production")
    parser.add_argument("--output", type=Path, help="default: ~/Downloads/rozprava-prepisy-….jsonl")
    args = parser.parse_args()
    try:
        commit = git_commit()
        exported_at = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
        engine = create_engine(
            database_url(args.source),
            isolation_level="REPEATABLE READ",
            execution_options={"postgresql_readonly": True},
            hide_parameters=True,
        )
        try:
            folder = args.output.parent if args.output else Path.home() / "Downloads"
            folder.mkdir(parents=True, exist_ok=True)
            partial = folder / f".rozprava-export-{os.getpid()}.part"
            meta_partial = folder / f".rozprava-export-{os.getpid()}.meta.part"
            try:
                with Session(engine) as session, partial.open("wb") as out:
                    summary = export(session, out)
                first, last = summary.first, summary.last
                target = args.output or folder / f"rozprava-prepisy-{first}_{last}.jsonl"
                metadata = {
                    "exported_at": exported_at,
                    "source": args.source,
                    "git_commit": commit,
                    "speech_count": summary.count,
                    "date_range": {
                        "first": first.isoformat() if first else None,
                        "last": last.isoformat() if last else None,
                    },
                    "counts_by_term": summary.by_term,
                    "counts_by_authorization": summary.by_authorization,
                    "sha256": summary.sha256,
                }
                meta_partial.write_text(
                    json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
                partial.replace(target)
                meta_partial.replace(Path(f"{target}.meta.json"))
            finally:
                partial.unlink(missing_ok=True)
                meta_partial.unlink(missing_ok=True)
        finally:
            engine.dispose()
        size = target.stat().st_size / 1e6
        print(
            f"{summary.count:,} speeches, {first} – {last}, {size:.0f} MB: {target}",
            file=sys.stderr,
        )
    except DuplicateSpeechIDError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        # Driver/configuration errors can contain credentials. Never print their
        # messages or tracebacks; the exception type is safe and still diagnostic.
        print(f"Export failed ({type(exc).__name__}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
