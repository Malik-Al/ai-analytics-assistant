"""FastAPI application and its composition root (lifespan)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import uvicorn
from fastapi import FastAPI
from langchain_openai import ChatOpenAI
from olist_agent.config import get_settings
from olist_agent.mcp_tools import open_mcp_tools
from olist_agent.memory import open_checkpointer
from olist_agent.workflow import build_workflow

from olist_api.routes import router

Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open long-lived resources once at startup and close them at shutdown."""
    settings = get_settings()
    model = ChatOpenAI(model=settings.agent_model, temperature=0)
    # one MCP server process and one checkpointer for the whole app, shared by all requests
    async with open_mcp_tools(settings) as tools, open_checkpointer(settings) as checkpointer:
        app.state.workflow = build_workflow(model, tools, checkpointer=checkpointer)
        yield  # the app serves requests while we are paused here


def create_app(lifespan: Lifespan = lifespan) -> FastAPI:
    """App factory: tests pass their own lifespan with a workflow on fakes."""
    app = FastAPI(title="Olist Analytics Assistant API", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app


def run() -> None:
    """Local dev server: olist-api."""
    uvicorn.run("olist_api.main:create_app", factory=True, host="127.0.0.1", port=8000)
