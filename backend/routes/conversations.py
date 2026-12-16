from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from groq import APIError
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth_dependencies import get_current_user
from database import engine
from document_service import read_attachment_text
from groq_service import generate_question_lists, requirements_chat
from question_chat_service import finalize_requirements, generate_chat_question_documents
from models import ChatMessage, Conversation, MessageAttachment, MessageOrder, Project, User

router = APIRouter(tags=["Conversations"])
MAX_GROQ_CHAT_HISTORY_CHARACTERS = 3_000


@router.get("/health", include_in_schema=False)
def health_check():
    """Lightweight liveness endpoint for local tooling and health probes."""
    return {"status": "ok"}


def get_owned_conversation(session: Session, conversation_id: UUID, user_id: str) -> Conversation:
    conversation = session.scalar(
        select(Conversation)
        .join(Project, Conversation.project_id == Project.id)
        .where(Conversation.id == str(conversation_id), Project.owner_id == user_id)
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


class ConversationCreate(BaseModel):
    feature: Literal["requirements", "planning"]


@router.post("/api/projects/{project_id}/conversations", status_code=201)
def create_conversation(
    project_id: UUID,
    data: ConversationCreate,
    response: Response,
    current_user: User = Depends(get_current_user),
):
    with Session(engine) as session:
        project = session.scalar(select(Project).where(
            Project.id == str(project_id), Project.owner_id == current_user.id
        ))
        if not project:
            raise HTTPException(status_code=404, detail="Project not found.")
        statement = select(Conversation).where(
            Conversation.project_id == project.id, Conversation.feature == data.feature
        )
        conversation = session.scalar(statement)
        if conversation:
            response.status_code = 200
        else:
            conversation = Conversation(project_id=project.id, feature=data.feature)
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
        return {"id": conversation.id, "project_id": conversation.project_id, "feature": conversation.feature}


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=10000)


class ChatRequest(BaseModel):
    content: str | None = Field(default=None, max_length=10000)
    uploaded_message_id: UUID | None = None


@router.post("/api/conversations/{conversation_id}/messages", status_code=201)
def save_message(conversation_id: UUID, data: MessageCreate, current_user: User = Depends(get_current_user)):
    content = data.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    with Session(engine) as session:
        conversation = get_owned_conversation(session, conversation_id, current_user.id)
        message = ChatMessage(conversation_id=conversation.id, role="user", content=content)
        session.add(message)
        session.flush()
        session.add(MessageOrder(message_id=message.id))
        session.commit()
        session.refresh(message)
        return {"id": message.id, "conversation_id": message.conversation_id, "role": message.role, "content": message.content}


@router.get("/api/conversations/{conversation_id}/messages")
def get_messages(conversation_id: UUID, current_user: User = Depends(get_current_user)):
    with Session(engine) as session:
        conversation = get_owned_conversation(session, conversation_id, current_user.id)
        statement = (select(ChatMessage)
            .join(MessageOrder, MessageOrder.message_id == ChatMessage.id)
            .where(ChatMessage.conversation_id == conversation.id)
            .order_by(MessageOrder.sequence))
        messages = session.scalars(statement).all()
        message_ids = [message.id for message in messages]
        attachments = session.scalars(select(MessageAttachment).where(
            MessageAttachment.message_id.in_(message_ids)
        )).all()
        return [{
            "id": message.id, "role": message.role, "content": message.content,
            "created_at": message.created_at,
            "attachments": [{"id": attachment.id, "filename": attachment.original_filename}
                for attachment in attachments if attachment.message_id == message.id],
        } for message in messages]


