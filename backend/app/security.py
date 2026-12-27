"""Passwords, tokens and the login throttle."""
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import get_settings
from .db import Db
from .models import User

_hasher = PasswordHasher()
_DUMMY = _hasher.hash("no such account")
_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored: str | None) -> bool:
    """Always does one hash, so timing does not reveal which e-mails have accounts."""
    try:
        return _hasher.verify(stored or _DUMMY, password) and stored is not None
    except (VerificationError, InvalidHashError):
        return False


def make_token(user_id: int) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=s.token_hours)},
                      s.jwt_secret, algorithm="HS256")


def current_user(cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
                 db: Db) -> User:
    problem = HTTPException(401, "Sign in to continue", {"WWW-Authenticate": "Bearer"})
    if cred is None:
        raise problem
    try:
        claims = jwt.decode(cred.credentials, get_settings().jwt_secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
    except jwt.InvalidTokenError:
        raise problem from None
    user = db.get(User, int(claims["sub"]))
    if user is None:
        raise problem
    return user


Signed = Annotated[User, Depends(current_user)]


class Throttle:
    """Sliding-window counter held in memory. Use Redis if you run several API processes."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window: float) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - window:
                hits.popleft()
            if len(hits) >= limit:
                raise HTTPException(429, "Too many attempts. Try again in a few minutes.",
                                    {"Retry-After": str(int(window - (now - hits[0])) + 1)})
            hits.append(now)

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


login_throttle = Throttle()
