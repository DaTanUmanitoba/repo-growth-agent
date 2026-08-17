"""Deterministic GitHub fact-gathering. No LLM calls in this module on purpose:
step①'s prompt should only ever see facts that came from here, never from the
model re-imagining what a repo "probably" contains.
"""

from __future__ import annotations

import base64
import re
from datetime import datetime, timedelta, timezone

import httpx

from .schemas import RepoFacts

API_ROOT = "https://api.github.com"
README_MAX_CHARS = 6000
COMMITS_PAGE_CAP = 100

_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<repo>[^/#?]+?)(?:\.git)?/?$"
)
_SHORT_RE = re.compile(r"^(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+)$")


class GitHubClientError(RuntimeError):
    pass


def parse_repo_ref(ref: str) -> tuple[str, str]:
    ref = ref.strip()
    m = _URL_RE.match(ref) or _SHORT_RE.match(ref)
    if not m:
        raise GitHubClientError(
            f"无法解析仓库地址: {ref!r}，期望 https://github.com/owner/repo 或 owner/repo"
        )
    return m.group("owner"), m.group("repo")


class GitHubClient:
    def __init__(self, token: str | None = None):
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(base_url=API_ROOT, headers=headers, timeout=20.0)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _get(self, path: str, **kwargs) -> httpx.Response:
        resp = self._client.get(path, **kwargs)
        if resp.status_code == 403 and "rate limit" in resp.text.lower():
            raise GitHubClientError(
                "GitHub API 限流了。设置 GITHUB_TOKEN 环境变量可以把额度从 60/小时 提到 5000/小时。"
            )
        return resp

    def fetch_facts(self, owner: str, repo: str) -> RepoFacts:
        repo_resp = self._get(f"/repos/{owner}/{repo}")
        if repo_resp.status_code == 404:
            raise GitHubClientError(f"仓库不存在或不可见: {owner}/{repo}")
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
            has_license_file=any(e.startswith("license") for e in root_lower)
            or r.get("license") is not None,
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
