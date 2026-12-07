"""Turn the olist-agent graphs into an Ask function: question in, AgentOutcome out."""

from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool
from langgraph.graph.state import CompiledStateGraph
from olist_agent.graph import build_graph
from olist_agent.workflow import build_workflow

from olist_eval.extract import from_react, from_workflow
from olist_eval.runner import Ask

type Mode = Literal["workflow", "react"]


def workflow_ask(workflow: CompiledStateGraph) -> Ask:
    async def ask(question: str):
        # no checkpointer: every case is a new conversation without memory
        state = await workflow.ainvoke({"question": question})
        return from_workflow(state)

    return ask


def react_ask(graph: CompiledStateGraph, *, max_steps: int) -> Ask:
    async def ask(question: str):
        # same step limit as the CLI: one LLM call + its tools = 2 graph steps
        config = {"recursion_limit": 2 * max_steps + 1}
        state = await graph.ainvoke({"messages": [HumanMessage(question)]}, config)
        return from_react(state["messages"])

    return ask


def build_ask(mode: Mode, model: BaseChatModel, tools: list[BaseTool], *, max_steps: int) -> Ask:
    if mode == "workflow":
        return workflow_ask(build_workflow(model, tools))
    return react_ask(build_graph(model, tools), max_steps=max_steps)
