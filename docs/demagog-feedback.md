# Demagog.cz feedback (December 2026)

On 9 December 2026 the fact-checking team of Demagog.cz answered how they look up
what was said in the Chamber. It is the first outside input on real use, and it
shapes both Rozprava and the StenoBench test set.

## What they said

- **Biggest delay:** a general word on psp.cz full-text search returns many
  results, often with the word in another sense, and each must be opened to tell.
- **Second delay:** for recent sittings (the current term, the last half year)
  psp.cz has no transcript in one undivided piece, so they click page by page.
- **Tools:** psp.cz full-text search; compressed stenographic records or plain
  stenoprotokoly; for older terms the těsnopisecké záznamy and, rarely, the digital
  parliamentary library.
- **How they query:** a few concrete words, "like googling". StenoBench should
  weigh short keyword queries, not only questions.
- **Wishes:** search all terms at once; limit by date range or sitting numbers; a
  short preview of each hit.

## What Rozprava had and what was added

| Wish | Before | Now |
|---|---|---|
| Limit by term | `obdobi` filter and chip | unchanged |
| Limit by date range | `od`/`do`, chip and histogram | unchanged |
| Short preview | ~280-character excerpt around the first match, forms highlighted | unchanged |
| Limit by sitting number | missing | `schuze=10-34` or a range `schuze=10-5..12`, "Schůze" chip, "Hledat v této schůzi" on the sitting page |
| All terms at once | every loaded term by default, but only the 9th and 10th are loaded | unchanged; older terms later |
| Whole transcript in one piece | page reader only | optional "Celý den" toggle (`?zobrazeni=den`) |

## Decisions

- **Sittings are filtered by term and number** (`10-34`), like bills, because
  sitting numbers restart each term. Ranges were added because they asked for
  "čísla schůzí". A date range is no substitute: on 66 of 422 sitting days more
  than one sitting met.
- **The whole-day view is optional; page by page stays the default** (the user's
  choice). Search results still open the single page.
- **A day, not a whole sitting.** A median day is 31 pages (~226k characters), the
  largest 127 pages (877k). A whole sitting reaches 4.7M characters (~10 MB of HTML),
  too heavy for one page. Rejected for now: a plain-text download of a whole sitting.
- **Costs.** The day view reads with one query per table, however many pages. The
  speech's full text and search vectors are deferred: each paragraph row carried them,
  which made the largest day take 0.9 s; now 0.07–0.23 s, and the single page reader
  fell from ~0.25 s to ~0.04 s. Whole days share the search rate limit in the Worker.
- **Rejected: edge caching in the Worker.** The Workers Cache API has no effect on
  `*.workers.dev`; revisit with a custom domain.
- **Rejected: gzip in the app.** Cloudflare already serves responses with brotli
  (`content-encoding: br`), so app-side compression would only cost container CPU.

Related: [[archive-views]], [[production-deployment]], [[related-search]].
