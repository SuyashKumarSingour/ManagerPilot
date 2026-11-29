from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import engine
from models import ChatMessage, Conversation, Project

from sqlalchemy.exc import IntegrityError


router = APIRouter(tags=["Conversations"])

from fastapi import Response
from sqlalchemy import select

class ConversationCreate(BaseModel):
    feature: Literal["requirements", "planning"]


@router.post("/api/projects/{project_id}/conversations", status_code=201)
def create_conversation(
    project_id: UUID,
    data: ConversationCreate,
    response: Response,
):
    with Session(engine) as session:
        project = session.get(Project, str(project_id))

        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")

        statement = select(Conversation).where(
            Conversation.project_id == project.id,
            Conversation.feature == data.feature,
        )
        conversation = session.scalar(statement)

        if conversation:
            response.status_code = 200
        else:
            conversation = Conversation(
                project_id=project.id,
                feature=data.feature,
            )
            session.add(conversation)

            try:
                session.commit()
                session.refresh(conversation)
            except IntegrityError as error:
                session.rollback()

                if not error.orig.args or error.orig.args[0] != 1062:
                    raise

                conversation = session.scalar(statement)

                if conversation is None:
                    raise

                response.status_code = 200

        return {
            "id": conversation.id,
            "project_id": conversation.project_id,
            "feature": conversation.feature,
        }

class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


@router.post("/api/conversations/{conversation_id}/messages", status_code=201)
def save_message(conversation_id: UUID, data: MessageCreate):
    content = data.content.strip()

    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    with Session(engine) as session:
        conversation = session.get(Conversation, str(conversation_id))

        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        message = ChatMessage(
            conversation_id=conversation.id,
            role="user",
            content=content,
        )

        session.add(message)
        session.commit()
        session.refresh(message)

        return {
            "id": message.id,
            "conversation_id": message.conversation_id,
            "role": message.role,
            "content": message.content,
        }
@router.get("/api/conversations/{conversation_id}/messages")
def get_messages(conversation_id: UUID):
    with Session(engine) as session:
        conversation = session.get(Conversation, str(conversation_id))

        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        statement = (
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        )

        messages = session.scalars(statement).all()

        return [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at,
            }
            for message in messages
        ]