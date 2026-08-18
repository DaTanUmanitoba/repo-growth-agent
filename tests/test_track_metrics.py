import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

import track_metrics as tm


@pytest.fixture
def isolated_paths(tmp_path, monkeypatch):
    """Point the module's file-based state at a temp dir so tests never touch the real
    metrics.db / runs/ / reports/ in the project root."""
    db_path = tmp_path / "metrics.db"
    runs_root = tmp_path / "runs"
    reports_root = tmp_path / "reports"
    monkeypatch.setattr(tm, "DB_PATH", db_path)
    monkeypatch.setattr(tm, "RUNS_ROOT", runs_root)
    monkeypatch.setattr(tm, "REPORTS_ROOT", reports_root)
    return {"db": db_path, "runs": runs_root, "reports": reports_root}


# --- parse_repo_ref: a separate copy of fetch_repo_facts.parse_repo_ref (see the build log
# for why it's duplicated rather than shared), tested independently since nothing guarantees
# the two stay in sync automatically. ---


@pytest.mark.parametrize(
    "ref,expected",
    [
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("owner/repo", ("owner", "repo")),
        ("owner/repo/", ("owner", "repo")),
    ],
)
def test_parse_repo_ref(ref, expected):
    assert tm.parse_repo_ref(ref) == expected


def test_parse_repo_ref_invalid_raises():
    with pytest.raises(tm.TrackerError):
        tm.parse_repo_ref("not a valid ref")


def test_day_extracts_date_from_iso_timestamp():
    assert tm._day("2026-08-16T00:00:00Z") == "2026-08-16"


def test_avg_of_empty_list_is_zero():
    assert tm._avg([]) == 0.0


def test_avg_computes_mean_of_count_field():
    rows = [("2026-08-01", 10, 5), ("2026-08-02", 20, 5)]
    assert tm._avg(rows) == 15.0


@pytest.mark.parametrize("pct,expected_prefix", [(50.0, "+"), (0.0, "+"), (-25.0, "")])
def test_delta_avg_sign(pct, expected_prefix):
    assert tm.delta_avg_sign(pct) == expected_prefix


def test_init_db_creates_all_three_tables(isolated_paths):
    conn = sqlite3.connect(isolated_paths["db"])
    tm.init_db(conn)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert {"daily_views", "daily_clones", "referrer_snapshots"} <= tables


def test_generate_report_on_empty_db_says_no_data(isolated_paths):
    report = tm.generate_report("owner", "repo", days=14)
    assert "No traffic data stored yet" in report


def _seed_views(db_path, repo_key, rows):
    conn = sqlite3.connect(db_path)
    tm.init_db(conn)
    for date, count, uniques in rows:
        conn.execute(
            "INSERT OR REPLACE INTO daily_views (repo, date, count, uniques) VALUES (?, ?, ?, ?)",
            (repo_key, date, count, uniques),
        )
    conn.commit()
    conn.close()


def test_daily_views_upsert_overwrites_same_date_not_duplicates(isolated_paths):
    repo_key = "owner/repo"
    _seed_views(isolated_paths["db"], repo_key, [("2026-08-16", 5, 3)])
    _seed_views(isolated_paths["db"], repo_key, [("2026-08-16", 9, 7)])  # same date, refetched

    conn = sqlite3.connect(isolated_paths["db"])
    rows = conn.execute("SELECT date, count, uniques FROM daily_views WHERE repo = ?", (repo_key,)).fetchall()
    conn.close()

    assert rows == [("2026-08-16", 9, 7)]  # latest fetch wins, exactly one row


def test_generate_report_correlates_spike_with_posted_channel(isolated_paths):
    repo_key = "owner/repo"
    today = datetime.now(timezone.utc).date()
    spike_day = today - timedelta(days=2)

    views_rows = []
    for i in range(10, -1, -1):
        d = today - timedelta(days=i)
        count = 25 if d >= spike_day else 2
        views_rows.append((d.isoformat(), count, max(1, count // 2)))
    _seed_views(isolated_paths["db"], repo_key, views_rows)

    conn = sqlite3.connect(isolated_paths["db"])
    snap = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT OR REPLACE INTO referrer_snapshots (repo, snapshot_at, referrer, count, uniques) VALUES (?, ?, ?, ?, ?)",
        (repo_key, snap, "reddit.com", 40, 30),
    )
    conn.commit()
    conn.close()

    run_dir = isolated_paths["runs"] / "owner-repo" / "20260101T000000Z"
    run_dir.mkdir(parents=True)
    posted = [
        {
            "channel": "r/testsub",
            "url": "https://www.reddit.com/r/testsub/",
            "platform_type": "subreddit",
            "posted_at": spike_day.isoformat() + "T09:00:00Z",
        }
    ]
    (run_dir / "posted.json").write_text(json.dumps(posted), encoding="utf-8")

    report = tm.generate_report("owner", "repo", days=14)

    assert "r/testsub" in report
    assert "referrer domain appears in the latest snapshot" in report
    segment = report.split("r/testsub")[1].split("vs the 7-day baseline")[0]
    assert "+" in segment  # baseline 2/day -> post-window 25/day is a large positive delta


def test_load_posted_events_merges_across_multiple_run_dirs(isolated_paths):
    for stamp, channel in [("20260101T000000Z", "chan-a"), ("20260201T000000Z", "chan-b")]:
        run_dir = isolated_paths["runs"] / "owner-repo" / stamp
        run_dir.mkdir(parents=True)
        entry = [
            {
                "channel": channel,
                "url": "https://example.com",
                "platform_type": "forum",
                "posted_at": "2026-01-01T00:00:00Z",
            }
        ]
        (run_dir / "posted.json").write_text(json.dumps(entry), encoding="utf-8")

    events = tm.load_posted_events("owner", "repo")
    assert {e["channel"] for e in events} == {"chan-a", "chan-b"}
