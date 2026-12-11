from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.graph import SalesContext, sales_graph
from app.agent.tools import ToolContext
from app.config import Settings, get_settings
from app.db import get_session
from app.models import Conversation, Message

app = FastAPI(title="AI Sales Rep")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    conversation_id: UUID | None = None


class ChatResponse(BaseModel):
    reply: str
    conversation_id: UUID


@lru_cache
def get_openai_client() -> OpenAI:
    return OpenAI(api_key=get_settings().openai_api_key.get_secret_value())


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
def chat(
    request: ChatRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[OpenAI, Depends(get_openai_client)],
    session: Annotated[Session, Depends(get_session)],
) -> ChatResponse:
    if request.conversation_id is None:
        conversation = Conversation()
        session.add(conversation)
    else:
        conversation = session.get(Conversation, request.conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")

    history = [{"role": m.role, "content": m.content} for m in conversation.messages]
    user_message = {"role": "user", "content": request.message}
    ctx = ToolContext(
        session=session,
        conversation=conversation,
        client=client,
        embedding_model=settings.embedding_model,
    )
    status = conversation.lead.status if conversation.lead else None
    reply = sales_graph.invoke(
        {
            "messages": history + [user_message],
            "status": status,
        },
        context=SalesContext(client=client, model=settings.agent_model, tool_ctx=ctx),
        config={"recursion_limit": 10},
    )["reply"]

    conversation.messages.append(Message(role="user", content=request.message))
    conversation.messages.append(Message(role="assistant", content=reply))
    session.commit()
    return ChatResponse(reply=reply, conversation_id=conversation.id)
