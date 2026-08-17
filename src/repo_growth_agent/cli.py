from __future__ import annotations

import argparse
import sys
from pathlib import Path

import anthropic

from . import diagnostician, gates, runstore
from .config import load_settings
from .github_client import GitHubClient, GitHubClientError, parse_repo_ref
from .schemas import AnalysisResult, RepoFacts, ScoreResult


def cmd_analyze(args: argparse.Namespace) -> int:
    settings = load_settings()
    owner, repo = parse_repo_ref(args.repo)

    print(f"[1/3] 拉取 {owner}/{repo} 的 GitHub 事实...")
    with GitHubClient(token=settings.github_token) as gh:
        try:
            facts = gh.fetch_facts(owner, repo)
        except GitHubClientError as e:
            print(f"错误: {e}", file=sys.stderr)
            return 1

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    print("[2/3] step① 分析仓库（只看上面抓到的事实）...")
    analysis = diagnostician.step1_analyze(client, settings.model, facts)

    print("[3/3] step② 打分（只看 step① 的分析结果，不重新看仓库）...")
    score = diagnostician.step2_score(client, settings.model, analysis)

    run_dir = runstore.new_run_dir(owner, repo)
    runstore.write_model(run_dir, "facts.json", facts)
    runstore.write_model(run_dir, "analysis.json", analysis)
    runstore.write_model(run_dir, "score.json", score)
    gate1_path = runstore.write_text(run_dir, "gate_1.md", gates.render_gate1(facts, analysis, score))

    print(f"\n总分: {score.total}/100 (tier: {score.tier})")
    print(f"\n🚦 Gate 1: 打开 {gate1_path} 核对事实。")
    print(f"确认没问题后运行:\n  uv run rga position \"{run_dir}\"")
    return 0


def cmd_position(args: argparse.Namespace) -> int:
    settings = load_settings()
    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        print(f"错误: 找不到目录 {run_dir}", file=sys.stderr)
        return 1

    analysis = AnalysisResult.model_validate(runstore.read_json(run_dir, "analysis.json"))
    score = ScoreResult.model_validate(runstore.read_json(run_dir, "score.json"))

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    print("step③ 定位（可联网搜索同类项目）...")
    positioning = diagnostician.step3_position(client, settings.model, analysis, score)

    runstore.write_model(run_dir, "positioning.json", positioning)
    gate2_path = runstore.write_text(run_dir, "gate_2.md", gates.render_gate2(positioning))

    print(f"\n🚦 Gate 2: 打开 {gate2_path}，从 3 个候选里选一个（或自己写）。")
    print("这一步之后是 G2 策略官（提升计划 + 渠道搜寻）——还没搭。")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rga", description="Repo Growth Agent — G1 诊断官")
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze", help="跑 step①分析 + step②打分，产出 Gate 1")
    p_analyze.add_argument("repo", help="github.com/owner/repo 或 owner/repo")
    p_analyze.set_defaults(func=cmd_analyze)

    p_position = sub.add_parser("position", help="跑 step③定位，产出 Gate 2")
    p_position.add_argument("run_dir", help="analyze 命令打印出的 run 目录")
    p_position.set_defaults(func=cmd_position)

    return parser


def main() -> None:
    # Windows terminals often default to a non-UTF-8 codepage (cp1252), which
    # crashes the moment we print Chinese text. Force UTF-8 stdout/stderr.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
