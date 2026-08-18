# repo-growth-agent

[![Tests](https://github.com/DaTanUmanitoba/repo-growth-agent/actions/workflows/test.yml/badge.svg)](https://github.com/DaTanUmanitoba/repo-growth-agent/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Input a GitHub repo, get an actionable growth plan: diagnostic score, positioning, revise
plan, distribution channels, per-platform copy. Publishing is always confirmed by a human —
no automatic posting.

See [Plan_MVP.md](Plan_MVP.md) for details.

## Quick start

Depends on [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

Automatically creates a `.venv` and installs dependencies — no manual `pip install` or venv
activation needed.

`GITHUB_TOKEN` is optional (`export GITHUB_TOKEN=...`) — without it you're rate-limited to 60
requests/hour.

## Current state: all four stages built

G1 (analyze + score + revise plan + positioning), G2 (channel scouting), G3 (copywriting),
and P2 (traffic tracking) are all built and validated against a real repo. See
[Plan_MVP.md](Plan_MVP.md).

**Runs inside Claude Code, not as a standalone Python program** — uses your own Claude
account (Pro/Max subscription or an API key, either works), no separate `ANTHROPIC_API_KEY`
needed. Open Claude Code in this repo's directory and say:

```
analyze DaTanUmanitoba/CiteScan
```

or `/diagnose DaTanUmanitoba/CiteScan`. It fetches GitHub facts, analyzes, and scores (with a
per-item checklist), gives a revise plan, then stops in the conversation and waits for your
confirmation (Gate 1); once confirmed, it generates 3 positioning candidates for you to pick
from (Gate 2).

Once positioning is confirmed, say "find channels for it" or `/scout DaTanUmanitoba/CiteScan`
— it searches the web for subreddits/forums/awesome-lists matching the confirmed positioning,
**every channel is actually opened and verified** before it makes the list; failed
verifications are recorded with a reason instead of silently dropped. It then stops and waits
for you to check off which ones you want to pursue (Gate 3, nothing selected by default).

Once channels are selected, say "write copy" or `/draft DaTanUmanitoba/CiteScan` — it writes
one platform-matched draft per selected channel (an awesome-list PR entry reads nothing like a
Reddit post). Drafts only — it never publishes anything, and physically can't (Gate 4).

## Tracking traffic (P2)

Once you've actually posted somewhere, `tools/track_metrics.py` pulls GitHub traffic stats
and correlates them against what you posted and when — a plain script, not a Claude Code
skill, since pulling an API on a schedule needs no reasoning:

```bash
uv run python tools/track_metrics.py fetch DaTanUmanitoba/CiteScan   # needs a GITHUB_TOKEN
                                                                       # with push access to
                                                                       # that specific repo
uv run python tools/track_metrics.py report DaTanUmanitoba/CiteScan
```

Or just say "track CiteScan" / `/track DaTanUmanitoba/CiteScan` in Claude Code. GitHub only
retains 14 days of traffic history, so `fetch` needs to run at least every ~10 days to keep
history from being lost — this repo doesn't schedule that for you, wire up cron / Task
Scheduler / GitHub Actions yourself if you want it automatic. Reports save to
`reports/<owner>-<repo>/<timestamp>.md`.

`tools/fetch_repo_facts.py` is the one other standalone script — pure data-fetching, no LLM
involved, can be run on its own:

```bash
uv run python tools/fetch_repo_facts.py DaTanUmanitoba/CiteScan
```

## Project structure

```
.claude/
  skills/            G1/G2/G3 — the actual instructions Claude Code follows
  commands/          /diagnose, /scout, /draft, /track
tools/
  fetch_repo_facts.py   deterministic GitHub fact-gathering (G1's input)
  track_metrics.py      P2 tracker (fetch + report subcommands)
tests/               pytest suite for tools/*.py — run with `uv run pytest`
doc/                 build logs: decisions and trade-offs behind each stage
Plan_MVP.md          architecture, rubric, phased delivery plan
runs/                per-repo, per-run output (gitignored)
reports/             P2 tracker's saved reports (gitignored)
metrics.db           P2 tracker's local traffic history (gitignored)
```

## Running tests

```bash
uv run pytest
```

## License

[MIT](LICENSE)

For the build process and the trade-offs between the two architecture versions, see
[doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md),
[doc/g2-channel-scout-build-log.md](doc/g2-channel-scout-build-log.md),
[doc/g3-copywriter-build-log.md](doc/g3-copywriter-build-log.md), and
[doc/p2-tracker-build-log.md](doc/p2-tracker-build-log.md).
