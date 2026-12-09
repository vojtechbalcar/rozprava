"""Benchmark export: completeness, stable bytes, provenance and failure handling."""

import datetime as dt
import hashlib
import io
import json
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import text

from rozprava import models
from scripts import export_transcripts as exporter
from tests import factories


def speech(db, *, term=9, sitting=50, page=71, anchor=2, **values):
    term_id = factories.term(db, term).id
    row = models.Speech(term_id=term_id, sitting_number=sitting, page=page, anchor=anchor)
    db.add(row)
    db.flush()
    revision = models.SpeechRevision(
        speech_id=row.id,
        term_id=term_id,
        content_sha256=hashlib.sha256(str(row.id).encode()).hexdigest(),
        date=values.pop("date", dt.date(2023, 1, 25)),
        role="speaker",
        first_page=page,
        last_page=page,
        stage=values.pop("stage", "final"),
        words=4,
        text=values.pop("text", "Příliš žluťoučký kůň.\n\n(Potlesk.)"),
        **values,
    )
    db.add(revision)
    db.flush()
    row.current_revision_id = revision.id
    db.flush()
    return revision


def test_complete_reproducible_export_and_numeric_anchor_order(db):
    person = factories.person(db, 1234, "Jan", "Novák")
    term = factories.term(db, 9)
    db.add(models.Sitting(id=123, term_id=term.id, number=50))
    db.add(models.Bill(id=456, term_id=term.id, number=488, short_title="Státní rozpočet"))
    db.add(models.Organization(id=789, parent_id=term.id, type_id=1, abbr="ANO", name="ANO"))
    db.flush()
    db.add(models.AgendaItem(id=111, sitting_id=123, bill_id=456, title="Státní rozpočet"))
    db.add(models.AgendaItem(id=222, sitting_id=123, title="Ústní interpelace"))
    db.add(
        models.Membership(
            person_id=person.id, organization_id=789, valid_from=dt.datetime(2021, 10, 9)
        )
    )
    db.flush()
    # Deliberately insert out of order, including r10 before r2.
    speech(db, term=10, sitting=34, page=644, anchor=1, date=dt.date(2026, 11, 6))
    speech(db, anchor=10, stage="edited", agenda_item_id=222, label="Host")
    first = speech(
        db, stage="draft", person_id=person.id, label="Poslanec Jan Novák", agenda_item_id=111
    )
    speech(db, page=72, anchor=1)
    speech(db, sitting=51, page=1, anchor=0)
    speech(db, term=10, sitting=1, page=1, anchor=0, date=None, stage="draft")
    # Historical revisions must not enter the benchmark, even with the same speech ID.
    db.add(
        models.SpeechRevision(
            speech_id=first.speech_id,
            term_id=term.id,
            content_sha256="f" * 64,
            date=dt.date(2022, 1, 1),
            role="speaker",
            first_page=71,
            last_page=71,
            stage="edited",
            words=1,
            text="Historical",
            retired_at=dt.datetime.now(dt.UTC),
        )
    )
    db.flush()

    output = io.BytesIO()
    summary = exporter.export(db, output)
    contents = output.getvalue()
    records = [json.loads(line) for line in contents.splitlines()]
    assert [r["id"] for r in records] == [
        "2021-s050-p0071-r2",
        "2021-s050-p0071-r10",
        "2021-s050-p0072-r1",
        "2021-s051-p0001-r0",
        "2025-s034-p0644-r1",
        "2025-s001-p0001-r0",
    ]
    assert records[0] == {
        "id": "2021-s050-p0071-r2",
        "date": "2023-01-25",
        "term": 9,
        "session": 50,
        "agenda_item": "Státní rozpočet",
        "bill": "488",
        "speaker": "Jan Novák",
        "speaker_id": 1234,
        "party": "ANO",
        "role": "poslanec",
        "authorization": "unchecked",
        "text": "Příliš žluťoučký kůň.\n\n(Potlesk.)",
        "url": "https://www.psp.cz/eknih/2021ps/stenprot/050schuz/s050071.htm#r2",
    }
    assert records[1]["bill"] is None  # An agenda item without a bill.
    assert records[1]["speaker"] == "Host"
    assert records[1]["authorization"] == "corrected"
    assert records[4]["term"] == 10 and records[4]["authorization"] == "authorized"
    assert records[-1]["speaker"] == "Neurčený řečník"
    for field in ("date", "agenda_item", "bill", "speaker_id", "party", "role"):
        assert records[-1][field] is None
    assert summary.count == 6
    assert (summary.first, summary.last) == (dt.date(2023, 1, 25), dt.date(2026, 11, 6))
    assert summary.by_term == {9: 4, 10: 2}
    assert summary.by_authorization == {"unchecked": 2, "corrected": 1, "authorized": 3}
    assert summary.sha256 == hashlib.sha256(contents).hexdigest()
    assert "Příliš".encode() in contents and contents.endswith(b"\n")
    repeated = io.BytesIO()
    assert exporter.export(db, repeated) == summary
    assert repeated.getvalue() == contents


def configure_main(monkeypatch, sessions, target):
    monkeypatch.setattr(sys, "argv", ["export_transcripts.py", "--output", str(target)])
    monkeypatch.setattr(exporter, "git_commit", lambda: "a" * 40 + "-dirty")
    monkeypatch.setattr(exporter, "database_url", lambda source: "unused")
    monkeypatch.setattr(exporter, "create_engine", lambda *args, **kwargs: Mock())
    monkeypatch.setattr(exporter, "Session", lambda engine: sessions())


