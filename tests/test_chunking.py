from app.rag.chunking import MAX_CHUNK_CHARS, chunk_markdown, load_chunks

PAGE = """# Common questions

Canonical URL: https://posthog.com/docs/faq

Intro paragraph.

## On this page

- [Can I have a trial?](#trial)

## Can I have a trial?

Yes, PostHog is free to start.

## How do I install it?

```bash
## not a heading, just a comment in code
npm install posthog-js
```
"""


def test_one_chunk_per_section_plus_intro():
    sections = [chunk.section for chunk in chunk_markdown(PAGE)]
    assert sections == ["Introduction", "Can I have a trial?", "How do I install it?"]


def test_table_of_contents_is_skipped():
    assert all(chunk.section != "On this page" for chunk in chunk_markdown(PAGE))


def test_chunk_text_starts_with_title_and_section():
    chunk = chunk_markdown(PAGE)[1]
    assert chunk.text == "Common questions > Can I have a trial?\n\nYes, PostHog is free to start."
    assert chunk.source == "https://posthog.com/docs/faq"


def test_hashes_inside_code_blocks_are_not_headings():
    install = chunk_markdown(PAGE)[2]
    assert "## not a heading" in install.text


def test_long_section_is_split_by_paragraphs():
    paragraph = "word " * 100  # ~500 chars
    page = "# Title\n\n## Long\n\n" + "\n\n".join([paragraph] * 6)
    chunks = chunk_markdown(page)
    assert len(chunks) > 1
    assert all(len(chunk.text) <= MAX_CHUNK_CHARS + 100 for chunk in chunks)


def test_real_docs_all_have_a_source():
    chunks = load_chunks()
    assert len(chunks) > 50
    assert all(chunk.source.startswith("https://posthog.com/") for chunk in chunks)
