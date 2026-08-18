# repo-growth-agent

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

## Current state: G1 diagnostician + G2 channel scout + G3 copywriter

All three are built — G1 (analyze + score + revise plan + positioning), G2 (channel
scouting), and G3 (copywriting). See [Plan_MVP.md](Plan_MVP.md).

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

`tools/fetch_repo_facts.py` is the one standalone script — pure data-fetching, no LLM
involved, can be run on its own:

```bash
uv run python tools/fetch_repo_facts.py DaTanUmanitoba/CiteScan
```

For the build process and the trade-offs between the two architecture versions, see
[doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md),
[doc/g2-channel-scout-build-log.md](doc/g2-channel-scout-build-log.md), and
[doc/g3-copywriter-build-log.md](doc/g3-copywriter-build-log.md).
