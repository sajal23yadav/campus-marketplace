from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from .config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def get_db() -> Iterator[Session]:
    """One transaction per request: commit if the handler returns, roll back if it raises."""
    with Session(engine(), expire_on_commit=False) as db, db.begin():
        yield db


# scope="function" commits before the response is sent. With the default scope a client
# could read "accepted" while the commit is still on its way, or about to fail.
Db = Annotated[Session, Depends(get_db, scope="function")]
