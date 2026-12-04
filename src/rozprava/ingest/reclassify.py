"""Reclassify current transcript revisions using the notices already in PostgreSQL."""

import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

from sqlalchemy import Integer, column, func, inspect, select, update, values
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert
from sqlalchemy.orm import Session, aliased

from rozprava import models
from rozprava.ingest import store
from rozprava.ingest.embed import MIN_WORDS
from rozprava.ingest.parser import PageInput, UnknownStatusLine, assemble, stage_of

log = logging.getLogger("rozprava.ingest")
PAGE = models.SourcePage
REVISION = models.PageRevision
SPEECH = models.Speech
SR = models.SpeechRevision


@dataclass(frozen=True)
class Result:
    pages_before: Counter[str]
    pages_after: Counter[str]
    speeches_before: Counter[str]
    speeches_after: Counter[str]
    page_revisions_changed: int
    sittings: int
    unknown_status: int


def backfill(session: Session, *, dry_run: bool = False) -> Result:
    """Preview or apply the correction inside the caller's transaction and import lock."""
    pages_before: Counter[str] = Counter()
    pages_after: Counter[str] = Counter()
    changes: dict[tuple[int, int], dict[int, str]] = defaultdict(dict)
    unknowns: Counter[str] = Counter()
    rows = session.execute(
        select(
            PAGE.term_id, PAGE.sitting_number, REVISION.id, REVISION.stage, REVISION.status_line
        ).join(REVISION, REVISION.id == PAGE.current_revision_id)
    )
    for term_id, sitting, revision_id, before, notice in rows:
        pages_before[before] += 1
        try:
            after = stage_of(notice)
        except UnknownStatusLine as error:
            unknowns[str(error)] += 1
            after = before
        pages_after[after] += 1
        if after != before:
            changes[term_id, sitting][revision_id] = after
    for message, count in unknowns.items():
        log.warning("%s (%d current pages, retaining stored stages)", message, count)

    speeches_before = Counter(
        dict(
            session.execute(
                select(SR.stage, func.count())
                .select_from(SPEECH)
                .join(SR, SR.id == SPEECH.current_revision_id)
                .group_by(SR.stage)
            )
            .tuples()
            .all()
        )
    )
    speeches_after = speeches_before.copy()
    context = store.Context.load(session) if changes and not dry_run else None
    has_chunks = context is not None and inspect(session.connection()).has_table("speech_chunk")
    for (term_id, sitting), stages in sorted(changes.items()):
        log.info(
            "%s term %s sitting %s (%d page stages)",
            "Previewing" if dry_run else "Reassembling",
            term_id,
            sitting,
            len(stages),
        )
        current_speeches = (
            select(SPEECH.id, SR.id, SR.stage)
            .join(SR, SR.id == SPEECH.current_revision_id)
            .where(SPEECH.term_id == term_id, SPEECH.sitting_number == sitting)
        )
        before = session.execute(current_speeches).all()
        speeches_after.subtract(stage for _, _, stage in before)
        pages = store.current_sitting_pages(session, term_id, sitting)
        if context is None:
            inputs = [
                PageInput(
                    page.page,
                    revision.id,
                    replace(
                        store.parsed_from_revision(revision),
                        stage=stages.get(revision.id, revision.stage),
                    ),
                )
                for page, revision in pages
            ]
            speeches_after.update(speech.stage for speech in assemble(inputs))
            continue

        for page, revision in pages:
            if revision.id in stages:
                corrected = store.store_page_revision(
                    session,
                    page.id,
                    replace(store.parsed_from_revision(revision), stage=stages[revision.id]),
                    url=revision.url,
                    fetched_at=revision.fetched_at,
                    raw_sha256=revision.raw_sha256,
                )
                page.current_revision_id = corrected.id
        session.flush()
        store.assemble_sitting(session, term_id, sitting, context)
        after = session.execute(current_speeches).all()
        speeches_after.update(stage for _, _, stage in after)
        old_ids = {speech_id: revision_id for speech_id, revision_id, _ in before}
        replacements = [
            (old_ids[speech_id], revision_id)
            for speech_id, revision_id, _ in after
            if speech_id in old_ids and revision_id != old_ids[speech_id]
        ]
        if replacements:
            _reuse_search_indexes(session, replacements, has_chunks=has_chunks)

    return Result(
        pages_before,
        pages_after,
        speeches_before,
        speeches_after,
        sum(map(len, changes.values())),
        len(changes),
        unknowns.total(),
    )


def _reuse_search_indexes(
    session: Session, replacements: list[tuple[int, int]], *, has_chunks: bool
) -> None:
    """Reuse local search data when the inputs to indexing are identical."""
    pairs = values(column("old_id", Integer), column("new_id", Integer), name="pairs").data(
        replacements
    )
    old = aliased(SR)
    session.execute(
        update(SR)
        .where(
            SR.id == pairs.c.new_id,
            old.id == pairs.c.old_id,
            SR.text == old.text,
            SR.forms_model.is_(None),
            old.forms_model.is_not(None),
        )
        .values(forms=old.forms, forms_model=old.forms_model)
        .execution_options(synchronize_session=False)
    )
    if not has_chunks:
        return

    paragraph = models.SpeechParagraph
    old_text = (
        select(func.array_agg(aggregate_order_by(paragraph.text, paragraph.position)))
        .where(paragraph.revision_id == old.id)
        .correlate(old)
    )
    new_text = (
        select(func.array_agg(aggregate_order_by(paragraph.text, paragraph.position)))
        .where(paragraph.revision_id == SR.id)
        .correlate(SR)
    )
    chunk = models.SpeechChunk
    columns = ("position", "first_paragraph", "last_paragraph", "digest", "model", "embedding")
    source = (
        select(pairs.c.new_id, *(getattr(chunk, key) for key in columns))
        .join_from(pairs, old, old.id == pairs.c.old_id)
        .join(SR, SR.id == pairs.c.new_id)
        .join(chunk, chunk.revision_id == old.id)
        .where(
            SR.role != "chair",
            SR.words >= MIN_WORDS,
            SR.text == old.text,
            SR.person_id.is_not_distinct_from(old.person_id),
            SR.label.is_not_distinct_from(old.label),
            SR.agenda_item_id.is_not_distinct_from(old.agenda_item_id),
            new_text.scalar_subquery() == old_text.scalar_subquery(),
        )
    )
    session.execute(
        insert(chunk)
        .from_select(("revision_id", *columns), source)
        .on_conflict_do_nothing(index_elements=["revision_id", "position"])
    )
