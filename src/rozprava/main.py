"""The Rozprava web app. Every request reads PostgreSQL only; nothing is fetched.

uv run fastapi dev src/rozprava/main.py
"""

import datetime as dt
import logging
import re
from collections.abc import Iterator
from dataclasses import replace
from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from rozprava import ai
from rozprava.db import get_session_factory
from rozprava.queries import (
    activity,
    archive,
    common,
    palette,
    people,
    quotes,
    search,
    summary,
    transcripts,
)
from rozprava.settings import get_settings
from rozprava.templating import STATIC
from rozprava.typography import count, cz_number
from rozprava.web import SHARED, activity_views, link, render, safe_back

app = FastAPI(title="Rozprava", docs_url=None, redoc_url=None, openapi_url=None)
log = logging.getLogger("rozprava.web")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def get_db() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


DB = Annotated[Session, Depends(get_db)]


def not_found() -> HTTPException:
    return HTTPException(status_code=404)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> Response:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "Požadovaný záznam není dostupný."}, exc.status_code)
    if exc.status_code == 404:
        return render(request, "notfound.html", "notfound", {}, status=404)
    return HTMLResponse(str(exc.detail), status_code=exc.status_code)


@app.exception_handler(OperationalError)
@app.exception_handler(InterfaceError)
async def database_error(request: Request, exc: Exception) -> Response:
    """The database is down or unreachable: say so, never fall back to sample data."""
    SHARED.clear()
    if request.url.path.startswith(("/api/", "/health")):
        return JSONResponse({"status": "unavailable", "database": "unavailable"}, 503)
    return render(request, "error.html", "error", {"code": 503}, status=503)


def query_lists(request: Request) -> dict[str, list[str]]:
    return {key: request.query_params.getlist(key) for key in request.query_params.keys()}


def optional_int(request: Request, name: str) -> int | None:
    value = request.query_params.get(name)
    if value is None:
        return None
    if not value.isascii() or not value.isdigit() or len(value) > 9:
        raise not_found()
    return int(value)


@app.get("/health")
def health(db: DB) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "updated": common.last_import(db)}


@app.get("/")
def home(request: Request, db: DB) -> Response:
    view = archive.home(db, dt.datetime.now(dt.UTC))
    return render(
        request, "home.html", "home", {"home": view, "archive": view["archive"]}, SHARED.get(db)
    )


def selected_term(request: Request, db: Session) -> common.TermInfo | None:
    terms = common.terms(db)
    number = optional_int(request, "obdobi")
    if number is not None:
        if number not in terms:
            raise not_found()
        return terms[number]
    return terms.get(10) or (terms[max(terms)] if terms else None)


@app.get("/poslanci")
def directory_page(request: Request, db: DB) -> Response:
    term = selected_term(request, db)
    query = request.query_params.get("q", "").strip()[:200]
    clubs = tuple(request.query_params.getlist("klub")[:20])
    region = request.query_params.get("kraj", "")[:200]
    sort = request.query_params.get("razeni", "name")
    if sort not in ("name", "party", "region", "speeches", "attendance"):
        sort = "name"
    a = activity.term_activity(db, term.id) if term else None
    view = (
        people.directory(db, term, a, query, clubs, region, sort)
        if term and a
        else {
            "mps": [],
            "parties": [],
            "regions": [],
            "unknown_club": 0,
            "total_mps": 0,
        }
    )
    params = {
        "obdobi": term.number if term else None,
        "q": query,
        "klub": list(clubs),
        "kraj": region,
        "razeni": sort,
    }
    return render(
        request,
        "mps.html",
        "mps",
        view
        | {
            "term": term,
            "provisional": a.provisional if a else True,
            "directory": {
                "query": query,
                "clubs": clubs,
                "region": region,
                "sort": sort,
                "params": params,
            },
        },
        SHARED.get(db),
    )


@app.get("/poslanec/{slug}")
def profile_page(request: Request, slug: str, db: DB) -> Response:
    person_id = common.parse_slug(slug)
    term = selected_term(request, db)
    page = optional_int(request, "stranka")
    if person_id is None or term is None or (page is not None and not 1 <= page <= 10000):
        raise not_found()
    a = activity.term_activity(db, term.id)
    view = people.profile(db, term, person_id, a, page or 1)
    if view is None:
        raise not_found()
    graphs, compact = activity_views(view["activity"])
    return render(
        request,
        "mp.html",
        "mp",
        {
            "mp": view,
            "term": term,
            "graphs": graphs,
            "compact": compact,
        },
        SHARED.get(db),
    )