@router.post("/api/conversations/{conversation_id}/attachments", status_code=201)
async def upload_attachment(
    conversation_id: UUID,
    file: UploadFile = File(...),
    content: str = Form(default="", max_length=10000),
    current_user: User = Depends(get_current_user),
):
    with Session(engine) as session:
        conversation = get_owned_conversation(session, conversation_id, current_user.id)
        filename = (file.filename or "").replace("\\", "/").split("/")[-1]
        if not filename.lower().endswith(".txt"):
            raise HTTPException(status_code=400, detail="Please upload a TXT file.")
        if len(filename) > 255:
            raise HTTPException(status_code=400, detail="Filename is too long.")
        file_content = await file.read(1_000_001)
        if len(file_content) > 1_000_000:
            raise HTTPException(status_code=413, detail="File is too large.")
        try:
            file_content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="File must contain UTF-8 text.")
        upload_dir = Path(__file__).resolve().parent.parent / "uploads"
        upload_dir.mkdir(exist_ok=True)
        storage_key = f"{uuid4()}.txt"
        file_path = upload_dir / storage_key
        message = ChatMessage(conversation_id=conversation.id, role="user", content=content.strip())
        created_file = False
        try:
            with file_path.open("xb") as saved_file:
                created_file = True
                saved_file.write(file_content)
            session.add(message)
            session.flush()
            session.add(MessageOrder(message_id=message.id))
            attachment = MessageAttachment(message_id=message.id, original_filename=filename, storage_key=storage_key)
            session.add(attachment)
            session.commit()
            session.refresh(attachment)
        except Exception:
            session.rollback()
            if created_file:
                file_path.unlink(missing_ok=True)
            raise
        return {
            "message_id": message.id, "conversation_id": conversation.id, "content": message.content,
            "attachment": {"id": attachment.id, "filename": attachment.original_filename},
        }


@router.get("/api/attachments/{attachment_id}")
def download_attachment(attachment_id: UUID, current_user: User = Depends(get_current_user)):
    with Session(engine) as session:
        attachment = session.scalar(
            select(MessageAttachment)
            .join(ChatMessage, MessageAttachment.message_id == ChatMessage.id)
            .join(Conversation, ChatMessage.conversation_id == Conversation.id)
            .join(Project, Conversation.project_id == Project.id)
            .where(MessageAttachment.id == str(attachment_id), Project.owner_id == current_user.id)
        )
        if not attachment:
            raise HTTPException(status_code=404, detail="Attachment not found.")
        upload_dir = (Path(__file__).resolve().parent.parent / "uploads").resolve()
        file_path = (upload_dir / attachment.storage_key).resolve()
        if file_path.parent != upload_dir or not file_path.is_file():
            raise HTTPException(status_code=404, detail="File not found.")
        return FileResponse(path=file_path, filename=attachment.original_filename, media_type="text/plain")


