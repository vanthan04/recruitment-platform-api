from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from app.modules.ai.domain.exceptions.ai_exceptions import (
    AiProviderException,
    InvalidAiOutputException,
)
from app.modules.ai.infrastructure.providers.provider_error import translate_provider_error
from app.modules.ai.prompts.screening_prompt import build_screening_system_prompt
from app.modules.ai.tools.tool_registries import ScreeningToolRegistry

logger = logging.getLogger("ScreeningAgent")

# A screening question needs far fewer rounds than matching (at most get_job +
# get_candidate + get_cv_analysis) — kept small so a confused model cannot loop
# forever on one request.
MAX_TOOL_CALL_ROUNDS = 5


@dataclass(frozen=True)
class ScreeningTurn:
    role: Literal["user", "assistant"]
    content: str


class ScreeningAgent:
    """Same LangGraph shape as RecruitmentAgent (one "agent" node <-> one
    ToolNode) but ending on a plain-text answer instead of a validated
    submission: a Q&A answer is prose, with no structured claim (an id, a
    score) to check against a known-real set."""

    def __init__(self, model: BaseChatModel) -> None:
        self._model = model

    async def ask(
        self,
        tools: ScreeningToolRegistry,
        question: str,
        prior_turns: list[ScreeningTurn] | None = None,
    ) -> str:
        system = build_screening_system_prompt()
        model_with_tools = self._model.bind_tools(tools.tools)

        async def agent(state: MessagesState) -> dict[str, Any]:
            response = await model_with_tools.ainvoke([SystemMessage(system), *state["messages"]])
            return {"messages": [response]}

        graph = StateGraph(MessagesState)
        graph.add_node("agent", agent)
        graph.add_node("tools", ToolNode(tools.tools, handle_tool_errors=True))
        graph.add_edge(START, "agent")
        graph.add_conditional_edges("agent", lambda state: _route_after_agent(state["messages"]))
        graph.add_edge("tools", "agent")
        compiled = graph.compile()

        seed: list[BaseMessage] = [
            HumanMessage(turn.content) if turn.role == "user" else AIMessage(turn.content)
            for turn in prior_turns or []
        ]
        seed.append(HumanMessage(question))

        try:
            result = await compiled.ainvoke(
                {"messages": seed}, {"recursion_limit": MAX_TOOL_CALL_ROUNDS * 2 + 2}
            )
        except GraphRecursionError:
            logger.warning(
                "ScreeningAgent: exceeded %s tool-call rounds without an answer",
                MAX_TOOL_CALL_ROUNDS,
            )
            raise AiProviderException(
                "The AI provider did not produce an answer within the allowed number of "
                "tool-call rounds"
            ) from None
        except Exception as error:
            raise translate_provider_error(error, logger) from error

        # `.text` joins the text blocks when a provider returns content as a list
        # of blocks (Gemini, Claude with tools), not only plain-string content.
        answer = result["messages"][-1].text.strip()
        if not answer:
            logger.warning("ScreeningAgent: model produced an empty answer")
            raise InvalidAiOutputException("The AI provider did not produce an answer")
        return answer


def _route_after_agent(messages: list[BaseMessage]) -> str:
    return "tools" if getattr(messages[-1], "tool_calls", None) else END
