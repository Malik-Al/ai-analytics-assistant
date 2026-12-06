"""Fakes for API tests: a workflow stand-in and a client wired to it (no OpenAI, MCP, Postgres)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from olist_api.main import create_app


class FakeWorkflow:
    """Duck-typed stand-in for the compiled workflow.

    ainvoke returns `state`; astream yields the scripted `stream` items, then raises `error`.
    """

    def __init__(
        self,
        state: dict | None = None,
        stream: list[tuple[str, Any]] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.state = state or {}
        self.stream = stream or []
        self.error = error
        self.calls: list[tuple[dict, dict]] = []  # (input, config) of every ainvoke/astream

    async def ainvoke(self, input: dict, config: dict) -> dict:
        self.calls.append((input, config))
        return self.state

    async def astream(self, input: dict, config: dict, **kwargs: Any) -> AsyncIterator[Any]:
        self.calls.append((input, config))
        for item in self.stream:
            yield item
        if self.error:
            raise self.error


def make_client(workflow: FakeWorkflow) -> TestClient:
    @asynccontextmanager
    async def fake_lifespan(app: FastAPI):
        app.state.workflow = workflow
        yield

    return TestClient(create_app(lifespan=fake_lifespan))


def parse_sse(body: str) -> list[tuple[str, dict]]:
    """'event: x\\ndata: {...}\\n\\n' blocks -> [(event, data), ...]"""
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events
