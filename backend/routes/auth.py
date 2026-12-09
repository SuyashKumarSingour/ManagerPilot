from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import engine
from models import LoginSession, User
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends
from auth_dependencies import get_current_user

from fastapi import Cookie
from sqlalchemy import delete


from fastapi import Response


router = APIRouter(prefix="/api/auth", tags=["Authentication"])

password_hasher = PasswordHash.recommended()


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)


@router.post("/register", status_code=201)
def register_user(data: RegisterRequest):
    name = data.name.strip()
    email = str(data.email).strip().lower()

    if not name:
        raise HTTPException(status_code=400, detail="Name cannot be empty.")

    password_hash = password_hasher.hash(data.password)

    with Session(engine) as session:
        user = User(
            name=name,
            email=email,
            password_hash=password_hash,
        )
        session.add(user)

        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()

            existing_user = session.scalar(
                select(User).where(User.email == email)
            )

            if existing_user:
                raise HTTPException(
                    status_code=409,
                    detail="An account with this email already exists.",
                ) from error

            raise

        session.refresh(user)

        return {
            "id": user.id,
            "name": user.name,
            "email": user.email,
        }



class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


@router.post("/login")
def login_user(data: LoginRequest, response: Response):
    email = str(data.email).strip().lower()

    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == email))

        if not user or not password_hasher.verify(data.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        expires_at = (
            datetime.now(timezone.utc) + timedelta(days=1)
        ).replace(tzinfo=None)

        login_session = LoginSession(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        session.add(login_session)
        session.commit()

        response.set_cookie(
            key="managerpilot_session",
            value=token,
            httponly=True,
            samesite="lax",
            secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
            max_age=24 * 60 * 60,
            path="/",
        )

        return {
            "message": "Login successful.",
            "user": {"id": user.id, "name": user.name, "email": user.email},
        }


@router.get("/me")
def read_current_user(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
    }



@router.post("/logout")
def logout_user(
    response: Response,
    session_token: str | None = Cookie(
        default=None,
        alias="managerpilot_session",
    ),
):
    if session_token:
        token_hash = hashlib.sha256(session_token.encode()).hexdigest()

        with Session(engine) as session:
            session.execute(
                delete(LoginSession).where(
                    LoginSession.token_hash == token_hash
                )
            )
            session.commit()

    response.delete_cookie(
        key="managerpilot_session",
        path="/",
        httponly=True,
        samesite="lax",
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    )

    return {"message": "Logged out."}
