import os
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    url: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=lambda: datetime.now(timezone.utc))
    state: Mapped[str] = mapped_column(String(16), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    attempt: Mapped[str | None] = mapped_column(String(36))
    summary: Mapped[dict | None] = mapped_column(JSON)
    files: Mapped[list | None] = mapped_column(JSON, deferred=True)


class Finding(Base):
    __tablename__ = "analysis_findings"
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id"), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    path: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSON)


def database_url():
    if host := os.getenv("POSTGRES_HOST"):
        return URL.create("postgresql+psycopg", username="repomind",
                          password=os.environ["POSTGRES_PASSWORD"], host=host, database="repomind")
    return os.getenv("DATABASE_URL", "sqlite:///repomind.db")


engine = create_engine(database_url(), pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


if __name__ == "__main__":
    Base.metadata.create_all(engine)
