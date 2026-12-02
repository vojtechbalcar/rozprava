#!/usr/bin/env python3
"""Export every current speech the app serves as JSON Lines, one speech per line.

    uv run python scripts/export_transcripts.py                  # from Neon (production)
    uv run python scripts/export_transcripts.py --source local   # from this Mac's database
    uv run python scripts/export_transcripts.py --output FILE

Each line:

    {"id": "2021-s045-p0123-r2", "date": "2023-03-14", "session": 45,
     "agenda_item": "Státní rozpočet 2024", "speaker": "Jan Novák", "party": "ANO",
     "role": "poslanec", "text": "…", "url": "https://www.psp.cz/…#r2"}

- id: psp.cz term year (2021 for the 9th term, 2025 for the 10th; sitting numbers
  restart each term), sitting, transcript page and the speech's anchor on that page
  (one page holds several speeches). Stable across exports.
- text: the stored transcript, verbatim, including stenographers' notes such as
  "(Potlesk.)"; paragraphs are separated by a blank line.
- agenda_item, party and role are null when unknown. party is the speaker's club
  on that day, role the speaker's function as printed before the name.

Speeches are in order of date, sitting, page and anchor. The file is written
atomically. Connection strings are never printed.
"""

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from rozprava import models
from rozprava.queries import common
from rozprava.settings import Settings

ROOT = Path(__file__).resolve().parent.parent
SR = models.SpeechRevision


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


def export(session: Session, out) -> tuple[int, dt.date | None, dt.date | None]:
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
            models.Speech.sitting_number,
            models.Speech.page,
            models.Speech.anchor,
        )
        .join(models.Speech, models.Speech.id == SR.speech_id)
        .where(SR.retired_at.is_(None))
        .order_by(SR.date, SR.term_id, models.Speech.sitting_number, models.Speech.page)
        .order_by(models.Speech.anchor)
        .execution_options(yield_per=2000)
    )
    count, first, last = 0, None, None
    for date, term_id, person_id, label, item_id, text, sitting, page, anchor in rows:
        term = terms[term_id]
        person = people.get(person_id) if person_id else None
        name = f"{person.forename} {person.surname}" if person else None
        item = items.get(item_id) if item_id else None
        agenda = common.agenda_view(
            item, bills.get(item.bill_id) if item and item.bill_id else None, term.number
        )
        record = {
            "id": f"{term.year}-s{sitting:03d}-p{page:04d}-r{anchor}",
            "date": date.isoformat() if date else None,
            "session": sitting,
            "agenda_item": agenda["short"] if agenda else None,
            "speaker": name or label or common.UNKNOWN_SPEAKER,
            "party": clubs.party_on(person_id, date),
            "role": role_of(label, name),
            "text": text,
            "url": common.psp_page_url(term.year, sitting, page, anchor),
        }
        out.write(json.dumps(record, ensure_ascii=False) + "\n")
        count += 1
        if date:
            first = min(first or date, date)
            last = max(last or date, date)
    return count, first, last


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--source", choices=["production", "local"], default="production")
    parser.add_argument("--output", type=Path, help="default: ~/Downloads/rozprava-prepisy-….jsonl")
    args = parser.parse_args()
    engine = create_engine(database_url(args.source))
    folder = args.output.parent if args.output else Path.home() / "Downloads"
    folder.mkdir(parents=True, exist_ok=True)
    partial = folder / f".rozprava-export-{os.getpid()}.part"
    try:
        with Session(engine) as session, partial.open("w", encoding="utf-8") as out:
            count, first, last = export(session, out)
        target = args.output or folder / f"rozprava-prepisy-{first}_{last}.jsonl"
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
        engine.dispose()
    size = target.stat().st_size / 1e6
    print(f"{count:,} speeches, {first} – {last}, {size:.0f} MB: {target}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