@app.get("/schuze")
def sessions_page(request: Request, db: DB) -> Response:
    term = selected_term(request, db)
    return render(
        request,
        "sessions.html",
        "sessions",
        {
            "sessions": archive.sittings(db, term) if term else [],
            "term": term,
            "selected_sitting": None,
        },
        SHARED.get(db),
    )


@app.get("/schuze/{term}/{sitting}")
def sitting_page(request: Request, term: int, sitting: int, db: DB) -> Response:
    info = common.terms(db).get(term)
    views = [s for s in archive.sittings(db, info) if s["number"] == sitting] if info else []
    if not views:
        raise not_found()
    return render(
        request,
        "sessions.html",
        "sessions",
        {
            "sessions": views,
            "term": info,
            "selected_sitting": sitting,
        },
        SHARED.get(db),
    )


@app.get("/jak-to-funguje")
def methodology(request: Request, db: DB) -> Response:
    return render(request, "how.html", "how", {}, SHARED.get(db))


@app.get("/api/palette")
def palette_search(request: Request, db: DB) -> Response:
    query = request.query_params.get("q", "")
    if len(query) > palette.MAX_QUERY:
        return JSONResponse({"error": "Dotaz smí mít nejvýše 200 znaků."}, status_code=400)
    result = palette.lookup(db, query)
    for person in result["mps"]:
        person["url"] = link("mp", slug=person["slug"], obdobi=person["term"])
    for bill in result["bills"]:
        bill["url"] = link("search", tisk=f"{bill['term']}-{bill['tisk']}")
    for sitting in result["sittings"]:
        sitting["url"] = link("sitting", term=sitting["term"], sitting=sitting["number"])
    return JSONResponse(result)


def quote_view(request: Request, db: Session) -> dict:
    def integer(name: str, required: bool = False) -> int | None:
        value = request.query_params.get(name)
        if value is None and not required:
            return None
        if value is None or not re.fullmatch(r"[0-9]{1,10}", value):
            raise quotes.InvalidSelection("Odkaz obsahuje neplatnou verzi nebo výběr citace.")
        return int(value)

    version = integer("verze", required=True)
    assert version is not None
    card = quotes.selection(
        db,
        request.query_params.get("source", ""),
        version,
        integer("start"),
        integer("end"),
        request.query_params.get("highlight", ""),
        request.query_params.get("format", quotes.FORMATS[0]),
    )
    if card is None:
        raise not_found()
    c = card["source"]
    c["reader_url"] = link(
        "transcript",
        term=c["term"],
        sitting=c["sitting"],
        page=c["page"],
        revize=c["page_revision"],
        anchor=c["anchor"],
    )
    card["url"] = link(
        "card",
        source=card["source_key"],
        verze=version,
        start=card["start"],
        end=card["end"],
        format=card["format"],
        highlight=card["highlight"],
    )
    card["validation_url"] = "/api/quote"
    return card


@app.get("/api/quote")
def quote_selection(request: Request, db: DB) -> Response:
    try:
        return JSONResponse(quote_view(request, db))
    except quotes.InvalidSelection as error:
        return JSONResponse({"error": str(error)}, status_code=400)


@app.get("/karta")
def quote_card(request: Request, db: DB) -> Response:
    card, error, status = None, None, 200
    if "source" in request.query_params:
        try:
            card = quote_view(request, db)
        except quotes.InvalidSelection as exc:
            error, status = str(exc), 400
    return render(
        request,
        "card.html",
        "card",
        {
            "card": card,
            "card_error": error,
            "card_sources": {card["source_key"]: card["source"]} if card else {},
        },
        SHARED.get(db),
        status=status,
    )


SHOWN_FORMS = 6  # word forms listed under the query; all of them are highlighted


def shown_forms(word: str, forms: list[str]) -> list[str]:
    """The forms listed under the query. They are stored lowercase; a capitalised
    query is usually a name, so its forms are capitalised too."""
    shown = forms[:SHOWN_FORMS]
    return [f[:1].upper() + f[1:] for f in shown] if word[:1].isupper() else shown


