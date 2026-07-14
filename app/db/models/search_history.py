"""SearchHistory model — audit trail of user searches."""

from __future__ import annotations

from sqlalchemy import DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin


class SearchHistory(Base, PrimaryKeyMixin, TimestampMixin):
    """Records each search query for analytics and personalisation."""

    __tablename__ = "search_history"
    __table_args__ = (
        Index("ix_sh_session_id", "session_id"),
        Index("ix_sh_searched_at", "searched_at"),
        Index("ix_sh_query", "query"),
    )

    query: Mapped[str] = mapped_column(String(300), nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(100))
    result_count: Mapped[int] = mapped_column(Integer, default=0)
    filters_applied: Mapped[str | None] = mapped_column(String(500))  # JSON
    searched_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    def __repr__(self) -> str:
        return f"<SearchHistory id={self.id} query={self.query!r}>"
