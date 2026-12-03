"""Portfolio screenshots of a locally running Rozprava (docs/portfolio/).

    uv run python scripts/portfolio_screenshots.py [--base-url http://127.0.0.1:8000]

Desktop 1440×900 (2×) and mobile 390×844 (3×), light and dark, of the home page
with a query typed in, the results for that query, the source transcript of the
first result and its quotation card. Only loopback servers are accepted, so the
script never reads production or starts paid summaries there.
"""

import argparse
import ipaddress
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

from playwright.sync_api import Page, sync_playwright

QUERY = "novela stavebního zákona"
# The card URL with its selection ending at the first sentence end after its start.
# Offsets count Unicode code points, as in composer.js.
SENTENCE_SPAN = """() => {
  const chars = Array.from(document.querySelector("[data-card-source]").textContent);
  const url = new URL(location.href);
  const start = Number(url.searchParams.get("start"));
  for (let i = start + 1; i < chars.length; i++) {
    if (chars[i] === "." && (i + 1 === chars.length || chars[i + 1] === " ")) {
      url.searchParams.set("end", String(i + 1));
      break;
    }
  }
  return url.pathname + url.search;
}"""
OUT = Path(__file__).resolve().parent.parent / "docs/portfolio/screenshots"
DEVICES = {
    "desktop": {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2},
    "mobile": {
        "viewport": {"width": 390, "height": 844},
        "device_scale_factor": 3,
        "is_mobile": True,
        "has_touch": True,
    },
}


def loopback(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)


def shoot(page: Page, path: Path, *, freeze_start: bool = False) -> None:
    """Screenshot the viewport. `freeze_start` holds animations at their first frame,
    e.g. the highlight on a transcript paragraph opened from a result (it fades in 2 s);
    otherwise animations are finished first."""
    settle(page)
    if freeze_start:
        page.evaluate("document.getAnimations().forEach(a => { a.pause(); a.currentTime = 0; })")
    page.screenshot(
        path=str(path), animations="allow" if freeze_start else "disabled", caret="hide"
    )
    print(path.name)


def capture(base: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for device, options in DEVICES.items():
            for theme in ("light", "dark"):
                suffix = f"{device}{'-dark' if theme == 'dark' else ''}.png"
                context = browser.new_context(
                    **options, color_scheme=theme, locale="cs-CZ", base_url=base
                )
                context.add_cookies([{"name": "theme", "value": theme, "url": base}])
                page = context.new_page()

                page.goto("/")
                box = page.locator("main input[name=q]").first
                box.fill(QUERY)
                box.blur()
                shoot(page, out / f"search-{suffix}")

                page.goto(f"/hledat?q={quote_plus(QUERY)}")
                shoot(page, out / f"results-{suffix}")
                first = page.locator("ol.results article").first
                transcript = first.get_by_role("link", name="Otevřít v přepisu")
                card = first.get_by_role("link", name="Vytvořit kartu")
                transcript_href = transcript.get_attribute("href")
                card_href = card.get_attribute("href")
                assert transcript_href and card_href, "the first result has no links"

                page.goto(transcript_href)
                shoot(page, out / f"speech-{suffix}", freeze_start=True)

                page.goto(card_href)
                settle(page)
                # The result's card selects up to 280 characters, which the default
                # 1200×630 format reports as too long; end the selection at the first
                # sentence instead, as a reader would.
                page.goto(page.evaluate(SENTENCE_SPAN))
                settle(page)
                error = (page.text_content("[data-card-error]") or "").strip()
                assert not error, f"the card shows an error: {error}"
                if device == "mobile":  # controls and card sit below the source paragraph
                    page.evaluate(
                        "window.scrollTo(0, document.querySelector('[data-card-count]')"
                        ".getBoundingClientRect().top + window.scrollY - 110)"
                    )
                shoot(page, out / f"quote-card-{suffix}")
                context.close()
        browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Portfolio screenshots of a local Rozprava.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if not loopback(args.base_url):
        parser.error("only a local server (127.0.0.1 or localhost) is allowed")
    capture(args.base_url.rstrip("/"), args.out)


if __name__ == "__main__":
    main()
