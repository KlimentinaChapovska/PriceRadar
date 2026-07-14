"""Raw stage models — output of the Fetcher, input to the Parser."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RawPage(BaseModel):
    """A downloaded HTML page."""

    url: str
    content: str                             # decoded HTML body
    status_code: int
    headers: dict[str, str] = Field(default_factory=dict)
    fetched_at: datetime
    encoding: str = "utf-8"
    cache_hit: bool = False                  # True when served from cache

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class RawResponse(BaseModel):
    """A downloaded JSON API response."""

    url: str
    data: Any                                # dict | list — whatever the API returned
    status_code: int
    headers: dict[str, str] = Field(default_factory=dict)
    fetched_at: datetime
    cache_hit: bool = False

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300
