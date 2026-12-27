from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..config import get_settings
from ..db import Db
from ..models import User
from ..schemas import Me, Register, Token
from ..security import Signed, hash_password, login_throttle, make_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class Login(BaseModel):
    email: EmailStr
    password: str


@router.post("/register", status_code=201)
def register(body: Register, db: Db) -> Token:
    email = body.email.lower()
    allowed = get_settings().email_domains
    if allowed and email.rpartition("@")[2] not in allowed:
        raise HTTPException(403, f"Use your campus e-mail ({', '.join(allowed)})")
    user = User(email=email, name=body.name, hostel=body.hostel, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "An account with this e-mail already exists") from None
    return Token(access_token=make_token(user.id), user=Me.model_validate(user))


@router.post("/login")
def login(body: Login, request: Request, db: Db) -> Token:
    s = get_settings()
    email = body.email.lower()
    key = f"{email}|{request.client.host if request.client else ''}"
    login_throttle.check(key, s.login_attempts, s.login_window_seconds)
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(401, "Wrong e-mail or password")
    login_throttle.clear(key)
    return Token(access_token=make_token(user.id), user=Me.model_validate(user))


@router.get("/me")
def me(user: Signed) -> Me:
    return Me.model_validate(user)
