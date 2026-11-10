import html
from dataclasses import dataclass
from pathlib import Path

BASE_URL = "https://posthog.com"
MAX_CHUNK_CHARS = 1500  # longer sections are split by paragraphs
MIN_CHUNK_CHARS = 200  # never close a chunk shorter than this (avoids "HTML"-only chunks)
SKIPPED_SECTIONS = {"On this page"}  # tables of contents: links only, no content


@dataclass
class Chunk:
    source: str  # canonical URL of the page, used to cite the answer
    title: str  # page title, e.g. "Common questions about billing"
    section: str  # section heading, e.g. "Can I have a trial?"
    text: str  # what gets embedded and shown to the model


def chunk_markdown(markdown: str, default_source: str = "") -> list[Chunk]:
    """Split one PostHog page into chunks, one per `##`/`###` section."""
    markdown = html.unescape(markdown)  # "&amp;" -> "&"
    title, source = "", default_source
    sections = []  # list of (heading, body lines)
    heading, body = "", []
    in_code_block = False

    for line in markdown.splitlines():
        if line.startswith("```"):
            in_code_block = not in_code_block
        if in_code_block:
            body.append(line)
        elif line.startswith("# ") and not title:
            title = line[2:].strip()
        elif line.startswith("Canonical URL:"):
            source = line.removeprefix("Canonical URL:").strip()
        elif line.startswith(("## ", "### ")):
            sections.append((heading, body))
            heading, body = line.lstrip("#").strip(), []
        else:
            body.append(line)
    sections.append((heading, body))

    chunks = []
    for heading, lines in sections:
        content = "\n".join(lines).strip()
        if not content or heading in SKIPPED_SECTIONS:
            continue
        section = heading or "Introduction"
        for part in _split_long(content):
            text = f"{title} > {section}\n\n{part}"
            chunks.append(Chunk(source=source, title=title, section=section, text=text))
    return chunks


def _split_long(content: str) -> list[str]:
    """Keep short content whole; group paragraphs of long content up to MAX_CHUNK_CHARS."""
    if len(content) <= MAX_CHUNK_CHARS:
        return [content]
    parts, current = [], ""
    for paragraph in content.split("\n\n"):
        too_long = len(current) + len(paragraph) > MAX_CHUNK_CHARS
        if len(current) >= MIN_CHUNK_CHARS and too_long:
            parts.append(current)
            current = ""
        current = f"{current}\n\n{paragraph}" if current else paragraph
    parts.append(current)
    return parts


def load_chunks(docs_dir: Path = Path("data/docs")) -> list[Chunk]:
    chunks = []
    for path in sorted(docs_dir.glob("*.md")):
        # Fallback for pages without "Canonical URL:": docs_billing_faq.md -> /docs/billing/faq
        default_source = f"{BASE_URL}/{path.stem.replace('_', '/')}"
        chunks.extend(chunk_markdown(path.read_text(encoding="utf-8"), default_source))
    return chunks
