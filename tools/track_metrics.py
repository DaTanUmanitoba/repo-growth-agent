#!/usr/bin/env python3
"""P2 Tracker — plain script, no LLM involved.

Pulls GitHub traffic stats (views, clones, referrers) and persists them locally, because
GitHub only retains 14 days of traffic history — this script IS the long-term memory, not
GitHub. Also reads posted.json files (written by the G3 growth-copywriter skill's Gate 4, once
a human confirms they actually posted something) to correlate post dates against traffic
movement.

Requires a GITHUB_TOKEN with PUSH access to the target repo — this is a different requirement
than fetch_repo_facts.py's optional token, which only needs public read access. Traffic stats
are only visible to repo collaborators, not the public.

Usage:
    python tools/track_metrics.py fetch owner/repo
    python tools/track_metrics.py report owner/repo
    python tools/track_metrics.py report owner/repo --days 30 --out report.md

Data lives in metrics.db (SQLite, gitignored, lives at the repo root) — run `fetch`
periodically (daily is enough; GitHub's window is 14 days, so don't let more than ~10 days
pass between fetches or you'll lose history) to keep it current. This script does not
schedule itself; wiring up cron / Task Scheduler / GitHub Actions to call it periodically is a
separate decision.

`report` always saves a copy to `reports/<owner>-<repo>/<timestamp>.md` (gitignored, same
per-run-directory naming convention as `runs/`) in addition to printing to stdout, unless
`--out <path>` is given, in which case it writes there instead and skips the stdout dump.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

API_ROOT = "https://api.github.com"
DB_PATH = Path("metrics.db")
RUNS_ROOT = Path("runs")
REPORTS_ROOT = Path("reports")

_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<repo>[^/#?]+?)(?:\.git)?/?$"
)
_SHORT_RE = re.compile(r"^(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+?)/?$")


class TrackerError(RuntimeError):
    pass


def parse_repo_ref(ref: str) -> tuple[str, str]:
    ref = ref.strip()
    m = _URL_RE.match(ref) or _SHORT_RE.match(ref)
    if not m:
        raise TrackerError(f"Could not parse repo reference: {ref!r}, expected https://github.com/owner/repo or owner/repo")
    return m.group("owner"), m.group("repo")


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise TrackerError(
            "GITHUB_TOKEN is not set. Traffic stats require a token with PUSH access to this "
            "specific repo -- a plain public-read token (like the optional one "
            "fetch_repo_facts.py uses) is not enough. Generate one at "
            "https://github.com/settings/tokens with the 'repo' scope (classic), or "
            "'Administration: Read-only' scoped to this repo (fine-grained -- confirmed "
            "against GitHub's own permissions reference, 'Contents' is not required for "
            "these endpoints), then export GITHUB_TOKEN=..."
        )
    return token


class TrafficClient:
    def __init__(self, token: str):
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Authorization": f"Bearer {token}",
        }
        self._client = httpx.Client(base_url=API_ROOT, headers=headers, timeout=20.0)

    def __enter__(self) -> "TrafficClient":
        return self

    def __exit__(self, *exc) -> None:
        self._client.close()

    def _get(self, path: str) -> dict | list:
        resp = self._client.get(path)
        if resp.status_code == 404:
            raise TrackerError(f"Repo or endpoint not found: {path}")
        if resp.status_code == 403:
            if "rate limit" in resp.text.lower():
                raise TrackerError("GitHub API rate-limited. Wait and retry.")
            raise TrackerError(
                f"403 Forbidden on {path}. Traffic endpoints need PUSH access to this repo -- "
                "check that GITHUB_TOKEN belongs to an account with write/admin access here, "
                "not just a generic read token."
            )
        resp.raise_for_status()
        return resp.json()

    def fetch_views(self, owner: str, repo: str) -> dict:
        return self._get(f"/repos/{owner}/{repo}/traffic/views")

    def fetch_clones(self, owner: str, repo: str) -> dict:
        return self._get(f"/repos/{owner}/{repo}/traffic/clones")

    def fetch_referrers(self, owner: str, repo: str) -> list:
        return self._get(f"/repos/{owner}/{repo}/traffic/popular/referrers")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS daily_views (
            repo TEXT NOT NULL,
            date TEXT NOT NULL,
            count INTEGER NOT NULL,
            uniques INTEGER NOT NULL,
            PRIMARY KEY (repo, date)
        );
        CREATE TABLE IF NOT EXISTS daily_clones (
            repo TEXT NOT NULL,
            date TEXT NOT NULL,
            count INTEGER NOT NULL,
            uniques INTEGER NOT NULL,
            PRIMARY KEY (repo, date)
        );
        CREATE TABLE IF NOT EXISTS referrer_snapshots (
            repo TEXT NOT NULL,
            snapshot_at TEXT NOT NULL,
            referrer TEXT NOT NULL,
            count INTEGER NOT NULL,
            uniques INTEGER NOT NULL,
            PRIMARY KEY (repo, snapshot_at, referrer)
        );
        """
    )