# "ze" before numerals whose Czech genitive starts with a consonant cluster or sibilant:
# ze tří, ze čtyř, ze šesti, ze sedmi, ze dvanácti, ze dvaceti…
_ZE = {2, 3, 4, 6, 7, 12, 13, 14, 16, 17, *range(20, 50)}


def partial_note(result: search.SearchPage) -> str | None:
    if not result.partial:
        return None
    need, of = result.partial
    every = (
        f"jen {count(result.strict_total, 'projev', 'projevy', 'projevů')}"
        if result.strict_total
        else "žádný projev"
    )
    return (
        f"Všechna hledaná slova obsahuje {every}, a tak ukazujeme i projevy s aspoň {need} "
        f"{'ze' if of in _ZE else 'z'} {of} slov. Projevy se všemi slovy jsou první."
    )


@lru_cache(maxsize=1)
def query_embedder() -> ai.Embedder | None:
    """Embeds search queries; a visitor waits at most about ten seconds before
    results fall back to keyword search."""
    return ai.embedder(get_settings(), timeout=4.0, attempts=2)


def query_vector(db: Session, shared: dict, q: str) -> tuple[list[float] | None, bool]:
    """The query's embedding for meaning search, and whether it failed."""
    if not (q and shared.get("meaning", {}).get("embedded") and search.meaning_query(q)):
        return None, False
    embedder = query_embedder()
    if embedder is None:
        return None, False
    try:
        return ai.query_vector(db, embedder, q, get_settings().embedding_token_limit), False
    except ai.AIUnavailable as error:
        log.warning("meaning search unavailable: %s", error)
        db.rollback()
        return None, True


@lru_cache(maxsize=1)
def summary_writer() -> ai.Writer | None:
    return ai.writer(get_settings())


def summarizable(filters: search.SearchFilters, result: search.SearchPage) -> bool:
    """Summaries number their sources [1]–[8], so only the first page by relevance has one."""
    return bool(
        filters.q
        and filters.page == 1
        and filters.sort == "relevance"
        and result.results
        and summary_writer() is not None
    )


def summary_url(filters: search.SearchFilters, result: search.SearchPage) -> str | None:
    params: dict[str, Any] = filters.params()
    return link("summary", **params) if summarizable(filters, result) else None


@app.get("/api/shrnuti")
def summary_fragment(request: Request, db: DB) -> Response:
    """The AI summary block for a search, loaded after the results (DESIGN.md §7.8)."""
    if summary_writer() is None:
        return HTMLResponse("")
    shared = SHARED.get(db)
    known = sorted(common.terms(db))
    filters, errors = search.SearchFilters.parse(query_lists(request), known)
    filters = replace(filters, page=1, sort="relevance")
    vector, _ = query_vector(db, shared, filters.q)
    result = search.search(db, filters, errors, vector)
    writer = summary_writer()
    if writer is None or not summarizable(filters, result):  # e.g. no results
        return HTMLResponse("")
    found = summary.summarize(
        db,
        writer,
        filters.q,
        result.results,
        result.highlights,
        get_settings().ai_monthly_limit_usd,
    )
    notes = {
        "none": "V nalezených projevech jsme k dotazu nic, co by šlo shrnout s citacemi, nenašli.",
        "limit": "Měsíční limit pro shrnutí je vyčerpán; výsledky hledání fungují dál.",
        "unavailable": "Shrnutí se teď nepodařilo vytvořit; výsledky hledání fungují dál.",
    }
    return render(
        request,
        "_summary.html",
        "summary",
        {
            "answer": summary.view(db, found.sentences, result.results),
            "sources": found.sources,
            "note": notes.get(found.status),
        },
        shared,
    )


