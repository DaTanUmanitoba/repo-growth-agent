# P2 Tracker — Build Notes

Different in kind from G1/G2/G3: this is a **plain Python script, not a Claude Code skill**.
Plan_MVP.md decided this from the start — pulling a REST API on a schedule and templating a
report needs no reasoning, so it doesn't need to be an agent, and doesn't count toward the
"3 LLM agents" total. `tools/track_metrics.py` is fully self-contained, same style as
`tools/fetch_repo_facts.py` — no SKILL.md, no `allowed-tools`, no gates of its own.

## One: GitHub only keeps 14 days — this script IS the memory, not GitHub

Checked GitHub's REST API docs before writing anything (same discipline as G1's web_search
version check — verify before building, don't guess). Confirmed: `/traffic/views`,
`/traffic/clones`, and `/traffic/popular/referrers` all only retain a rolling **14-day**
window. If this script isn't run at least every ~10 days, whatever happened in the gap is
gone for good — there's no way to backfill it later. That single fact drove the whole design:
`fetch` doesn't just print the API response, it persists every day it sees into a local SQLite
`metrics.db`, keyed by `(repo, date)` with `INSERT OR REPLACE` so re-running never loses or
duplicates data — the day GitHub reports as "today" is a live, still-accumulating count, and
re-fetching later in the day should overwrite the earlier partial number, which `INSERT OR
REPLACE` does for free.

`metrics.db` lives at the repo root, not inside a `runs/` directory — unlike G1/G2/G3's
per-run outputs, traffic history has to accumulate across every run and every repo this tool
ever tracks, so it doesn't belong to any single run.

## Two: a different token requirement than the rest of the project

`fetch_repo_facts.py`'s `GITHUB_TOKEN` is optional and just raises the public rate limit.
Traffic stats are a different animal entirely — they're **only visible to people with push
access to that specific repo**, full stop, token or no token. Wrote a distinct error message
for this (`get_token()` explains the difference explicitly) and a distinct 403 handler in
`TrafficClient._get()` that tells the user "this looks like a permissions problem, not a rate
limit" rather than a generic HTTP error — a plain "403 Forbidden" would be genuinely
misleading here since it's easy to assume it's the same rate-limit 403 the other script
handles.

## Three: `popular/referrers` has no per-day breakdown — attribution is a snapshot diff, not a timeline

This is the single biggest limitation of the whole feature, and it's structural, not a bug to
fix later: GitHub's referrers endpoint returns a rolling top-10 list with aggregate counts over
the trailing window — it does **not** tell you how many of today's views came from
`reddit.com` versus last week's. There is no API that gives that.

So `fetch` stores each call's referrer list as a dated **snapshot** (`referrer_snapshots`,
keyed by `(repo, snapshot_at, referrer)`) rather than pretending it's a daily time series.
`report` then does the only honest thing available: look at the *views* time series (which
genuinely is daily) for a bump around a known post date, and separately check whether the
posted channel's domain shows up in the *most recent* referrer snapshot. That's a correlation
— "views moved, and this referrer is currently in the top 10" — not proof that this specific
post caused that specific bump. The report's own wording says so explicitly, right next to the
numbers, not buried in a caveat nobody reads: "none of this is causal proof... treat it as a
lead to sanity-check yourself" — deliberately echoing the same framing CiteScan's own
citation-analysis disclaimer uses, since it's the same epistemic situation: a signal worth
looking at, not a verdict.

## Four: `posted.json` as the missing link — G1/G2's "structured data is truth, markdown is for reading" pattern, extended to G3

G3's `gate_4.md` always had a "Status log" section meant for exactly this, but it was never
actually wired to anything — the G3 build log flagged this as untested. Rather than have the
Tracker try to parse freeform markdown prose to find posted dates (which G1's build log
already ruled out once, for good reason — turning markdown back into structured data is
unreliable enough to need an LLM, which defeats the point of a "plain script"), added a
`posted.json` sidecar file per run directory. G3's Gate 4 now writes a structured entry there
*and* updates `gate_4.md`'s table for the human — same split G1/G2 already established between
a JSON source of truth and a markdown view for people, just applied one stage later than
originally built.

`load_posted_events()` globs `runs/<owner>-<repo>/*/posted.json` across every run for a given
repo (not just the latest one) and merges them — a repo might get posted to across several
different scouting/copywriting passes over time, and all of it should count toward attribution.

## Five: what got tested, what didn't

Tested (no `GITHUB_TOKEN` needed, exercises deterministic code only):
- `--help` / `fetch --help` output correctly
- `report` against an empty `metrics.db` prints a clear "no data yet, run fetch first" message
  instead of crashing or rendering an empty table
- `fetch` without `GITHUB_TOKEN` set fails with the distinct explanatory error, not a generic
  Python traceback
- The report renderer, against seeded synthetic data (a fake `testowner/testrepo` with 8 days
  of flat low traffic followed by a 3-day spike, plus a hand-written `posted.json` claiming a
  post 2 days before the spike): correctly computed a +1150% delta against baseline, and
  correctly matched `reddit.com` from the referrer snapshot against the posted channel's
  `reddit.com` URL. Test data and the fake run directory were deleted afterward — none of it
  is meant to be committed.

**Not tested**: an actual call to the GitHub Traffic API. This session had no `GITHUB_TOKEN`
configured at all, so the live-request path — and specifically whether the 403 permission
error message reads correctly against a *real* insufficient-permission response, not just the
logic I wrote to detect one — is unverified. Same situation G1 was in before its first real
run: the deterministic and templating logic is solid, the live API integration is the
remaining unknown.

## Six: not yet done

- No actual scheduling wired up (cron / Windows Task Scheduler / GitHub Actions). Deliberately
  out of scope for this pass — building the script and proving it works comes first, matching
  the project's own stated principle of validating manually before automating. Whichever
  scheduling mechanism gets picked is a separate decision with its own trade-offs (a GitHub
  Actions workflow would need the push-access token stored as a repo secret, for instance —
  worth a deliberate choice, not a default)
- Never run against CiteScan (or any real repo) end to end — next step once a suitably-scoped
  token exists
- No weekly-digest framing yet (Plan_MVP.md's P2 description mentions a "weekly report" —
  right now `report` just takes a `--days` window and renders whatever's in that window; there
  is no separate "here's what changed since last week" comparison). Worth adding once there's
  enough real accumulated history to make that comparison meaningful — premature against an
  empty database
