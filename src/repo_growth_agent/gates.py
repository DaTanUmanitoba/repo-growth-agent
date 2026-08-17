"""Render human-readable gate files.

MVP simplification (documented in doc/g1-diagnostician-build-log.md): gate_*.md
files are for human review, not round-tripped back into JSON. If a fact or score
is wrong, correct analysis.json / score.json directly and rerun step②/③ — we
deliberately did not build a markdown-diff-back-into-JSON parser for v1.
"""

from __future__ import annotations

from .schemas import AnalysisResult, PositioningResult, RepoFacts, ScoreResult


def render_gate1(facts: RepoFacts, analysis: AnalysisResult, score: ScoreResult) -> str:
    lines = [
        f"# Gate 1 — 事实核对: {facts.full_name}",
        "",
        "分析里有说错的地方吗？错了就直接改这个目录下的 `analysis.json` 或 `score.json`",
        "（下一步 `rga position` 会读取你编辑后的文件，不会重新调用 LLM 打分）。",
        "确认没问题就运行 `uv run rga position <run_dir>`。",
        "",
        "## 原始事实 (只读, 来自 GitHub API)",
        f"- stars: {facts.stars}  forks: {facts.forks}  license: {facts.license_spdx or '无'}",
        f"- topics: {', '.join(facts.topics) or '(无)'}",
        f"- 最近 90 天 commits: {facts.commits_last_90d}"
        + ("+ (触顶，实际可能更多)" if facts.commits_last_90d_is_floor else ""),
        f"- README: {'有' if facts.readme_text else '无'}"
        + (" (已截断)" if facts.readme_truncated else ""),
        "",
        "## 分析结果 (step①，LLM 生成，每条附证据)",
        f"- 一句话定位: {analysis.one_liner_position or '(未提供)'}",
        f"- 首屏是否有 demo 图/GIF: {analysis.has_demo_visual}",
        f"- 是否有免安装 live demo: {analysis.has_live_demo}",
        f"- quickstart 是否可复制执行: {analysis.quickstart_command_present}"
        f"（预计 {analysis.quickstart_estimated_minutes} 分钟）",
        f"- 依赖安装门槛: {analysis.dependency_friction}",
        f"- topics 质量: {analysis.topics_quality_note}",
        f"- 贡献友好度: {analysis.contribution_friendly_note}",
        "",
        "<details><summary>evidence（每条判断的依据）</summary>",
        "",
        *(f"- **{k}**: {v}" for k, v in analysis.evidence.items()),
        "",
        "</details>",
        "",
        "## 打分 (step②，只吃上面的分析结果，不重新看仓库)",
        f"**总分: {score.total} / 100  (tier: {score.tier})**",
        "",
        score.summary,
        "",
    ]
    for d in score.dimensions:
        lines.append(f"### {d.name} — {d.score}/{d.weight}")
        lines.append(d.rationale)
        lines.append(f"证据: {', '.join(d.evidence_refs)}")
        lines.append("")
    return "\n".join(lines)


def render_gate2(positioning: PositioningResult) -> str:
    lines = [
        "# Gate 2 — 定位确认（最关键的一道）",
        "",
        "选一个候选，或者自己写一个。定位错了，后面所有渠道/文案都是废的。",
        "把你的选择写在这个文件顶部，比如：`选定: 候选 2`，或 `选定: 自定义 —— <你的版本>`。",
        "",
        f"**Agent 推荐: 候选 {positioning.recommended_index + 1}**",
        f"理由: {positioning.recommendation_rationale}",
        "",
    ]
    for i, c in enumerate(positioning.candidates, start=1):
        lines += [
            f"## 候选 {i}",
            f"- 一句话: {c.one_liner}",
            f"- 目标受众: {c.target_audience}",
            f"- 关键词: {', '.join(c.keywords)}",
            f"- 差异化: {c.differentiation}",
            f"- 理由: {c.rationale}",
            "",
        ]
    return "\n".join(lines)
