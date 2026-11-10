"""Chunk the docs in data/docs/, embed them and store them in Postgres.

Run it with: uv run python -m scripts.ingest_docs
(`-m` runs it from the project root, so `import app...` works.)
Re-run it whenever the docs or the chunking rules change (it replaces all chunks).
"""

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.rag.chunking import load_chunks
from app.rag.store import replace_chunks


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    chunks = load_chunks()
    with Session(get_engine()) as session:
        count = replace_chunks(session, client, settings.embedding_model, chunks)
        session.commit()
    print(f"Stored {count} chunks with {settings.embedding_model} embeddings")


if __name__ == "__main__":
    main()
