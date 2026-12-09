import hashlib
from datetime import datetime, timezone

from fastapi import Cookie, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import engine
from models import LoginSession, User


def get_current_user(
    session_token: str | None = Cookie(
        default=None,
        alias="managerpilot_session",
    ),
) -> User:
    if not session_token:
        raise HTTPException(status_code=401, detail="Please log in.")

    token_hash = hashlib.sha256(session_token.encode()).hexdigest()
    current_time = datetime.now(timezone.utc).replace(tzinfo=None)

    with Session(engine) as session:
        statement = (
            select(User)
            .join(LoginSession, LoginSession.user_id == User.id)
            .where(
                LoginSession.token_hash == token_hash,
                LoginSession.expires_at > current_time,
            )
        )
        user = session.scalar(statement)

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Session is invalid or expired. Please log in.",
            )

        return user