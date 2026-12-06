"""Request and response bodies of the HTTP API (the contract with the web UI)."""

from __future__ import annotations

from pydantic import BaseModel, Field

# a JSON scalar, like the MCP server's QueryResult cells
Cell = str | int | float | bool | None


class Table(BaseModel):
    columns: list[str]
    rows: list[list[Cell]]
    truncated: bool


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    # None starts a new conversation; the server generates an id and returns it
    thread_id: str | None = Field(default=None, min_length=1, max_length=100)


class ChatResponse(BaseModel):
    thread_id: str
    answer: str
    sql: str | None = None
    table: Table | None = None
