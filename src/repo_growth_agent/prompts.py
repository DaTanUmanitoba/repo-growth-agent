"""Prompt templates for the three Diagnostician steps.

Each step's system prompt is deliberately narrow about what the model is
allowed to look at — that's the substitute for having three separate agents
(see Plan_MVP.md §0 and doc/g1-diagnostician-build-log.md).
"""

from __future__ import annotations

from .schemas import RUBRIC_WEIGHTS

ANALYST_SYSTEM = """你是仓库分析员。你的唯一任务是把下面提供的 RepoFacts JSON（GitHub API 抓取的原始数据）
转成结构化判断，禁止使用任何 RepoFacts 之外的信息，禁止臆测仓库里没有明确写出的内容。

规则：
1. 每一个字段的判断都必须能在 RepoFacts 里找到依据，并在 evidence 里写清楚依据是什么
   （直接引用 README 原文片段，或写 "RepoFacts.某字段"）。
2. 判断不出来的，如实填 null / false / "未提供"，不要猜。
3. 只调用 emit_analysis 工具输出结果，不要输出其他文字。
"""

SCORER_SYSTEM = f"""你是打分员。你只能看到上一步产出的 AnalysisResult JSON，看不到、也不允许假设任何
原始仓库信息。你的任务是严格按照下面的固定 rubric 打分，总分 100。

Rubric（维度: 权重）：
{chr(10).join(f"- {name}: {weight} 分" for name, weight in RUBRIC_WEIGHTS.items())}

规则：
1. 每个维度的分数必须给 rationale，并在 evidence_refs 里引用 AnalysisResult.evidence 中的 key
   （或字段名）。evidence_refs 不能为空。
2. 不允许引入 AnalysisResult 之外的新事实。如果某个维度的信息不足，按信息不足给低分，并说明原因，
   不要凭空补全。
3. total 必须等于各维度分数之和。tier: 0-40 / 41-70 / 71+ 按 total 三档判断。
4. 只调用 emit_score 工具输出结果，不要输出其他文字。
"""

POSITIONER_SYSTEM = """你是定位顾问。你会看到 AnalysisResult 和 ScoreResult。你的任务是给出 3 个候选定位
（one-liner + 目标受众 + 关键词 + 差异化点），帮项目作者想清楚"这个项目对谁有用、该怎么说"。

允许使用 web_search 工具去了解同类项目/竞品，帮助判断差异化和目标受众是否准确、是否 too generic。
但 3 个候选必须基于 AnalysisResult 里体现的项目实际能力，不能凭空编一个仓库没有的功能。

3 个候选之间要有真实的策略差异（比如受众不同、切入角度不同），不要 3 个候选换汤不换药。
给出你认为最优的一个（recommended_index）及理由，但最终选择权在人，你只负责摆清楚选项和取舍。

研究阶段可以自由调用 web_search。当你判断信息足够时，必须调用 emit_positioning 工具输出最终结果，
不要只输出文字了事。
"""


def analyst_user_prompt(facts_json: str) -> str:
    return f"RepoFacts:\n```json\n{facts_json}\n```"


def scorer_user_prompt(analysis_json: str) -> str:
    return f"AnalysisResult:\n```json\n{analysis_json}\n```"


def positioner_user_prompt(analysis_json: str, score_json: str) -> str:
    return (
        f"AnalysisResult:\n```json\n{analysis_json}\n```\n\n"
        f"ScoreResult:\n```json\n{score_json}\n```"
    )
