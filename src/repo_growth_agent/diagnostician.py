"""G1 诊断官: three LLM steps, each with a deliberately narrowed view of the world.

step①(analyze) sees only RepoFacts.
step②(score)   sees only AnalysisResult (not RepoFacts, not the repo).
step③(position) sees AnalysisResult + ScoreResult, plus a live web_search tool.

This is the "discipline via prompt/workflow, not via separate agents" design
from Plan_MVP.md §0 — see doc/g1-diagnostician-build-log.md for why.
"""

from __future__ import annotations

import json
from typing import Any

import anthropic

from .schemas import AnalysisResult, PositioningResult, RepoFacts, ScoreResult
from .prompts import (
    ANALYST_SYSTEM,
    POSITIONER_SYSTEM,
    SCORER_SYSTEM,
    analyst_user_prompt,
    positioner_user_prompt,
    scorer_user_prompt,
)

MAX_TOKENS = 4096
WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": 5,
}


def _tool_def(name: str, description: str, model_cls: type) -> dict[str, Any]:
    schema = model_cls.model_json_schema()
    return {"name": name, "description": description, "input_schema": schema}


def _find_tool_use(content_blocks: list[Any], name: str) -> Any | None:
    for block in content_blocks:
        if getattr(block, "type", None) == "tool_use" and block.name == name:
            return block
    return None


def step1_analyze(client: anthropic.Anthropic, model: str, facts: RepoFacts) -> AnalysisResult:
    tool = _tool_def("emit_analysis", "输出结构化的仓库分析结果", AnalysisResult)
    resp = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=ANALYST_SYSTEM,
        tools=[tool],
        tool_choice={"type": "tool", "name": "emit_analysis"},
        messages=[{"role": "user", "content": analyst_user_prompt(facts.model_dump_json())}],
    )
    block = _find_tool_use(resp.content, "emit_analysis")
    if block is None:
        raise RuntimeError(f"step① 没有返回 emit_analysis 工具调用，stop_reason={resp.stop_reason}")
    return AnalysisResult.model_validate(block.input)


def step2_score(client: anthropic.Anthropic, model: str, analysis: AnalysisResult) -> ScoreResult:
    tool = _tool_def("emit_score", "输出结构化的打分结果", ScoreResult)
    resp = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=SCORER_SYSTEM,
        tools=[tool],
        tool_choice={"type": "tool", "name": "emit_score"},
        messages=[{"role": "user", "content": scorer_user_prompt(analysis.model_dump_json())}],
    )
    block = _find_tool_use(resp.content, "emit_score")
    if block is None:
        raise RuntimeError(f"step② 没有返回 emit_score 工具调用，stop_reason={resp.stop_reason}")
    return ScoreResult.model_validate(block.input)


def step3_position(
    client: anthropic.Anthropic,
    model: str,
    analysis: AnalysisResult,
    score: ScoreResult,
) -> PositioningResult:
    emit_tool = _tool_def("emit_positioning", "输出 3 个定位候选", PositioningResult)
    tools = [WEB_SEARCH_TOOL, emit_tool]

    messages: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": positioner_user_prompt(
                analysis.model_dump_json(), score.model_dump_json()
            ),
        }
    ]

    # Phase 1: let the model research freely (web_search is a server tool that
    # resolves within the same response) and try to land on emit_positioning.
    resp = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=POSITIONER_SYSTEM,
        tools=tools,
        tool_choice={"type": "auto"},
        messages=messages,
    )
    block = _find_tool_use(resp.content, "emit_positioning")
    if block is not None:
        return PositioningResult.model_validate(block.input)

    # Phase 2: model stopped without emitting the final schema (e.g. it just
    # summarized in text). Nudge once, this time forcing the tool.
    messages.append({"role": "assistant", "content": resp.content})
    messages.append(
        {"role": "user", "content": "研究阶段结束。现在调用 emit_positioning 输出最终结果。"}
    )
    resp2 = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=POSITIONER_SYSTEM,
        tools=tools,
        tool_choice={"type": "tool", "name": "emit_positioning"},
        messages=messages,
    )
    block2 = _find_tool_use(resp2.content, "emit_positioning")
    if block2 is None:
        raise RuntimeError(
            f"step③ 两轮都没有拿到 emit_positioning，stop_reason={resp2.stop_reason}"
        )
    return PositioningResult.model_validate(block2.input)
