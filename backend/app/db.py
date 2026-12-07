from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


def make_engine(url: str = DATABASE_URL, **kwargs):
    if url.startswith("sqlite"):
        kwargs.setdefault("connect_args", {"check_same_thread": False})
    elif url.startswith("postgresql"):
        # A database created with LANG=C gets SQL_ASCII encoding, and psycopg then returns text as
        # bytes (API 500 on guides and customers). Force UTF-8 on the connection. Still create the
        # database with ENCODING 'UTF8' (see backend/README.md).
        kwargs.setdefault("connect_args", {"client_encoding": "utf8"})
    return create_engine(url, pool_pre_ping=True, **kwargs)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