@app.get("/hledat")
def search_page(request: Request, db: DB) -> Response:
    shared = SHARED.get(db)
    known = sorted(common.terms(db))
    filters, errors = search.SearchFilters.parse(query_lists(request), known)
    vector, unavailable = query_vector(db, shared, filters.q)
    result = search.search(db, filters, errors, vector)
    scope_terms = filters.terms or tuple(sorted({s[0] for s in filters.sittings})) or tuple(known)
    scope = (
        f"v {scope_terms[0]}. volebním období"
        if len(scope_terms) == 1
        else "v " + " a ".join(f"{t}." for t in scope_terms) + " volebním období"
    )
    active = []
    labels = {p["value"]: p["label"] for p in shared["filters"]["poslanec"]}
    for t in filters.terms:
        active.append({"label": "Období", "value": f"{t}.", "params": filters.toggled("terms", t)})
    for p in filters.people:
        active.append(
            {
                "label": "Řečník",
                "value": labels.get(str(p), p),
                "params": filters.toggled("people", p),
            }
        )
    for c in filters.clubs:
        active.append({"label": "Klub", "value": c, "params": filters.toggled("clubs", c)})
    for b in filters.bills:
        active.append(
            {
                "label": "Tisk",
                "value": f"{b[1]} ({b[0]}. obd.)",
                "params": filters.toggled("bills", b),
            }
        )
    for s in filters.sittings:
        term, first, last = s
        numbers = f"{first}." if first == last else f"{first}.–{last}."
        active.append(
            {
                "label": "Schůze",
                "value": f"{numbers} ({term}. obd.)",
                "params": filters.toggled("sittings", s),
            }
        )
    if filters.date_from or filters.date_to:
        span = f"{filters.date_from or '…'} – {filters.date_to or '…'}"
        active.append(
            {
                "label": "Datum",
                "value": span,
                "params": filters.params(date_from=None, date_to=None),
            }
        )
    keep = filters.params()
    keep.pop("q", None)
    view = {
        "query": filters.q,
        "highlights": result.highlights,
        "total": result.total,
        "answer": [],
        "results": result.results,
        "scope": scope,
        "sort": filters.sort,
        "sort_params": {
            "relevance": filters.params(sort="relevance"),
            "nejnovejsi": filters.params(sort="nejnovejsi"),
        },
        "page": filters.page,
        "pages": result.pages,
        "prev_params": filters.params(page=filters.page - 1),
        "next_params": filters.params(page=filters.page + 1),
        "last_page_params": filters.params(page=result.pages),
        "out_of_range": result.out_of_range,
        "errors": result.errors,
        "active": active,
        "keep": keep,
        "keep_without_dates": {k: v for k, v in keep.items() if k not in ("od", "do")}
        | ({"q": filters.q} if filters.q else {}),
        "date_from": filters.date_from.isoformat() if filters.date_from else None,
        "date_to": filters.date_to.isoformat() if filters.date_to else None,
        "expansions": [
            {"word": word, "forms": shown_forms(word, e.forms), "more": len(e.forms) > SHOWN_FORMS}
            for word, e in result.expansions.items()
        ],
        "dropped": result.dropped,
        "partial": partial_note(result),
        "strict_total": result.strict_total,
        "related": result.related,
        "meaning_unavailable": unavailable,
        "summary_url": summary_url(filters, result),
        "coverage_note": (
            f"U {cz_number(shared['forms_waiting'])} projevů zatím nemáme určené tvary slov; "
            "v nich hledáme jen zadané tvary."
            if filters.q and shared.get("forms_waiting")
            else None
        ),
    }
    return render(
        request, "search.html", "search", {"search": view, "facets": result.facets}, shared
    )


@app.get("/prepis/{term}/{sitting}/{page}")
def transcript_page(request: Request, term: int, sitting: int, page: int, db: DB) -> Response:
    revision = optional_int(request, "revize")
    # ?zobrazeni=den reads the page's whole sitting day in one piece; a pinned
    # historical version (revize) and a page outside any sitting day stay page by page.
    view = None
    if request.query_params.get("zobrazeni") == "den" and revision is None:
        view = transcripts.day_reader(db, term, sitting, page)
    if view is None:
        view = transcripts.reader(db, term, sitting, page, revision)
    if view is None:
        raise not_found()
    back = safe_back(request.query_params.get("zpet"), lambda: link("search"))
    return render(
        request, "transcript.html", "transcript", {"t": view, "back": back}, SHARED.get(db)
    )


@app.get("/projev/{catalog}")
def speech(request: Request, catalog: str, db: DB) -> Response:
    location = transcripts.locate_speech(db, catalog, optional_int(request, "verze"))
    if location is None:
        raise not_found()
    return RedirectResponse(
        link(
            "transcript",
            term=location.term,
            sitting=location.sitting,
            page=location.page,
            revize=location.page_revision,
            anchor=location.anchor,
        ),
        status_code=302,
    )
