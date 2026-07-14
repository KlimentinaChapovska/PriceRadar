"""Abstract base service class providing session injection pattern."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.logging import get_logger


class BaseService:
    """All services receive a database session via dependency injection.

    Usage::

        with get_session() as session:
            svc = ProductService(session)
            products = svc.search("γάλα")
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._log = get_logger("app")

    @property
    def session(self) -> Session:
        return self._session
