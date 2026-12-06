"""Instagram posters introducing Rozprava (docs/portfolio/instagram/).

    uv run python scripts/instagram_posters.py [memphis] [rubberhose] [pixel]

Three 1080×1350 (4:5) posters, one per style. The Memphis and rubberhose posters
are SVG drawn by the HTML pages beside them and screenshotted in Playwright's
Chromium; each page reports text that overlaps artwork or leaves the safe area.
The pixel-art poster is drawn here on a 216×270 grid and scaled 5× without
smoothing. Nothing is fetched: fonts are the OFL files in the posters' fonts/.
"""

import argparse
import math
import random
import struct
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "docs/portfolio/instagram"
WIDTH, HEIGHT = 1080, 1350
HTML_POSTERS = ("memphis", "rubberhose")


def render_html(names: list[str]) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        for name in names:
            errors.clear()
            page.goto((OUT / f"{name}.html").as_uri())
            page.wait_for_function("window.__ready === true || window.__failed", timeout=20_000)
            if failed := page.evaluate("window.__failed || null"):
                raise SystemExit(f"{name}.html failed:\n{failed}")
            report = page.evaluate("window.__report || {problems: ['no layout report']}")
            png = OUT / f"rozprava-{name}.png"
            page.screenshot(path=png, clip={"x": 0, "y": 0, "width": WIDTH, "height": HEIGHT})
            print(f"{png.relative_to(OUT.parent.parent.parent)}")
            for problem in [*errors, *report["problems"]]:
                print(f"  ! {problem}")
        browser.close()


