"""Conversation memory: LangGraph checkpoints stored in Postgres (schema `agent`)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection, sql
from psycopg.conninfo import make_conninfo

from olist_agent.config import Settings


def memory_conninfo(settings: Settings) -> str:
    """Connection string for the owner role, with search_path set to the memory schema."""
    required = {
        "POSTGRES_DB": settings.postgres_db,
        "POSTGRES_USER": settings.postgres_user,
        "POSTGRES_PASSWORD": settings.postgres_password,
    }
    missing = [name for name, value in required.items() if value is None]
    if missing:
        raise ValueError(f"Conversation memory needs {', '.join(missing)} in the environment")
    return make_conninfo(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        options=f"-c search_path={settings.agent_memory_schema}",
    )


@asynccontextmanager
async def open_checkpointer(settings: Settings) -> AsyncIterator[AsyncPostgresSaver]:
    """Create the schema and checkpoint tables if needed, then yield the saver."""
    conninfo = memory_conninfo(settings)
    async with await AsyncConnection.connect(conninfo, autocommit=True) as conn:
        schema = sql.Identifier(settings.agent_memory_schema)
        await conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema))
    async with AsyncPostgresSaver.from_conn_string(conninfo) as saver:
        await saver.setup()  # idempotent: runs only migrations that are not applied yet
        yield saver
