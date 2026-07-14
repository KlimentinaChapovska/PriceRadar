"""Result stage models — the final outputs of the pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from app.scrapers.models.normalized import NormalizedProduct


class ScrapeError(BaseModel):
    """A non-fatal error that occurred during one pipeline stage."""

    url: str | None = None
    stage: str = ""        # "fetch" | "parse" | "normalize" | "match" | "write"
    error_type: str = ""
    message: str
    timestamp: datetime


class MatchResult(BaseModel):
    """Output of the Matcher — a NormalizedProduct linked to a ProductMaster."""

    normalized: NormalizedProduct
    master_id: int | None = None          # None = no match found yet
    confidence: float = 0.0               # 0.0-1.0
    match_method: Literal[
        "barcode", "exact", "brand_size", "fuzzy", "ai", "created", "unmatched"
    ] = "unmatched"


class ScrapeResult(BaseModel):
    """Aggregate result of one complete Provider run."""

    chain_slug: str
    job_id: int | None = None             # FK to ScrapeJob DB row
    dry_run: bool = False

    # ── Counts ────────────────────────────────────────────────────────────────
    total_fetched: int = 0
    total_parsed: int = 0
    total_normalized: int = 0
    total_matched: int = 0
    total_written: int = 0

    # ── Errors ────────────────────────────────────────────────────────────────
    errors: list[ScrapeError] = Field(default_factory=list)

    # ── Timing ────────────────────────────────────────────────────────────────
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None
    status: Literal["running", "completed", "failed", "cancelled"] = "running"

    # ── Derived ───────────────────────────────────────────────────────────────
    @property
    def duration_seconds(self) -> float | None:
        if self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def parse_success_rate(self) -> float:
        if not self.total_fetched:
            return 0.0
        return self.total_parsed / self.total_fetched

    def finish(self) -> None:
        """Seal the result: record finished_at timestamp."""
        self.finished_at = datetime.now(timezone.utc)

    def add_error(
        self,
        message: str,
        stage: str = "",
        url: str | None = None,
        error_type: str = "",
    ) -> None:
        from app.utils.helpers import utcnow
        self.errors.append(
            ScrapeError(
                url=url,
                stage=stage,
                error_type=error_type or "ScraperError",
                message=message,
                timestamp=utcnow(),
            )
        )

    def summary(self) -> str:
        return (
            f"[{self.chain_slug}] "
            f"fetched={self.total_fetched} "
            f"parsed={self.total_parsed} "
            f"normalized={self.total_normalized} "
            f"matched={self.total_matched} "
            f"written={self.total_written} "
            f"errors={self.error_count} "
            f"duration={self.duration_seconds:.1f}s"
            if self.duration_seconds
            else f"[{self.chain_slug}] still running"
        )
