#!/usr/bin/env python3
"""Deterministic GitHub fact-gathering — no LLM involved.

This is the "CLI tool" half of the repo-diagnostician skill (see
.claude/skills/repo-diagnostician/SKILL.md), the same role the bun CLIs play
for ai-job-search's /scrape: a plain script that fetches raw data, so the
model reasoning steps only ever see facts that actually came from the API.

Usage:
    python tools/fetch_repo_facts.py owner/repo
    python tools/fetch_repo_facts.py https://github.com/owner/repo
    python tools/fetch_repo_facts.py owner/repo --out facts.json

GITHUB_TOKEN env var is optional but raises the rate limit from 60/hr to
5000/hr.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

API_ROOT = "https://api.github.com"
README_MAX_CHARS = 6000
COMMITS_PAGE_CAP = 100

_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<repo>[^/#?]+?)(?:\.git)?/?$"
)
_SHORT_RE = re.compile(r"^(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+?)/?$")


class FetchError(RuntimeError):
    pass


def parse_repo_ref(ref: str) -> tuple[str, str]:
    ref = ref.strip()
    m = _URL_RE.match(ref) or _SHORT_RE.match(ref)
    if not m:
        raise FetchError(f"Could not parse repo reference: {ref!r}, expected https://github.com/owner/repo or owner/repo")
    return m.group("owner"), m.group("repo")


@dataclass
class RepoFacts:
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
    root_entries: list[str] = field(default_factory=list)
    has_license_file: bool = False
    has_contributing: bool = False
    has_changelog: bool = False
    has_tests_dir: bool = False
    has_ci_workflows: bool = False
    commits_last_90d: int = 0
    commits_last_90d_is_floor: bool = False


class GitHubClient:
    def __init__(self, token: str | None = None):
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(base_url=API_ROOT, headers=headers, timeout=20.0)

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *exc) -> None:
        self._client.close()

    def _get(self, path: str, **kwargs) -> httpx.Response:
        resp = self._client.get(path, **kwargs)
        if resp.status_code == 403 and "rate limit" in resp.text.lower():
            raise FetchError(
                "GitHub API rate-limited. Set the GITHUB_TOKEN env var to raise the limit from 60/hr to 5000/hr."
            )
        return resp

    def fetch_facts(self, owner: str, repo: str) -> RepoFacts:
        repo_resp = self._get(f"/repos/{owner}/{repo}")
        if repo_resp.status_code == 404:
            raise FetchError(f"Repo does not exist or is not visible: {owner}/{repo}")
        repo_resp.raise_for_status()
        r = repo_resp.json()

        readme_text, truncated = self._fetch_readme(owner, repo)
        root_entries = self._fetch_root_entries(owner, repo)
        languages = self._fetch_languages(owner, repo)
        commits_90d, is_floor = self._fetch_recent_commit_count(owner, repo)

        root_lower = {e.lower() for e in root_entries}
        has_ci = self._has_ci_workflows(owner, repo, root_entries)

        return RepoFacts(
            owner=owner,
            repo=repo,
            full_name=r["full_name"],
            description=r.get("description"),
            homepage=r.get("homepage") or None,
            topics=r.get("topics", []) or [],
            primary_language=r.get("language"),
            languages=languages,
            license_spdx=(r.get("license") or {}).get("spdx_id") if r.get("license") else None,
            stars=r.get("stargazers_count", 0),
            forks=r.get("forks_count", 0),
            open_issues=r.get("open_issues_count", 0),
            created_at=r.get("created_at", ""),
            pushed_at=r.get("pushed_at", ""),
            default_branch=r.get("default_branch", "main"),
            readme_text=readme_text,
            readme_truncated=truncated,
            root_entries=root_entries,
            has_license_file=any(e.startswith("license") for e in root_lower) or r.get("license") is not None,
            has_contributing=any(e.startswith("contributing") for e in root_lower),
            has_changelog=any(e.startswith("changelog") for e in root_lower),
            has_tests_dir=any(e in ("tests", "test", "spec", "__tests__") for e in root_lower),
            has_ci_workflows=has_ci,
            commits_last_90d=commits_90d,
            commits_last_90d_is_floor=is_floor,
        )

    def _fetch_readme(self, owner: str, repo: str) -> tuple[str | None, bool]:
        resp = self._get(f"/repos/{owner}/{repo}/readme")
        if resp.status_code != 200:
            return None, False
        data = resp.json()
        try:
            text = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        except Exception:
            return None, False
        if len(text) > README_MAX_CHARS:
            return text[:README_MAX_CHARS], True
        return text, False

    def _fetch_root_entries(self, owner: str, repo: str) -> list[str]:
        resp = self._get(f"/repos/{owner}/{repo}/contents/")
        if resp.status_code != 200:
            return []
        data = resp.json()
        if not isinstance(data, list):
            return []
        return [entry["name"] for entry in data]

    def _fetch_languages(self, owner: str, repo: str) -> dict[str, int]:
        resp = self._get(f"/repos/{owner}/{repo}/languages")
        if resp.status_code != 200:
            return {}
        return resp.json()

    def _fetch_recent_commit_count(self, owner: str, repo: str) -> tuple[int, bool]:
        since = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
        resp = self._get(
            f"/repos/{owner}/{repo}/commits",
            params={"since": since, "per_page": COMMITS_PAGE_CAP},
        )
        if resp.status_code != 200:
            return 0, False
        data = resp.json()
        if not isinstance(data, list):
            return 0, False
        count = len(data)
        return count, count >= COMMITS_PAGE_CAP

    def _has_ci_workflows(self, owner: str, repo: str, root_entries: list[str]) -> bool:
        if ".github" not in root_entries:
            return False
        resp = self._get(f"/repos/{owner}/{repo}/contents/.github/workflows")
        if resp.status_code != 200:
            return False
        data = resp.json()
        return isinstance(data, list) and len(data) > 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch deterministic facts about a GitHub repo, output JSON")
    parser.add_argument("repo", help="github.com/owner/repo or owner/repo")
    parser.add_argument("--out", help="Write to this file instead of stdout")
    args = parser.parse_args()

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    try:
        owner, repo = parse_repo_ref(args.repo)
        with GitHubClient(token=os.environ.get("GITHUB_TOKEN")) as gh:
            facts = gh.fetch_facts(owner, repo)
    except FetchError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    output = json.dumps(asdict(facts), indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
