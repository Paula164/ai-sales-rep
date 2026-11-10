"""Download the PostHog pages our sales agent will answer from (phase 2: RAG).

Run it with: uv run python scripts/download_docs.py
"""

from pathlib import Path
from urllib.request import urlopen

BASE_URL = "https://posthog.com"
OUTPUT_DIR = Path("data/docs")

# Pages a lead is likely to ask about: what PostHog is, prices, products, setup, privacy.
PAGES = [
    "docs/how-posthog-works",
    "pricing",
    "docs/billing/common-questions",
    "docs/product-analytics",
    "docs/session-replay",
    "docs/feature-flags",
    "docs/experiments",
    "docs/getting-started/install",
    "docs/privacy/gdpr-compliance",
    "docs/privacy/data-storage",
]


def download(page: str) -> str:
    with urlopen(f"{BASE_URL}/{page}.md", timeout=30) as response:
        return response.read().decode("utf-8")


def clean(markdown: str) -> str:
    """Drop the note PostHog adds for AI agents at the top of every page."""
    lines = markdown.splitlines()
    if lines and lines[0].startswith("> AI agents:"):
        lines = lines[1:]
    return "\n".join(lines).strip() + "\n"


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for page in PAGES:
        path = OUTPUT_DIR / (page.replace("/", "_") + ".md")
        path.write_text(clean(download(page)), encoding="utf-8")
        print(f"{path}  ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
