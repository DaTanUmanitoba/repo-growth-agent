"""Pydantic schemas shared across the three Diagnostician steps.

Design note (see doc/g1-diagnostician-build-log.md): every LLM-produced model
carries an `evidence` map from claim -> quote/pointer into the layer below it.
That's the mechanism that keeps step②(打分) from silently inventing facts and
step③(定位) from drifting off what step①/② actually established.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ---- Step 0 (deterministic, no LLM): raw facts pulled from the GitHub API ----


class RepoFacts(BaseModel):
    owner: str
    repo: str
    full_name: str
    description: str | None
    homepage: str | None
    topics: list[str]
    primary_language: str | None
    languages: dict[str, int]
    license_spdx: str | None
    stars: int
    forks: int
    open_issues: int
    created_at: str
    pushed_at: str
    default_branch: str
    readme_text: str | None
    readme_truncated: bool
    root_entries: list[str]
    has_license_file: bool
    has_contributing: bool
    has_changelog: bool
    has_tests_dir: bool
    has_ci_workflows: bool
    commits_last_90d: int
    commits_last_90d_is_floor: bool  # True if we hit the pagination cap (i.e. "100+")


# ---- Step ① Analyst output ----


class AnalysisResult(BaseModel):
    one_liner_position: str | None = Field(
        description="仓库自述的一句话定位，若前几行没有则为 null"
    )
    has_demo_visual: bool = Field(description="README 是否含截图/GIF/示意图")
    has_live_demo: bool = Field(description="是否有可直接访问的免安装 demo 链接")
    quickstart_command_present: bool = Field(description="README 是否有可直接复制执行的起步命令")
    quickstart_estimated_minutes: int | None = Field(
        description="估计跑通 quickstart 需要几分钟，无法判断则 null"
    )
    dependency_friction: Literal["low", "medium", "high"] = Field(
        description="依赖安装的心理门槛"
    )
    topics_quality_note: str = Field(description="对 topics 数量/关键词质量的简短判断")
    contribution_friendly_note: str = Field(
        description="CONTRIBUTING/good-first-issue/代码结构清晰度的简短判断"
    )
    evidence: dict[str, str] = Field(
        description="每条 claim 对应的证据：key 是上面某个字段名，value 是引用的原文片段或 "
        "指向的 RepoFacts 字段名。禁止编造 RepoFacts 里没有的信息；缺失信息就如实标 '未提供'。"
    )


# ---- Step ② Scorer output ----

RubricDimension = Literal["首屏说服力", "上手成本", "可发现性", "可信度", "贡献友好", "社区资产"]

RUBRIC_WEIGHTS: dict[str, int] = {
    "首屏说服力": 25,
    "上手成本": 20,
    "可发现性": 20,
    "可信度": 15,
    "贡献友好": 10,
    "社区资产": 10,
}


class ScoreDimensionResult(BaseModel):
    name: RubricDimension
    weight: int
    score: float = Field(description="0 到 weight 之间")
    rationale: str
    evidence_refs: list[str] = Field(
        description="引用的 analysis.evidence 里的 key，或 RepoFacts 字段名。不允许空列表。"
    )


class ScoreResult(BaseModel):
    dimensions: list[ScoreDimensionResult]
    total: float
    tier: Literal["0-40", "41-70", "71+"]
    summary: str


# ---- Step ③ Positioner output ----


class PositioningCandidate(BaseModel):
    one_liner: str
    target_audience: str
    keywords: list[str]
    differentiation: str
    rationale: str


class PositioningResult(BaseModel):
    candidates: list[PositioningCandidate] = Field(min_length=3, max_length=3)
    recommended_index: int = Field(ge=0, le=2)
    recommendation_rationale: str
