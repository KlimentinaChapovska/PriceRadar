"""Alembic environment — connects migrations to the app's models and settings.

Key behaviours
──────────────
- Database URL comes from the app's Pydantic settings (reads .env), so
  you never hard-code credentials here.
- All models are imported before autogenerate runs so Alembic can diff
  the ORM metadata against the live schema.
- Supports both offline mode (generates SQL script) and online mode
  (applies directly to the database).
"""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# ── Make project root importable ──────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# ── Load app settings (reads .env) ───────────────────────────────────────────
from app.core.config import get_settings

settings = get_settings()

# ── Import all models so Alembic metadata is complete ────────────────────────
import app.db.models  # noqa: F401 — side-effect: registers all models
from app.db.base import Base

# ── Alembic Config object ─────────────────────────────────────────────────────
config = context.config

# Override the sqlalchemy.url from alembic.ini with the live app setting
config.set_main_option("sqlalchemy.url", settings.database_url)

# Set up Python logging as configured in alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadata used for autogenerate
target_metadata = Base.metadata


# ── Migration modes ───────────────────────────────────────────────────────────

def run_migrations_offline() -> None:
    """Generate a SQL script without connecting to the database."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply migrations directly to the connected database."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