@router.post("/api/conversations/{conversation_id}/chat")
def chat_with_requirements(
    conversation_id: UUID,
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    content = (data.content or "").strip()
    if data.uploaded_message_id and content:
        raise HTTPException(status_code=400, detail="Send either content or an uploaded message ID, not both.")
    if not data.uploaded_message_id and not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    with Session(engine) as session:
        conversation = get_owned_conversation(session, conversation_id, current_user.id)
        if conversation.feature != "requirements":
            raise HTTPException(status_code=400, detail="This endpoint is for requirements conversations.")
        statement = (select(ChatMessage)
            .join(MessageOrder, MessageOrder.message_id == ChatMessage.id)
            .where(ChatMessage.conversation_id == conversation.id, ChatMessage.role.in_(["user", "assistant"]))
            .order_by(MessageOrder.sequence.desc()).limit(20))
        recent_messages = list(reversed(session.scalars(statement).all()))
        message_ids = [message.id for message in recent_messages]
        attachments = session.scalars(select(MessageAttachment).where(
            MessageAttachment.message_id.in_(message_ids)
        )).all()

        # Only a user message with an attachment at the end of this conversation may be used.
        if data.uploaded_message_id:
            uploaded_id = str(data.uploaded_message_id)
            if (not recent_messages or recent_messages[-1].id != uploaded_id
                    or recent_messages[-1].role != "user"
                    or not any(item.message_id == uploaded_id for item in attachments)):
                raise HTTPException(status_code=409, detail="The uploaded message is not the latest attachment message in this conversation.")

        history = []
        document_warnings = []
        remaining_characters = 24_000
        for message in reversed(recent_messages):
            parts = []
            if message.content:
                parts.append(message.content)
            for attachment in attachments:
                if attachment.message_id != message.id:
                    continue
                if remaining_characters <= 0:
                    document_warnings.append(f"{attachment.original_filename} was skipped: the document context limit was reached.")
                    parts.append("[An attachment was skipped due to the context limit.]")
                    continue
                try:
                    result = read_attachment_text(attachment.storage_key)
                except (OSError, UnicodeError):
                    raise HTTPException(status_code=409, detail="A chat attachment could not be read.")
                text = result["text"][:remaining_characters]
                remaining_characters -= len(text)
                if result["truncated"] or len(text) < len(result["text"]):
                    document_warnings.append(f"{attachment.original_filename} was shortened.")
                    parts.append("[The following attachment is incomplete.]")
                parts.append(f"Attachment: {attachment.original_filename}\n{text}")
            if parts:
                history.append({"role": message.role, "content": "\n\n".join(parts)})
        history.reverse()

    if not data.uploaded_message_id:
        history.append({"role": "user", "content": content})

    # Hard-cap the complete payload sent to Groq, including normal messages and attachments.
    # Walk backward so the latest user message and newest context are kept first.
    remaining_history_characters = MAX_GROQ_CHAT_HISTORY_CHARACTERS
    bounded_history = []
    context_was_trimmed = False
    for message in reversed(history):
        text = message.get("content", "")
        excerpt = text[:remaining_history_characters]
        if len(excerpt) < len(text):
            context_was_trimmed = True
        if excerpt:
            bounded_history.append({"role": message["role"], "content": excerpt})
            remaining_history_characters -= len(excerpt)
        if remaining_history_characters <= 0:
            if len(bounded_history) < len(history):
                context_was_trimmed = True
            break
    history = list(reversed(bounded_history))
    if context_was_trimmed:
        warning = "Conversation context was shortened to fit Groq's request limit."
        if warning not in document_warnings:
            document_warnings.append(warning)
    print("GROQ CHAT HISTORY CHARS:", sum(len(item["content"]) for item in history))

    try:
        reply = requirements_chat(history)
    except ValueError:
        raise HTTPException(status_code=503, detail="Chat service is not configured or returned an empty reply.")
    except APIError as exc:
        cause = exc.__cause__ or exc.__context__
        print(
            "GROQ CHAT API ERROR:",
            "status=", getattr(exc, "status_code", None),
            "type=", type(exc).__name__,
            "detail=", str(exc),
            "underlying=", repr(cause),
        )
        raise HTTPException(
            status_code=502,
            detail="Could not get a reply from Groq.",
        ) from exc

    with Session(engine) as session:
        # Recheck ownership before saving after the external API call.
        get_owned_conversation(session, conversation_id, current_user.id)
        if not data.uploaded_message_id:
            user_message = ChatMessage(conversation_id=str(conversation_id), role="user", content=content)
            session.add(user_message)
            session.flush()
            session.add(MessageOrder(message_id=user_message.id))
        assistant_message = ChatMessage(conversation_id=str(conversation_id), role="assistant", content=reply)
        session.add(assistant_message)
        session.flush()
        session.add(MessageOrder(message_id=assistant_message.id))
        session.commit()
    return {"reply": reply, "document_warnings": document_warnings}


class QuestionGenerationRequest(BaseModel):
    attachment_id: UUID


@router.post("/api/conversations/{conversation_id}/question-lists")
def create_question_lists(
    conversation_id: UUID,
    data: QuestionGenerationRequest,
    current_user: User = Depends(get_current_user),
):
    with Session(engine) as session:
        conversation = get_owned_conversation(session, conversation_id, current_user.id)
        if conversation.feature != "requirements":
            raise HTTPException(status_code=400, detail="This must be a requirements conversation.")
        statement = (select(MessageAttachment)
            .join(ChatMessage, MessageAttachment.message_id == ChatMessage.id)
            .where(MessageAttachment.id == str(data.attachment_id), ChatMessage.conversation_id == conversation.id))
        attachment = session.scalar(statement)
        if not attachment:
            raise HTTPException(status_code=404, detail="Attachment not found in this conversation.")
        storage_key = attachment.storage_key
    try:
        result = read_attachment_text(storage_key)
    except (OSError, UnicodeError):
        raise HTTPException(status_code=409, detail="Attachment could not be read.")
    if result["truncated"]:
        raise HTTPException(status_code=400, detail="The document is too long for this first version.")
    if not result["text"].strip():
        raise HTTPException(status_code=400, detail="The document is empty.")
    try:
        questions = generate_question_lists(result["text"])
    except ValidationError:
        raise HTTPException(status_code=502, detail="Groq returned questions in an unexpected format.")
    except ValueError:
        raise HTTPException(status_code=503, detail="The question service is not configured or returned no response.")
    except APIError:
        raise HTTPException(status_code=502, detail="Could not generate questions using Groq.")
    return questions


@router.post("/api/conversations/{conversation_id}/question-documents", status_code=201)
def create_question_documents(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
):
    return generate_chat_question_documents(conversation_id, current_user.id)


@router.post("/api/conversations/{conversation_id}/requirements/finalize", status_code=201)
def finalize_conversation_requirements(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
):
    return finalize_requirements(conversation_id, current_user.id)