# Rozprava memory

## Decisions

- [[project-choice]] — why this project was picked as the next one after Watchlist, and what was rejected.
- [[design-direction]] — the replacement DESIGN.md: museum collection, paper/ink, serif quotations and dot-matrix data; supersedes the earlier teal direction.
- [[stack-decision]] — FastAPI + Jinja2 + HTMX + Postgres/pgvector, and the alternatives considered.
- [[design-preview]] — static preview of all screens from the real templates and real psp.cz excerpts; layout and typesetting decisions made while building it.
- [[functional-app-design]] — approved backend scope: both terms from 2021, database search before AI, local PostgreSQL.
- [[quotation-export]] — live quick search and immutable quotation selections, Unicode offsets, PNG export validation.
- [[archive-views]] — database-backed home, directory/profiles and sittings; voting/activity rules, validation and remaining work.
- [[functional-app-plan]] — implementation tasks, source-accuracy checks and local delivery workflow.
- [[local-app-verification]] — completed local database phase, final browser/check results, corpus timings and operating limits.
- [[czech-word-forms]] — search finds every form of a word via the MorphoDiTa tagger (MorfFlex 2.1, CC BY-NC-SA); stemmer, simplemma and hunspell rejected; next phases and work split; rollout on the second Mac.
- [[related-search]] — filler words and partial matches for longer queries; Voyage meaning search and cited Claude Haiku 5.5 summaries capped at $5/month (OpenAI, local bge-m3, keyword-only rejected); live since 26 Nov; per-query distance cutoff; adding API keys safely.
- [[production-deployment]] — Cloudflare Containers + Neon + daily cron import chosen (Supabase, PlanetScale, Python Workers, GitHub Actions rejected); image, Worker and runbook.
- [[demagog-feedback]] — Demagog.cz's search pain points; sitting-number filter and an optional whole-day transcript view added; Worker edge cache and app gzip rejected.
- [[instagram-posters]] — three intro posters (Memphis, pixel art, rubberhose) by the canvas-design method; yellow only for matches, a 200-seat chamber, no parties or quotes; rejected fonts and how to re-render.

## Research

- [[feasibility-research]] — psp.cz transcripts are scrapable with stable speaker IDs; verdict: build with a reduced scope (2021– first), plus competitors, legal, embedding and hosting findings.

## Problems solved

- [[dev-environment]] — iCloud hides `.venv`, Python 3.14 skips hidden `.pth` files; the venv now lives outside iCloud behind a symlink. Also the local PostgreSQL 18 cluster, the MorphoDiTa C++ build fix and the locale needed to start PostgreSQL.
- [[transcript-import]] — source-page structure and attribution rules, completed backfill coverage on both machines and retry recovery.
- [[parallel-worktree-divergence]] — resolved: a stale worktree rebuilt finished work in parallel; how it was parked, the archive rebuilt and the leftovers removed; fetch before resuming.
