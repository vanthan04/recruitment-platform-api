from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from pydantic import ValidationError

from app.modules.ai.domain.exceptions.ai_exceptions import (
    AiProviderException,
    InvalidAiOutputException,
)
from app.modules.ai.infrastructure.providers.provider_error import translate_provider_error
from app.modules.ai.prompts.recruitment_prompt import build_recruitment_system_prompt
from app.modules.ai.schemas.matching_result_schema import (
    SUBMIT_MATCHING_RESULT_TOOL_NAME,
    MatchingResult,
    submit_matching_result_tool,
)
from app.modules.ai.tools.tool_registries import MatchingToolRegistry

logger = logging.getLogger("RecruitmentAgent")

# Enough for get_job + a few search_candidates/get_candidate calls + submit; the
# bound only stops a confused model from looping (and spending) forever on one
# request. LangGraph's recursion limit counts every node step (agent and tools
# each count), hence the * 2.
MAX_TOOL_CALL_ROUNDS = 8

_CANDIDATE_SOURCES = frozenset({"search_candidates", "get_candidate"})


class RecruitmentAgent:
    """One recruitment agent as a small LangGraph StateGraph: "agent" (the model
    with the tools bound) <-> "tools" (the registry's tools) until the model
    calls submit_matching_result or stops calling tools.

    Only the registry's tools can ever run — they are the only ones in the
    ToolNode. submit_matching_result is bound to the model so it CAN be called,
    but it is left out of the ToolNode on purpose: it is a terminal signal whose
    arguments are read and validated directly.
    """

    def __init__(self, model: BaseChatModel) -> None:
        self._model = model

    async def run(self, tools: MatchingToolRegistry, max_candidates: int) -> MatchingResult:
        system = build_recruitment_system_prompt(max_candidates)
        model_with_tools = self._model.bind_tools([*tools.tools, submit_matching_result_tool])

        async def agent(state: MessagesState) -> dict[str, Any]:
            response = await model_with_tools.ainvoke([SystemMessage(system), *state["messages"]])
            return {"messages": [response]}

        graph = StateGraph(MessagesState)
        graph.add_node("agent", agent)
        # handle_tool_errors=True: a failing tool answers the model with the error
        # (LangChain JS's ToolNode default) instead of aborting the run.
        graph.add_node("tools", ToolNode(tools.tools, handle_tool_errors=True))
        graph.add_edge(START, "agent")
        graph.add_conditional_edges("agent", lambda state: _route_after_agent(state["messages"]))
        graph.add_edge("tools", "agent")
        compiled = graph.compile()

        try:
            result = await compiled.ainvoke(
                {
                    "messages": [
                        HumanMessage(
                            "Find and rank the best-matching candidates for this job. "
                            "Start by calling get_job."
                        )
                    ]
                },
                {"recursion_limit": MAX_TOOL_CALL_ROUNDS * 2 + 2},
            )
        except GraphRecursionError:
            logger.warning(
                "RecruitmentAgent: exceeded %s tool-call rounds without a submission",
                MAX_TOOL_CALL_ROUNDS,
            )
            raise AiProviderException(
                "The AI provider did not produce a result within the allowed number of "
                "tool-call rounds"
            ) from None
        except Exception as error:
            raise translate_provider_error(error, logger) from error

        return _extract_submission(result["messages"])


def _tool_calls(message: BaseMessage) -> list[Any]:
    return list(getattr(message, "tool_calls", None) or [])


def _route_after_agent(messages: list[BaseMessage]) -> str:
    calls = _tool_calls(messages[-1])
    if not calls:
        return END
    if any(call["name"] == SUBMIT_MATCHING_RESULT_TOOL_NAME for call in calls):
        return END
    return "tools"


def _extract_submission(messages: list[BaseMessage]) -> MatchingResult:
    submission = next(
        (
            call
            for call in _tool_calls(messages[-1])
            if call["name"] == SUBMIT_MATCHING_RESULT_TOOL_NAME
        ),
        None,
    )
    if submission is None:
        logger.warning(
            "RecruitmentAgent: model stopped without calling %s", SUBMIT_MATCHING_RESULT_TOOL_NAME
        )
        raise InvalidAiOutputException("The AI provider ended its turn without submitting a result")

    try:
        parsed = MatchingResult.model_validate(submission["args"])
    except ValidationError as error:
        logger.warning(
            "RecruitmentAgent: %s failed schema validation: %s",
            SUBMIT_MATCHING_RESULT_TOOL_NAME,
            error,
        )
        raise InvalidAiOutputException() from None

    # Defense in depth: never trust a candidate id the model did not actually
    # receive from search_candidates/get_candidate in this same run.
    known = _collect_known_candidate_ids(messages)
    matches = []
    for match in parsed.matches:
        if match.candidate_id in known:
            matches.append(match)
        else:
            logger.warning(
                'RecruitmentAgent: dropped candidateId "%s" not seen in this run\'s tool results',
                match.candidate_id,
            )
    return MatchingResult(matches=matches)


def _collect_known_candidate_ids(messages: list[BaseMessage]) -> set[str]:
    tool_name_by_call_id: dict[str, str] = {}
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call.get("id"):
                    tool_name_by_call_id[call["id"]] = call["name"]

    ids: set[str] = set()
    for message in messages:
        if not isinstance(message, ToolMessage):
            continue
        if tool_name_by_call_id.get(message.tool_call_id) not in _CANDIDATE_SOURCES:
            continue
        for row in _parse_tool_message_content(message.content):
            if isinstance(row, dict) and isinstance(row.get("candidateId"), str):
                ids.add(row["candidateId"])
    return ids


def _parse_tool_message_content(content: Any) -> list[Any]:
    try:
        parsed = json.loads(content) if isinstance(content, str) else content
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else [parsed]
