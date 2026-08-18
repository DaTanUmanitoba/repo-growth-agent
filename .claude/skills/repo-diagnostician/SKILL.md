---
name: repo-diagnostician
description: >
  Analyzes a GitHub repo: fetches facts, scores it against a fixed rubric, generates 3
  positioning candidates. Each of the three steps is restricted to a narrow input, enforced
  by the rules written in this document rather than by splitting into separate agents.
  Triggers on: diagnose repo, analyze repo, repo growth, /diagnose
allowed-tools: Read, Write, Bash(python tools/fetch_repo_facts.py:*), Bash(mkdir:*), Bash(date:*), WebSearch, Glob
---

# Repo Diagnostician (G1)

Corresponds to the G1 diagnostician in [Plan_MVP.md](../../../Plan_MVP.md). Three steps: fetch
facts → score → positioning candidates. What each step is allowed to see is **a rule written
directly in this document**, not a code-level constraint — that's the trade-off accepted when
this was migrated from the Python+API architecture, see
[doc/g1-diagnostician-build-log.md](../../../doc/g1-diagnostician-build-log.md) for the
migration record.

**Core discipline, throughout**: every judgment must be traceable to evidence (a specific
field or exact quote from the previous step's output). No judgment without evidence — if it
can't be substantiated, write "not provided" / "cannot determine," don't fabricate it.

## Trigger conditions

The user says "analyze repo xxx," "diagnose <repo>," "/diagnose <repo>," or hands over a
GitHub URL and asks for a growth-potential assessment.

## Step 0: Set up the run directory

```bash
mkdir -p "runs/<owner>-<repo>/<timestamp>"
```
Use `date -u +%Y%m%dT%H%M%SZ` for the timestamp. Then run the fact-gathering script (plain
script, no LLM involved):

```bash
python tools/fetch_repo_facts.py <owner>/<repo> --out "runs/<owner>-<repo>/<timestamp>/facts.json"
```

If this step errors (repo doesn't exist, rate-limited), tell the user the error verbatim and
stop — don't guess your way past it.

## Step 1: Analyze (facts.json only)

Read the `facts.json` just written. **This step may only cite fields from this file — no
WebFetch/WebSearch to look at the actual repo code or web pages, and no filling gaps from
"projects like this usually..."** Fields you can't determine, fill honestly with `null` /
`"not provided"`.

Write `analysis.json`, structured like this:

```json
{
  "one_liner_position": "the repo's own one-line positioning; null if not in the first few lines",
  "has_demo_visual": true,
  "has_live_demo": true,
  "quickstart_command_present": true,
  "quickstart_estimated_minutes": 5,
  "dependency_friction": "low | medium | high",
  "topics_quality_note": "brief judgment on topic count/keyword quality",
  "contribution_friendly_note": "brief judgment on CONTRIBUTING/good-first-issue/code clarity",
  "has_license": true,
  "license_spdx": "MIT",
  "has_ci": false,
  "has_tests": true,
  "has_changelog": false,
  "commits_last_90d": 9,
  "commit_activity_note": "9 commits in 90 days, judgment: occasional maintenance / active / nearly stalled, brief explanation",
  "stars": 1,
  "forks": 0,
  "community_note": "brief judgment on star/fork magnitude — negligible attention, early stage, or already has real community size",
  "evidence": {
    "has_demo_visual": "quote from the screenshot.png line in the README, or the facts.json field name"
  }
}
```

`has_license`/`license_spdx`/`has_ci`/`has_tests`/`has_changelog`/`commits_last_90d`/`stars`/`forks`
are objective facts carried straight over from `facts.json` (not judgments) — Step 2 needs
them to score Credibility and Community Assets. **Missing these means Step 2 can't evaluate
those two dimensions at all and has to score them low for lack of information** — this bit us
the first time CiteScan was run on 2026-08-17, and the schema was patched to add them.

Each key in `evidence` corresponds to one of the judgments above; the value is either a direct
quote or the `facts.json` field name it came from. Objective numeric/boolean fields (`stars`,
`has_license` and the like) don't strictly need their own evidence entry — they're copied
straight from facts.json, so the source is the field name itself.

**Information the pipeline still doesn't cover** (the rubric mentions it, but `facts.json`
never fetches it): issue response time, Discussions activity, external mention count. Score
these honestly as insufficient-information at Step 2 — don't go searching the web to fill the
gap, Step 1/2 don't allow web access; that's Step 3's job.

## Step 2: Score (analysis.json only)

**This step may only cite the `analysis.json` just written — no re-reading facts.json, no
re-looking at the repo.** This keeps scoring reproducible: running the same repo twice
shouldn't produce different scores just because this run happened to glance at the code again.

Fixed rubric, 100 points total:

| Dimension | Weight | Checklist items |
|---|---:|---|
| First-Impression Persuasiveness | 25 | Is the one-liner in the first 3 lines / is there a demo GIF or screenshot / is there a live demo link / are badges kept restrained |
| Onboarding Cost | 20 | Can quickstart run in 5 minutes / is there a no-install entry point / are dependencies intimidating / is there a copy-pasteable first command |
| Discoverability | 20 | Quantity and quality of GitHub topics / description keywords / any external articles that would surface it in search / listed in any awesome-list |
| Credibility | 15 | LICENSE / tests / CI / commit activity in the last 90 days / issue response / CHANGELOG present |
| Contribution Friendliness | 10 | CONTRIBUTING / good-first-issue / code structure clarity |
| Community Assets | 10 | stars / forks / Discussions / external mentions |

Tiers: **0–40, don't promote yet, it wouldn't retain anyone** | **41–70, fix the first
impression, then promote** | **71+, worth investing in channels**

Write `score.json`. Besides the total and a rationale, each dimension needs its rubric row's
checklist items broken out individually — as many `checklist` entries as the rubric lists for
that row, one-to-one, none skipped:

```json
{
  "dimensions": [
    {
      "name": "First-Impression Persuasiveness", "weight": 25, "score": 18,
      "checklist": [
        {"item": "Is the one-liner in the first 3 lines?", "status": "pass", "note": "the description field itself is"},
        {"item": "Is there a demo GIF or screenshot?", "status": "pass", "note": "README has screenshot.png"},
        {"item": "Is there a live demo link?", "status": "pass", "note": "..."},
        {"item": "Are badges kept restrained?", "status": "unknown", "note": "no corresponding field in analysis.json"}
      ],
      "rationale": "...",
      "evidence_refs": ["has_demo_visual", "one_liner_position"]
    }
  ],
  "total": 62,
  "tier": "41-70",
  "summary": "one or two sentences overall"
}
```

`status` is one of `pass` / `fail` / `partial` / `unknown` (`unknown` = analysis.json has no
corresponding data, not "assume it passes" or "assume it fails"). Every dimension's
`evidence_refs` must cite field names from `analysis.json` — never a new fact, never empty.

## Step 2.5: Revise plan (concrete actions for fail/partial items)

**This step may only propose actions for the specific `checklist` items in `score.json` that
are `fail` or `partial`** — no inventing actions out of nowhere, and no suggestions on items
that are already `pass`. **Only fix things the repo itself controls** (README, topics,
CONTRIBUTING, CHANGELOG, CI workflow, that kind of thing) — finding channels or writing
promotional copy isn't this step's job, G2/G3 aren't built yet, so if a suggestion needs those
capabilities, put it in the backlog with a note: "needs G2 channel scouting / G3 copy, on
hold."

Write `improvements.json`:

```json
{
  "p0": [
    {
      "action": "Add GitHub topics to the repo",
      "why": "The topics checklist item in Discoverability is a fail, and it's the highest-weight signal",
      "target_dimension": "Discoverability",
      "effort": "low",
      "how": "Add them on the repo's Settings page. Suggested: citation-analysis, academic-integrity, ...",
      "expected_impact": "Discoverability goes from fail to pass, this dimension's score should move noticeably"
    }
  ],
  "backlog": [
    {"action": "...", "why": "...", "note": "why this isn't being done now (high cost / low impact / needs a capability that isn't built yet)"}
  ]
}
```

`p0` is **capped at 5 items**, sorted by "high impact, low cost" — anything past 5 moves to
`backlog`. Every `p0` item's `why` must point back to a specific `checklist` item in
`score.json` — no adding items on a hunch.

## 🚦 Gate 1: Fact check + revise plan (stop here, wait for confirmation)

Render this content in order in the chat, **and also write a `gate_1.md`** to the run
directory for the record:

1. The one-liner, total score/tier
2. **The full checklist for every dimension** (not just a score and a one-line summary — list
   every rubric checklist item's pass/fail/partial/unknown, so it's immediately clear which
   specific items are costing points in each dimension)
3. `improvements.json`'s P0 revise plan (each item with why + how + expected impact),
   backlog as its own small section

After rendering, ask:

> Anything wrong or missing in the analysis, scoring, or revise plan? If it's good, I'll move
> on to positioning candidates; if something's off, tell me what to change and I'll update the
> corresponding json files before continuing.

**Do not proceed to Step 3 before the user responds.** This is a real human confirmation
point, not a formality. If the user flags a wrong judgment, edit the corresponding json file
directly (no need to rerun Step 1/2's LLM judgment unless the user asks for a full
re-analysis), then continue.

## Step 3: Positioning candidates (analysis.json + score.json, web access allowed)

This step can use WebSearch to look up comparable projects and competitors, to check whether
the target audience and differentiation actually hold up or are too generic. **But all 3
candidates must be grounded in capabilities that actually show up in analysis.json — never
invent a feature the repo doesn't have.**

The 3 candidates need genuine strategic differences between them (different audiences,
different angles) — not 3 rewordings of the same thing.

Write `positioning.json`:

```json
{
  "candidates": [
    {"one_liner": "...", "target_audience": "...", "keywords": ["..."],
     "differentiation": "...", "rationale": "..."}
  ],
  "recommended_index": 1,
  "recommendation_rationale": "why this one is best"
}
```

Must be exactly 3 candidates.

## 🚦 Gate 2: Positioning confirmation (the most important one, also stops here)

List the 3 candidates in the chat, plus which one you recommend and why, write a `gate_2.md`
for the record, then ask:

> Pick one candidate, or write your own — get the positioning wrong and everything downstream
> (channels, copy) is wasted work.

Wait for the user to make a pick before continuing (channel scouting/copywriting belong to
G2/G3, not built yet).

## Known MVP simplifications

- `gate_1.md` / `gate_2.md` are human-readable archives — they are never parsed back into
  JSON. To correct a judgment, edit the corresponding `.json` file directly; editing the
  markdown won't do anything.
- `tools/fetch_repo_facts.py` truncates the README at 6000 characters and caps the 90-day
  commit count at 100 — see the comments in the script itself for details.
- No issue-response-time analysis (one item under the Credibility dimension) — reflect the
  missing information honestly when scoring, don't guess just to fill it in.