def _day(timestamp: str) -> str:
    return timestamp[:10]


def fetch_and_store(owner: str, repo: str, token: str) -> dict:
    repo_key = f"{owner}/{repo}"
    with TrafficClient(token) as client:
        views = client.fetch_views(owner, repo)
        clones = client.fetch_clones(owner, repo)
        referrers = client.fetch_referrers(owner, repo)

    conn = sqlite3.connect(DB_PATH)
    try:
        init_db(conn)
        for v in views.get("views", []):
            conn.execute(
                "INSERT OR REPLACE INTO daily_views (repo, date, count, uniques) VALUES (?, ?, ?, ?)",
                (repo_key, _day(v["timestamp"]), v["count"], v["uniques"]),
            )
        for c in clones.get("clones", []):
            conn.execute(
                "INSERT OR REPLACE INTO daily_clones (repo, date, count, uniques) VALUES (?, ?, ?, ?)",
                (repo_key, _day(c["timestamp"]), c["count"], c["uniques"]),
            )
        snapshot_at = datetime.now(timezone.utc).isoformat()
        for r in referrers:
            conn.execute(
                "INSERT OR REPLACE INTO referrer_snapshots (repo, snapshot_at, referrer, count, uniques) VALUES (?, ?, ?, ?, ?)",
                (repo_key, snapshot_at, r["referrer"], r["count"], r["uniques"]),
            )
        conn.commit()
    finally:
        conn.close()

    return {
        "views_days_stored": len(views.get("views", [])),
        "clones_days_stored": len(clones.get("clones", [])),
        "referrers_stored": len(referrers),
        "snapshot_at": snapshot_at,
    }