def test_metadata_matches_written_file(db, sessions, tmp_path, monkeypatch):
    speech(db, stage="edited")
    target = tmp_path / "dataset.jsonl"
    configure_main(monkeypatch, sessions, target)
    before = dt.datetime.now(dt.UTC)
    assert exporter.main() == 0
    metadata = json.loads(Path(f"{target}.meta.json").read_text())
    timestamp = dt.datetime.fromisoformat(metadata.pop("exported_at"))
    assert before <= timestamp <= dt.datetime.now(dt.UTC)
    assert timestamp.utcoffset() == dt.timedelta(0)
    assert metadata == {
        "source": "production",
        "git_commit": "a" * 40 + "-dirty",
        "speech_count": 1,
        "date_range": {"first": "2023-01-25", "last": "2023-01-25"},
        "counts_by_term": {"9": 1},
        "counts_by_authorization": {"unchecked": 0, "corrected": 1, "authorized": 0},
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }
    assert not list(tmp_path.glob("*.part"))


def test_duplicate_id_aborts_without_replacing_output(db, sessions, tmp_path, monkeypatch, capsys):
    revision = speech(db)
    db.add(
        models.SpeechRevision(
            speech_id=revision.speech_id,
            term_id=revision.term_id,
            content_sha256="f" * 64,
            date=dt.date(2026, 1, 1),
            role="speaker",
            first_page=71,
            last_page=71,
            stage="draft",
            words=1,
            text="Duplicate current revision",
        )
    )
    db.flush()
    target = tmp_path / "dataset.jsonl"
    meta = Path(f"{target}.meta.json")
    target.write_bytes(b"previous dataset\n")
    meta.write_bytes(b"previous metadata\n")
    configure_main(monkeypatch, sessions, target)
    assert exporter.main() == 1
    assert "Duplicate speech ID: 2021-s050-p0071-r2" in capsys.readouterr().err
    assert target.read_bytes() == b"previous dataset\n"
    assert meta.read_bytes() == b"previous metadata\n"
    assert not list(tmp_path.glob("*.part"))


def test_metadata_write_failure_preserves_existing_export(db, sessions, tmp_path, monkeypatch):
    speech(db)
    target = tmp_path / "dataset.jsonl"
    target.write_bytes(b"previous dataset\n")
    meta = Path(f"{target}.meta.json")
    meta.write_bytes(b"previous metadata\n")
    configure_main(monkeypatch, sessions, target)

    def fail_write(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", fail_write)
    assert exporter.main() == 1
    assert target.read_bytes() == b"previous dataset\n"
    assert meta.read_bytes() == b"previous metadata\n"
    assert not list(tmp_path.glob("*.part"))


def test_defaults_and_empty_export_use_read_only_snapshot(engine, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["export_transcripts.py"])
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    sources = []

    def database_url(source):
        sources.append(source)
        return engine.url.render_as_string(hide_password=False)

    monkeypatch.setattr(exporter, "database_url", database_url)
    original_export = exporter.export

    def checked_export(session, out):
        assert session.scalar(text("SHOW transaction_isolation")) == "repeatable read"
        assert session.scalar(text("SHOW transaction_read_only")) == "on"
        return original_export(session, out)

    monkeypatch.setattr(exporter, "export", checked_export)
    assert exporter.main() == 0
    assert sources == ["production"]
    target = tmp_path / "Downloads" / "rozprava-prepisy-None_None.jsonl"
    assert target.read_bytes() == b""
    metadata = json.loads(Path(f"{target}.meta.json").read_text())
    assert metadata["speech_count"] == 0
    assert metadata["date_range"] == {"first": None, "last": None}
    assert metadata["counts_by_term"] == {}
    assert metadata["counts_by_authorization"] == {
        "unchecked": 0,
        "corrected": 0,
        "authorized": 0,
    }
    assert metadata["sha256"] == hashlib.sha256(b"").hexdigest()


@pytest.mark.parametrize("failure_at", ["database_url", "create_engine", "export"])
def test_connection_details_never_appear_in_errors(tmp_path, monkeypatch, capsys, failure_at):
    secret = "postgresql+psycopg://user:DO-NOT-PRINT@private.invalid/database"
    configure_main(monkeypatch, lambda: nullcontext(), tmp_path / "dataset.jsonl")

    def fail(*args, **kwargs):
        raise ValueError(f"Invalid connection: {secret}")

    monkeypatch.setattr(exporter, failure_at, fail)
    assert exporter.main() == 1
    captured = capsys.readouterr()
    assert captured.err == "Export failed (ValueError).\n"
    assert not captured.out
    assert not list(tmp_path.glob("*.part"))


def test_git_provenance_clean_unstaged_staged_and_untracked(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.run(
            ["git", "-C", str(tmp_path), *args], capture_output=True, text=True, check=True
        ).stdout.strip()

    git("init")
    git("config", "user.name", "Export Test")
    git("config", "user.email", "test@example.invalid")
    git("config", "commit.gpgsign", "false")
    tracked = tmp_path / "tracked"
    tracked.write_text("original")
    git("add", "tracked")
    git("commit", "-m", "Initial")
    head = git("rev-parse", "HEAD")
    monkeypatch.setattr(exporter, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path.parent)
    assert exporter.git_commit() == head
    tracked.write_text("changed")
    assert exporter.git_commit() == f"{head}-dirty"
    git("add", "tracked")
    assert exporter.git_commit() == f"{head}-dirty"
    git("reset", "--hard", "HEAD")
    (tmp_path / "untracked").write_text("new")
    assert exporter.git_commit() == f"{head}-dirty"
