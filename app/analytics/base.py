"""Abstract base for analytics engines."""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd
from sqlalchemy.orm import Session

from app.services.base import BaseService


class BaseAnalytics(BaseService, ABC):
    """Analytics classes extend BaseService (they need DB access)
    and return DataFrames or Plotly figures."""

    @abstractmethod
    def to_dataframe(self) -> pd.DataFrame:
        """Return the core dataset for this analytics domain."""
