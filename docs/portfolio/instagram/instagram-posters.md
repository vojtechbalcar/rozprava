# Instagram posters

Three introductory posters for Rozprava's Instagram, made on 6 December 2026 in three
styles the user asked for. Each is 1080×1350 px (4:5, the tallest feed format); the
content stays inside the 3:4 profile-grid crop.

- **Memphis** — `rozprava-memphis.png`, philosophy [[confetti-order]], source `memphis.html`.
- **Pixel art** — `rozprava-pixel-art.png`, philosophy [[phosphor-record]], drawn in
  `scripts/instagram_posters.py`.
- **Rubberhose** — `rozprava-rubberhose.png`, philosophy [[elastic-ink]], source `rubberhose.html`.

Re-render with `uv run python scripts/instagram_posters.py [memphis] [rubberhose] [pixel]`.
The HTML pages draw SVG and are screenshotted in Playwright's Chromium; each reports text
that overlaps artwork or crosses the margins.

## Method

Made with the canvas-design method (Anthropic's public `canvas-design` skill, which is not
installed here; its SKILL.md from anthropics/skills was followed): a named design philosophy
first, then the canvas, then a refinement pass that polishes instead of adding graphics. The
fonts are the skill's OFL fonts, kept with their licences in `fonts/`.

The subtle reference shared by all three: the Chamber's 200 seats (Memphis and pixel art
draw a hemicycle of exactly 200), the transcript and the rostrum. In the rubberhose poster
the rostrum's gooseneck microphone is the character, because a gooseneck is a rubber hose.

## Copy

Czech, taken from the site: wordmark "Rozprava", the home-page title "Co ve Sněmovně
opravdu zaznělo", the lede "Hledejte v projevech poslanců. Každý výsledek je doslovná
citace s odkazem na stenozáznam.", the scope "Stenozáznamy Poslanecké sněmovny · od roku
2021" and "odkaz v bio" for Instagram's link. The pixel poster's example query "důchody"
follows the search help on `/jak-to-funguje`. No exclamation marks (DESIGN.md voice).

## Rules carried over from the product

- **Yellow means a match.** `#FFE45E` appears only on matched seats, the highlighted word
  and the wordmark's square; decoration uses other colours.
- **Non-partisan.** No party names, colours, MPs or quotations. Lit seats are spread one per
  angular sector, never as a block that could read as a party. The "+" seat glyph was
  dropped from Memphis: rotated toward the centre it becomes "×", which reads as a vote
  against.
- **Nothing looks like a quote.** Transcript text is abstract word-dashes, never legible.

## Rejected along the way

- Pixelify Sans for the pixel poster: its outlines are not on a uniform pixel grid, so it
  rasterises unevenly; Silkscreen lacks Czech carons. A bitmap alphabet was drawn instead
  (5×7 capitals with háček, čárka and kroužek in three rows above; title letters 20×24).
- Erica One covers no Czech carons; it sets only the diacritic-free "ROZPRAVA".
- Random terrazzo confetti in Memphis clustered wherever text left room; replaced by one
  golden-angle cluster.
- A wide paper ribbon in the rubberhose poster read as a pipe; it became ticker tape.