def write_png(path: Path, width: int, height: int, palette: list[str], pixels: bytes) -> None:
    """An 8-bit indexed PNG: one palette index per pixel, rows top to bottom."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    plte = b"".join(bytes.fromhex(c.lstrip("#")) for c in palette)
    rows = b"".join(b"\x00" + pixels[y * width : (y + 1) * width] for y in range(height))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", plte)
        + chunk(b"IDAT", zlib.compress(rows, 9))
        + chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------- pixel art
# Phosphor Record: one logical pixel is 5×5 screen pixels, 216×270 → 1080×1350.
GRID_W, GRID_H, SCALE = 216, 270, 5
PALETTE = [
    "#0D0B1E",  # night
    "#1C1946",  # deep
    "#332E70",  # dusk
    "#6D68A8",  # slate
    "#ABA6D4",  # fog
    "#F4ECD4",  # paper
    "#FFE45E",  # match: lit seats only, Rozprava's highlight yellow
    "#E8C400",  # match shade
    "#FF5D73",  # coral: prompt and cursor
]
NIGHT, DEEP, DUSK, SLATE, FOG, PAPER, MATCH, MATCH_SHADE, CORAL = range(len(PALETTE))

# 5×7 capitals and digits; accents sit in three rows above, so a text cell is 10 rows.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    ".": [".", ".", ".", ".", ".", ".", "#"],
    ":": [".", ".", "#", ".", ".", "#", "."],
    "·": [".", ".", ".", "#", ".", ".", "."],
    "▶": ["#...", "##..", "###.", "####", "###.", "##..", "#..."],
    "▮": ["#####"] * 7,
}
CARON, ACUTE, RING = (
    [".#.#.", "..#..", "....."],
    ["...#.", "..#..", "....."],
    ["..#..", ".#.#.", "..#.."],
)
COMPOSED = {
    "Á": ("A", ACUTE),
    "Č": ("C", CARON),
    "É": ("E", ACUTE),
    "Ě": ("E", CARON),
    "Ň": ("N", CARON),
    "Ř": ("R", CARON),
    "Š": ("S", CARON),
    "Ů": ("U", RING),
    "Ý": ("Y", ACUTE),
    "Ž": ("Z", CARON),
}


class Grid:
    def __init__(self, w: int, h: int, fill: int) -> None:
        self.w, self.h = w, h
        self.px = bytearray([fill]) * (w * h)

    def put(self, x: int, y: int, c: int) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y * self.w + x] = c

    def get(self, x: int, y: int) -> int:
        return self.px[y * self.w + x] if 0 <= x < self.w and 0 <= y < self.h else NIGHT

    def rect(self, x: int, y: int, w: int, h: int, c: int) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.put(xx, yy, c)

    def stamp(self, cells: set[tuple[int, int]], c: int) -> None:
        for x, y in cells:
            self.put(x, y, c)


def glyph(ch: str) -> list[str]:
    if ch in COMPOSED:
        base, accent = COMPOSED[ch]
        return accent + FONT[base]
    rows = FONT[ch]
    return ["." * len(rows[0])] * 3 + rows


def text_cells(s: str, x: int, y: int) -> tuple[set[tuple[int, int]], int]:
    cells: set[tuple[int, int]] = set()
    cx = x
    for ch in s:
        if ch == " ":
            cx += 4
            continue
        rows = glyph(ch)
        for gy, row in enumerate(rows):
            for gx, bit in enumerate(row):
                if bit == "#":
                    cells.add((cx + gx, y + gy))
        cx += len(rows[0]) + 1
    return cells, cx - x - 1


def text(g: Grid, s: str, y: int, c: int, x: int | None = None, right: int | None = None) -> int:
    _, width = text_cells(s, 0, 0)
    if x is None:
        x = right - width + 1 if right is not None else (g.w - width) // 2
    cells, _ = text_cells(s, x, y)
    g.stamp(cells, c)
    return width


def cut(x: int, y: int, x0: int, y0: int, x1: int, y1: int, c: int) -> bool:
    """True in the chamfered corners (depth c) of the box [x0, x1) × [y0, y1)."""
    west, east, north, south = x - x0, x1 - 1 - x, y - y0, y1 - 1 - y
    return min(west + north, east + north, west + south, east + south) < c


def inside(x: int, y: int, x0: int, y0: int, x1: int, y1: int, c: int = 0) -> bool:
    return x0 <= x < x1 and y0 <= y < y1 and not cut(x, y, x0, y0, x1, y1, c)


# Display capitals for the title: 20×24, five-pixel strokes, chamfered like cut stencils.
def title_letter(ch: str) -> set[tuple[int, int]]:
    def on(x: int, y: int) -> bool:
        if ch == "O":
            return inside(x, y, 0, 0, 20, 24, 3) and not inside(x, y, 5, 5, 15, 19, 1)
        bowl = inside(x, y, 0, 0, 20, 15, 3) and not inside(x, y, 5, 5, 15, 10, 1)
        if ch == "P":
            return x < 5 or bowl
        if ch == "R":
            lean = 9 + (y - 15) * 6 // 8
            return x < 5 or bowl or (y >= 15 and lean <= x < lean + 5)
        if ch == "A":
            return (
                inside(x, y, 0, 0, 20, 24, 3)
                and not inside(x, y, 5, 5, 15, 10, 1)
                and not (5 <= x < 15 and y >= 15)
            )
        if ch == "Z":
            start = round(14 - (y - 5) * 14 / 13)
            return y < 5 or y >= 19 or start <= x < start + 6
        if ch == "V":
            t = max(0, y - 9) / 14
            left = round(t * 6)
            right = 15 - round(t * 6)
            return left <= x < left + 5 or right <= x < right + 5
        raise ValueError(ch)

    return {(x, y) for y in range(24) for x in range(20) if on(x, y)}


def ring(cx: float, cy: float, r0: float, r1: float) -> set[tuple[int, int]]:
    return {
        (x, y)
        for y in range(int(cy - r1) - 1, int(cy + r1) + 2)
        for x in range(int(cx - r1) - 1, int(cx + r1) + 2)
        if r0 <= ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5 < r1
    }


def hemicycle(
    cx: float, cy: float, r_in: float, r_out: float, rows: int, total: int
) -> list[tuple[int, int, float, float]]:
    """200 seats in rows whose seat counts follow each row's radius: (row, k, angle, radius)."""
    radii = [r_in + i * (r_out - r_in) / (rows - 1) for i in range(rows)]
    counts = [round(total * r / sum(radii)) for r in radii]
    i = rows - 1
    while sum(counts) != total:
        counts[i] += 1 if sum(counts) < total else -1
        i = (i - 1) % rows
    seats = []
    for row, (r, n) in enumerate(zip(radii, counts, strict=True)):
        for k in range(n):
            seats.append((row, k, math.pi - (k + 0.5) * math.pi / n, r))
    return seats


