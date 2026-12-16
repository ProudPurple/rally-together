"""Alembic environment: uses the connection Rally passes in, or ``RALLY_DB_URL`` from the CLI."""

from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine

from backend.db.models import Base

target_metadata = Base.metadata


def run() -> None:
    """Run migrations on the provided connection (app) or a fresh engine (CLI)."""
    conn = context.config.attributes.get("connection")
    if conn is not None:
        context.configure(connection=conn, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
        return
    url = os.environ.get("RALLY_DB_URL", "sqlite:///rally-dev.db")
    with create_engine(url).connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata, render_as_batch=True
        )
        with context.begin_transaction():
            context.run_migrations()


run()
