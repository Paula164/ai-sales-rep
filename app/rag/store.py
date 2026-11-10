from openai import OpenAI
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import DocChunk
from app.rag.chunking import Chunk


def embed_texts(client: OpenAI, model: str, texts: list[str]) -> list[list[float]]:
    """Turn each text into a vector. One API call for all of them."""
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in response.data]


def replace_chunks(session: Session, client: OpenAI, model: str, chunks: list[Chunk]) -> int:
    """Delete the stored chunks and save these ones with their embeddings."""
    embeddings = embed_texts(client, model, [chunk.text for chunk in chunks])
    session.execute(delete(DocChunk))
    session.add_all(
        DocChunk(
            source=chunk.source,
            title=chunk.title,
            section=chunk.section,
            text=chunk.text,
            embedding=embedding,
        )
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    )
    return len(chunks)