def render_pixel() -> None:
    g = Grid(GRID_W, GRID_H, NIGHT)
    cx, cy = 108, 184  # the chamber's centre, on the floor line

    # Stage glow: an ordered (Bayer) dither from night through deep to dusk.
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for y in range(GRID_H):
        for x in range(GRID_W):
            if y > cy + 3:
                continue
            v = max(0.0, min(1.0, (128 - math.hypot(x + 0.5 - cx, (y + 0.5 - cy) * 1.25)) / 84))
            threshold = (bayer[y % 4][x % 4] + 0.5) / 16
            if v < 0.5:
                g.put(x, y, DEEP if 2 * v > threshold else NIGHT)
            else:
                g.put(x, y, DUSK if 2 * v - 1 > threshold * 1.6 else DEEP)

    # Frame with notched corners.
    for x in range(4, GRID_W - 4):
        g.put(x, 3, SLATE)
        g.put(x, GRID_H - 4, SLATE)
    for y in range(4, GRID_H - 4):
        g.put(3, y, SLATE)
        g.put(GRID_W - 4, y, SLATE)

    # Status line.
    text(g, "200 POSLANCŮ", 8, FOG, x=10)
    text(g, "OD ROKU 2021", 8, FOG, right=GRID_W - 11)

    # Title: banded fill, one-pixel outline, three-pixel extrusion.
    letters = "ROZPRAVA"
    step, top = 23, 27
    left = (GRID_W - (len(letters) * step - 3) - 3) // 2
    body = set()
    for i, ch in enumerate(letters):
        body |= {(left + i * step + x, top + y) for x, y in title_letter(ch)}
    for k in (3, 2, 1):
        g.stamp({(x + k, y + k) for x, y in body}, DEEP if k == 3 else DUSK)
    outline = {(x + dx, y + dy) for x, y in body for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - body
    g.stamp(outline, NIGHT)
    for x, y in body:
        band = y - top
        g.put(x, y, PAPER if band < 9 else FOG if band < 16 else SLATE)

    text(g, "CO VE SNĚMOVNĚ OPRAVDU ZAZNĚLO", 59, PAPER)

    # The chamber: 200 seats, 3×3, bevelled; a handful lit by the query.
    seats = hemicycle(cx, cy - 2, 30, 82, 8, 200)
    rand = random.Random(20211021)
    lit: set[int] = set()
    sectors = 14
    for i in range(sectors):
        lo, hi = math.pi - (i + 1) * math.pi / sectors, math.pi - i * math.pi / sectors
        pool = [j for j, s in enumerate(seats) if lo <= s[2] < hi]
        lit.add(rand.choice(pool))
    target = min(
        (j for j, s in enumerate(seats) if 3 <= s[0] <= 5),
        key=lambda j: abs(seats[j][2] - 0.62),
    )
    lit.add(target)

    def seat_at(j: int, scale: int, ox: float, oy: float) -> tuple[int, int]:
        _, _, t, r = seats[j]
        return round(ox + (cx + r * math.cos(t) - ox) * scale), round(
            oy + (cy - 2 - r * math.sin(t) - oy) * scale
        )

    def draw_seat(
        x: int, y: int, size: int, on: bool, clip: set[tuple[int, int]] | None = None
    ) -> None:
        base, light, shade = (MATCH, PAPER, MATCH_SHADE) if on else (SLATE, FOG, DUSK)
        for yy in range(size):
            for xx in range(size):
                px, py = x - size // 2 + xx, y - size // 2 + yy
                if clip is not None and (px, py) not in clip:
                    continue
                c = (
                    light
                    if xx == 0 and yy == 0
                    else shade
                    if xx == size - 1 and yy == size - 1
                    else base
                )
                g.put(px, py, c)

    for j in range(len(seats)):
        x, y = seat_at(j, 1, cx, cy)
        draw_seat(x, y, 3, j in lit)

    # Floor and lectern.
    for x in range(14, GRID_W - 14):
        g.put(x, cy + 3, DUSK)
    g.rect(cx - 7, cy - 6, 15, 8, DUSK)
    g.rect(cx - 6, cy - 5, 13, 6, SLATE)
    g.rect(cx - 6, cy - 5, 13, 1, FOG)
    g.rect(cx, cy - 11, 1, 6, FOG)
    g.rect(cx - 1, cy - 13, 3, 2, PAPER)

    # Magnifier: the lens doubles the seats beneath it.
    lx, ly = seat_at(target, 1, cx, cy)
    lx, ly = lx + 2, ly + 1
    lens_r = 16
    glass = ring(lx, ly, 0, lens_r - 1)
    g.stamp(glass, DEEP)
    for j in range(len(seats)):
        x, y = seat_at(j, 2, lx + 0.5, ly + 0.5)
        if abs(x - lx) < lens_r + 4 and abs(y - ly) < lens_r + 4:
            draw_seat(x, y, 6, j in lit, clip=glass)
    # Glare: a short arc inside the rim, upper left.
    for a in range(200, 252, 4):
        g.put(
            round(lx + 0.5 + 11 * math.cos(math.radians(a)) - 0.5),
            round(ly + 0.5 + 11 * math.sin(math.radians(a)) - 0.5),
            PAPER,
        )
    handle = set()
    for step_ in range(lens_r + 1, lens_r + 15):
        hx, hy = lx + step_ * 0.7071, ly + step_ * 0.7071
        handle |= {(round(hx) + dx, round(hy) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    handle_outline = {
        (x + dx, y + dy) for x, y in handle for dx in (-1, 0, 1) for dy in (-1, 0, 1)
    } - handle
    g.stamp(handle_outline - glass, NIGHT)
    g.stamp(handle, CORAL)
    g.stamp(ring(lx, ly, lens_r + 1, lens_r + 2), NIGHT)
    g.stamp(ring(lx, ly, lens_r - 1, lens_r + 1), PAPER)
    g.stamp(ring(lx, ly, lens_r - 2, lens_r - 1), NIGHT)

    # Search prompt with a query and a cursor.
    bx0, by0, bx1, by1 = 18, 196, GRID_W - 19, 212
    g.rect(bx0 + 1, by0 + 1, bx1 - bx0 - 1, by1 - by0 - 1, NIGHT)
    for x in range(bx0 + 1, bx1):
        g.put(x, by0, PAPER)
        g.put(x, by1, PAPER)
    for y in range(by0 + 1, by1):
        g.put(bx0, y, PAPER)
        g.put(bx1, y, PAPER)
    w = text(g, "▶", 198, CORAL, x=bx0 + 6)
    w2 = text(g, "HLEDAT: DŮCHODY", 198, PAPER, x=bx0 + 6 + w + 5)
    g.rect(bx0 + 6 + w + 5 + w2 + 3, 201, 5, 7, CORAL)

    text(g, "DOSLOVNÉ CITACE", 219, PAPER)
    text(g, "S ODKAZEM NA STENOZÁZNAM", 232, FOG)
    text(g, "▶ ODKAZ V BIO", 249, CORAL)

    big = bytearray()
    for y in range(GRID_H):
        row = bytes(b for b in g.px[y * GRID_W : (y + 1) * GRID_W] for _ in range(SCALE))
        big += row * SCALE
    png = OUT / "rozprava-pixel-art.png"
    write_png(png, GRID_W * SCALE, GRID_H * SCALE, PALETTE, bytes(big))
    print(png.relative_to(OUT.parent.parent.parent))


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the Rozprava Instagram posters.")
    parser.add_argument("posters", nargs="*", choices=[*HTML_POSTERS, "pixel"], default=[])
    args = parser.parse_args()
    chosen = args.posters or [*HTML_POSTERS, "pixel"]
    if html := [name for name in chosen if name in HTML_POSTERS]:
        render_html(html)
    if "pixel" in chosen:
        render_pixel()


if __name__ == "__main__":
    main()