def load_posted_events(owner: str, repo: str) -> list[dict]:
    events: list[dict] = []
    for posted_file in RUNS_ROOT.glob(f"{owner}-{repo}/*/posted.json"):
        try:
            entries = json.loads(posted_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        for entry in entries:
            entry = dict(entry)
            entry["source_file"] = str(posted_file)
            events.append(entry)
    events.sort(key=lambda e: e.get("posted_at", ""))
    return events


def _avg(rows: list[tuple[str, int, int]]) -> float:
    if not rows:
        return 0.0
    return sum(r[1] for r in rows) / len(rows)


def generate_report(owner: str, repo: str, days: int) -> str:
    repo_key = f"{owner}/{repo}"
    conn = sqlite3.connect(DB_PATH)
    try:
        init_db(conn)
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
        views_rows = conn.execute(
            "SELECT date, count, uniques FROM daily_views WHERE repo = ? AND date >= ? ORDER BY date",
            (repo_key, since),
        ).fetchall()
        clones_rows = conn.execute(
            "SELECT date, count, uniques FROM daily_clones WHERE repo = ? AND date >= ? ORDER BY date",
            (repo_key, since),
        ).fetchall()
        latest_snapshot = conn.execute(
            "SELECT MAX(snapshot_at) FROM referrer_snapshots WHERE repo = ?", (repo_key,)
        ).fetchone()[0]
        referrer_rows = []
        if latest_snapshot:
            referrer_rows = conn.execute(
                "SELECT referrer, count, uniques FROM referrer_snapshots WHERE repo = ? AND snapshot_at = ? ORDER BY count DESC",
                (repo_key, latest_snapshot),
            ).fetchall()
        all_views = conn.execute(
            "SELECT date, count, uniques FROM daily_views WHERE repo = ? ORDER BY date", (repo_key,)
        ).fetchall()
    finally:
        conn.close()

    posted_events = load_posted_events(owner, repo)

    lines = [f"# Traffic Report — {repo_key}", "", f"Window: last {days} days. Generated {datetime.now(timezone.utc).isoformat()}Z.", ""]

    if not views_rows and not clones_rows:
        lines.append(
            "No traffic data stored yet for this window. Run `track_metrics.py fetch "
            f"{repo_key}` first -- and keep running it at least every ~10 days, since GitHub "
            "only keeps a 14-day rolling window and this script is the only thing giving you "
            "history past that."
        )
        return "\n".join(lines)

    lines += ["## Daily views / clones", "", "| Date | Views | Unique visitors | Clones | Unique cloners |", "|---|---:|---:|---:|---:|"]
    clones_by_date = {d: (c, u) for d, c, u in clones_rows}
    for d, v_count, v_uniq in views_rows:
        c_count, c_uniq = clones_by_date.get(d, (0, 0))
        lines.append(f"| {d} | {v_count} | {v_uniq} | {c_count} | {c_uniq} |")
    lines.append("")

    lines += ["## Top referrers (most recent snapshot)", ""]
    if referrer_rows:
        lines.append(f"_Snapshot taken {latest_snapshot}_ — GitHub only gives a rolling top-10 total, not a per-day breakdown, so this is a point-in-time list, not a trend.")
        lines += ["", "| Referrer | Views | Unique visitors |", "|---|---:|---:|"]
        for ref, count, uniq in referrer_rows:
            lines.append(f"| {ref} | {count} | {uniq} |")
    else:
        lines.append("No referrer snapshot stored yet.")
    lines.append("")

    lines += ["## Channel correlation (approximate — not proof)", ""]
    if not posted_events:
        lines.append(
            "No posted-channel events found under `runs/<owner>-<repo>/*/posted.json`. This "
            "section stays empty until G3's Gate 4 records at least one real post."
        )
    else:
        lines.append(
            "GitHub's referrer data has no per-day breakdown, so none of this is causal "
            "proof -- it's \"views moved around when this was posted, and the referrer showed "
            "up in a later snapshot,\" nothing stronger. Treat it as a lead to sanity-check "
            "yourself, same spirit as CiteScan's own citation-analysis disclaimer."
        )
        lines.append("")
        for event in posted_events:
            posted_at = event.get("posted_at", "unknown")
            channel = event.get("channel", "unknown channel")
            url = event.get("url", "")
            try:
                posted_date = datetime.fromisoformat(posted_at.replace("Z", "+00:00")).date()
            except ValueError:
                lines.append(f"- **{channel}** ({url}) — posted_at `{posted_at}` isn't a parseable timestamp, skipping correlation")
                continue
            posted_date_str = posted_date.isoformat()
            baseline_rows = [r for r in all_views if r[0] < posted_date_str and r[0] >= (posted_date - timedelta(days=7)).isoformat()]
            after_rows = [r for r in all_views if posted_date_str <= r[0] <= (posted_date + timedelta(days=2)).isoformat()]
            baseline_avg = _avg(baseline_rows)
            after_avg = _avg(after_rows)
            if baseline_rows and after_rows:
                if baseline_avg > 0:
                    delta_pct = (after_avg - baseline_avg) / baseline_avg * 100
                    delta_str = f"{delta_avg_sign(delta_pct)}{abs(delta_pct):.0f}% vs the 7-day baseline before posting"
                else:
                    delta_str = f"baseline was 0 views/day, went to {after_avg:.1f}/day after"
            else:
                delta_str = "not enough stored history around this date to compare"
            referrer_seen = any(
                event.get("url", "") and ref.lower() in event.get("url", "").lower()
                for ref, _, _ in referrer_rows
            ) if referrer_rows else False
            lines.append(
                f"- **{channel}** — posted {posted_date_str}: views {delta_str}"
                + (f"; referrer domain appears in the latest snapshot" if referrer_seen else "; referrer domain not seen in the latest snapshot (snapshot may just be too old/new relative to this post)")
            )

    return "\n".join(lines)


def delta_avg_sign(pct: float) -> str:
    return "+" if pct >= 0 else ""


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="P2 Tracker: pull and report GitHub traffic stats")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="Pull today's traffic snapshot and store it in metrics.db")
    p_fetch.add_argument("repo", help="github.com/owner/repo or owner/repo")

    p_report = sub.add_parser("report", help="Generate a markdown traffic report from stored data")
    p_report.add_argument("repo", help="github.com/owner/repo or owner/repo")
    p_report.add_argument("--days", type=int, default=14, help="How many days back to report (default 14)")
    p_report.add_argument("--out", help="Write to this file instead of stdout")

    args = parser.parse_args()

    try:
        owner, repo = parse_repo_ref(args.repo)
        if args.command == "fetch":
            token = get_token()
            result = fetch_and_store(owner, repo, token)
            print(
                f"Stored {result['views_days_stored']} day(s) of views, "
                f"{result['clones_days_stored']} day(s) of clones, "
                f"{result['referrers_stored']} referrer(s) as of {result['snapshot_at']}.",
                file=sys.stderr,
            )
        elif args.command == "report":
            report = generate_report(owner, repo, args.days)
            if args.out:
                out_path = Path(args.out)
                out_path.write_text(report, encoding="utf-8")
                print(f"Wrote {out_path}", file=sys.stderr)
            else:
                # No --out given: still persist a copy, same "everything lands in a file"
                # convention G1/G2/G3 use for runs/ -- printing to stdout only and never
                # saving anything was a real gap, found by a user who went looking for the
                # file afterward and it didn't exist anywhere.
                auto_dir = REPORTS_ROOT / f"{owner}-{repo}"
                auto_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                out_path = auto_dir / f"{stamp}.md"
                out_path.write_text(report, encoding="utf-8")
                print(report)
                print(f"\nSaved to {out_path}", file=sys.stderr)
    except TrackerError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
