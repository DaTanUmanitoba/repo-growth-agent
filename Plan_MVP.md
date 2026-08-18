# Repo Growth Agent — MVP Plan

> **One-liner**: input a GitHub repo, output an actionable growth plan — diagnostic score,
> positioning, revise plan, distribution channels, per-platform copy — publishing is always a
> button a human presses.
>
> **What this is not**: not an auto-posting bot. Doesn't post content on HN / Reddit / X /
> issue trackers automatically.

---

## 0. Why split into agents at all (but not too finely)

These steps naturally have different **input sources, success criteria, and failure modes**:

| Step | Input source | Success criterion | Typical failure |
|---|---|---|---|
| Repo analysis | Code + git history + API | Factual accuracy | Fabricating features that don't exist |
| Scoring | Analysis results + fixed rubric | Reproducible, comparable | Score drift, different every run |
| Positioning | Analysis + competitors + market | Human approval | Self-indulgent, too generic |
| Revise plan | Low-scoring items | Actionable, prioritized | Dumping 40 items at once |
| Channel scouting | Web search | Channel genuinely exists and fits | Hallucinating a subreddit that doesn't exist |
| Copywriting | Positioning + channel tone | Matches platform norms | One draft blasted to every platform |
| Traffic tracking | GitHub Traffic API | Correct attribution | Crediting a channel for organic growth |

But **"different steps" doesn't mean "each step needs its own agent."** At the MVP stage,
isolating hallucination comes from **output structure + tool-permission constraints**, not
necessarily from "spinning up a separate agent identity." One agent working through several
steps internally, each step restricted in what it can read and whether it can go online,
achieves the same thing as "scoring can't be improvised, copy can't drift off-topic." 7 steps
compressed into **3 LLM agents**:

- **Diagnostician** = original A1 analysis + A2 scoring + A3 positioning candidates. Still
  three sequential steps internally, and the second step (scoring) is explicitly restricted to
  "only cite what step one produced, no re-reading the code" — the discipline lives in the
  prompt/workflow, not in agent separation.
- **Strategist** = original A4 revise plan + A5 channel scouting. Both are "given a confirmed
  positioning, plan what to do next" — channel scouting needs web access + fetch verification,
  the revise plan doesn't; combining them into one agent that calls tools as needed is fine.
- **Copywriter** = original A6, unchanged.

**Traffic tracking (original A7) no longer counts as an LLM agent** — periodically pulling the
GitHub API and templating a weekly report is pure scripting, no reasoning required; downgraded
to a P2-phase cron script, doesn't count toward the agent total.

**The Orchestrator** also isn't a "content agent" — it's a state machine + gating logic (who
runs first, whether a gate is open, retry on failure), it never calls an LLM to make a creative
judgment, so the whole system is **3 LLM agents + 1 orchestration script + 1 tracking
script**.

---

## 1. System architecture

```
                     ┌──────────────┐
                     │ Orchestrator │  state machine + HITL gates (not LLM)
                     └──────┬───────┘
              ┌─────────────┼──────────────┐
              ▼              ▼              ▼
       ┌─────────────┐ ┌───────────┐ ┌────────────┐
       │ Agent 1     │ │ Agent 2   │ │ Agent 3    │
       │ Diagnostician│→│ Strategist│→│ Copywriter │
       │ analyze→score│ │ revise    │ │ per-platform│
       │ →positioning │ │ +channels │ │ drafts     │
       └─────────────┘ └───────────┘ └────────────┘
                                             │
                                             ▼
                                      (P2) Tracker script
                                      periodic pull, not an agent
```

### Agent roster

| ID | Name | Internal steps | Tools | Output |
|---|---|---|---|---|
| **G1** | Diagnostician | ① fetch repo facts (README/code structure/dependencies/demo/activity) → ② score against a fixed rubric (with a per-item checklist), **only citing ①'s fields, no re-reading the repo** → ②.5 generate a revise plan for fail/partial items (P0 ≤5 items + backlog) → ③ generate 3 positioning candidates | GitHub API, file read, web search (③ only) | `analysis.json` + `score.json` + `improvements.json` + `positioning.json` |
| **G2** | Strategist (built, see [.claude/skills/channel-scout](.claude/skills/channel-scout/SKILL.md)) | Search for real channels (subreddit/forum/awesome-list/newsletter) and **attempt WebFetch verification on each one individually** — ones that open go into `channels`, ones that don't open but have solid search evidence go into `unverifiable` (honestly labeled, neither treated as verified nor discarded as a hallucination), ones with neither go into `rejected` | WebSearch + WebFetch | `channels.json` |
| **G3** | Copywriter (built, see [.claude/skills/growth-copywriter](.claude/skills/growth-copywriter/SKILL.md)) | Write one draft per selected channel's `platform_type` (awesome-list entry/Reddit post/forum reply/Zhihu answer are each a different format), produces drafts only to `drafts/`, `allowed-tools` has no tool that can publish, physically | file write (WebFetch only for awesome-list types, to check existing formatting) | `drafts/*.md` + `gate_4.md` |
| — | Orchestrator (not LLM) | Orchestration, state persistence, HITL gates, retry on failure — under the v2 architecture this role is carried by the user themselves + the Claude Code conversation flow, no separate code | Everything | The files in each run directory are the state |
| — | Tracker script (P2, not LLM, built — `tools/track_metrics.py`) | Pull views/clones/referrers, persist locally (GitHub only retains 14 days), correlate against `posted.json` entries G3 writes at Gate 4. Needs a `GITHUB_TOKEN` with push access — a different requirement than the other tools' optional read-only token. Attribution is stated as correlation, never proof — GitHub's referrer data has no per-day breakdown | GitHub Traffic API, SQLite | `metrics.db` + markdown report |

**The key discipline survives the merge**: internally, the diagnostician's step ② (scoring) is
still "input-locked" — no web access, no re-reading the repo, only consuming step ①'s
structured output, keeping scores reproducible and comparable across projects. What got merged
was the agent identity, not this rule.

**G2 scope adjustment**: the original plan had G2 = revise plan + channel scouting. When it
actually got built, "revise plan" moved into G1's Step 2.5 — the reasoning being that a revise
plan is fundamentally "suggest actions for the fail/partial items in the score," sharing the
same data source as scoring itself. Producing it in G1 in one pass saves a run, and avoids
having to pass "which items scored low" between G1 and G2. G2 now focuses on exactly one
thing: channel scouting.

---

## 2. Human-in-the-Loop gates

Four gates, unchanged — just hung on 3 agents instead of 7:

```
G1 Diagnostician · steps ①② (analyze + score)
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 1: Fact check                   │
        │ "Anything wrong in the analysis?"        │
        │ Human corrects one thing → score recalcs │
        └─────┬─────────────────────────────────┘
              ▼
     G1 Diagnostician · step ③ (positioning candidates)
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 2: Positioning confirmation      │
        │ (the most important one)                 │
        │ 3 candidates, human picks 1 or writes own │
        │ Wrong positioning = everything downstream │
        │ is wasted work                            │
        └─────┬─────────────────────────────────┘
              ▼
         G2 Strategist (channel scouting)
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 3: Channel scope                 │
        │ Channel list, nothing selected by default│
        │ (unlike Gate 1/2: this gate defaults to  │
        │ rejecting, not accepting)                │
        └─────┬─────────────────────────────────┘
              ▼
           G3 Copywriter
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 4: Publish confirmation           │
        │ (never automated)                         │
        │ Review each one → copy → human posts it   │
        │ themselves                                │
        │ System only ever logs "I posted it,"      │
        │ never posts on its own                    │
        └─────┬─────────────────────────────────┘
              ▼
      (P2) Tracker script → next round
```

**Gate 4's red line**: no automated publishing, from MVP through V2. Three reasons —
(1) HN/Reddit are extremely strict about automation, the ban risk is real; (2) automated
content pollutes communities and damages the project's own reputation; (3) the human's last
look before publishing is the final filter against hallucination.

**How the gates are implemented**: each gate writes a `gate_N.md` to the working directory,
containing what needs confirming plus fields the human can edit directly. Once the human edits
the file, the orchestrator reads it back and continues. Simplest option at the CLI stage, and
it leaves a natural audit trail.

---

## 3. Scoring rubric (G1 step ②'s fixed standard)

100 points total, every item needs a **cited piece of evidence** (pointing at a specific field
from step ①'s output) — a score without evidence is invalid.

| Dimension | Weight | Checklist items |
|---|---:|---|
| **First-Impression Persuasiveness** | 25 | Is the one-liner in the first 3 lines / is there a demo GIF or screenshot / is there a live demo link / are badges kept restrained |
| **Onboarding Cost** | 20 | Can quickstart run in 5 minutes / is there a no-install entry point / are dependencies intimidating / is there a copy-pasteable first command |
| **Discoverability** | 20 | Quantity and quality of GitHub topics / description keywords / any external articles that would surface it in search / listed in any awesome-list |
| **Credibility** | 15 | LICENSE / tests / CI / commit activity in the last 90 days / issue response / CHANGELOG present |
| **Contribution Friendliness** | 10 | CONTRIBUTING / good-first-issue / code structure clarity |
| **Community Assets** | 10 | stars / forks / Discussions / external mentions |

Tiers: **0–40, don't promote yet, it wouldn't retain anyone** | **41–70, fix the first
impression, then promote** | **71+, worth investing in channels**

---

## 4. Case study: CiteScan (validated against a real repo)

`https://github.com/DaTanUmanitoba/CiteScan` — Scholar Citation Integrity Detector, Python
3.11 + Streamlit, MIT, 1 star.

**G1 step ① facts**: the description is well-written (already has keywords + audience); the
README has quickstart / tests / deployment / data sources / project structure / known
limitations / screenshots; there's a no-install demo on Streamlit Cloud.

**G1 step ② initial scoring take**: this project **isn't a bad README**, it's **zero
distribution**. Discoverability is near 0 — this kind of project's natural audience (students
applying to PhD programs) simply doesn't browse GitHub.

**G1 step ③ positioning directions**: Candidate 1 is "academic integrity detection tool"
(targeting researchers/journal editors, a small but precise market), Candidate 2 is "advisor
red-flag checker" (targeting applicants, a huge audience, strong pain point, high viral
potential). **Candidate 2 is clearly stronger** — but that's exactly the call Gate 2 should
leave to the human, not the agent.

**G2 channel directions** (audience determines channels): r/gradadmissions, r/PhD,
1point3acres, Zhihu's "how to choose an advisor" threads, academic Twitter, and
awesome-open-science-style lists. **Note that most of these channels aren't in the GitHub
ecosystem at all** — which is exactly why channel scouting has to be a real web search with
fetch verification, not a template.

**Conclusion**: CiteScan is a textbook example of "good product, zero distribution" — a great
first dogfooding target.

---

## 5. Phased delivery

### P0 — MVP ✅ complete
`repo url → a markdown report`

- **G1 diagnostician** works end to end (analyze → score+checklist → revise plan →
  positioning candidates, four internal steps run in sequence)
- Gate 1 and Gate 2 confirmed in conversation, `gate_N.md` kept for the record
- Output: diagnostic report + per-dimension checklist + score + P0 revise plan (≤5 items) +
  backlog + positioning candidates
- **Acceptance**: ran CiteScan through it twice for real — the first pass scored 51; after
  applying the revise plan to the actual repo and rerunning, it climbed to 74, and all 5 P0
  suggestions landed on the checklist items they targeted. Passed.

### P1 — Channels and copy ✅ fully built
- **G2 strategist (channel scouting) built**, see
  [.claude/skills/channel-scout](.claude/skills/channel-scout/SKILL.md) — the revise-plan half
  of the original plan moved into G1 (see "G2 scope adjustment" above), G2 now does channel
  scouting only, **every channel must be individually attempted via WebFetch** — genuinely
  unreachable ones with solid evidence go into `unverifiable` (honestly labeled, not discarded
  as a hallucination), ones with neither go into `rejected`, guarding against hallucination
- Gate 3: channel scope, nothing selected by default, human picks actively
- **G3 copywriter built**, see
  [.claude/skills/growth-copywriter](.claude/skills/growth-copywriter/SKILL.md) — writes a
  draft per selected channel's `platform_type` (awesome-list entry, Reddit post, forum reply,
  Q&A-platform answer each get their own template), `allowed-tools` has no tool that can
  publish anything, automated publishing is physically impossible
- Gate 4: publish confirmation, the red line is "confirming these are drafts, you post them
  yourself" — not "is the content right" — never asks "want me to post this for you," the
  answer is always no
- **Acceptance**: ran against CiteScan for real — G2 found 9 channels (4 verified
  awesome-lists + 5 unverifiable communities, `rejected` empty), the user selected all of
  them; G3 also validated end to end producing 9 real platform-matched drafts

### P2 — Tracking loop (script, not an agent) ✅ built and validated against real traffic
- **Tracker script built**, `tools/track_metrics.py` — `fetch` pulls `/traffic/views`,
  `/traffic/clones`, `/traffic/popular/referrers` and persists them to a local SQLite
  `metrics.db` (gitignored); `report` renders a markdown summary and **saves it** to
  `reports/<owner>-<repo>/<timestamp>.md` (gitignored, same naming convention as `runs/`) —
  originally only printed to stdout, fixed after the user went looking for the file and it
  didn't exist anywhere
- **Why persistence matters here specifically**: GitHub only retains 14 days of traffic
  history — this script has to be run at least every ~10 days or history is lost for good.
  Actually scheduling that (cron / Task Scheduler / GitHub Actions) is a separate decision from
  building the script, deliberately not made yet
- **Channel attribution**: G3's Gate 4 now writes `posted.json` (structured, machine-readable)
  alongside `gate_4.md` (human-readable) whenever a user reports posting something. `report`
  cross-references posted dates against the stored view/clone history and the most recent
  referrer snapshot. **Explicitly stated as correlation, not proof** — GitHub's referrer
  endpoint has no per-day breakdown, only a rolling top-10 total, so there's no way to prove a
  specific day's views came from a specific channel, only that views moved around the same
  time a channel's domain showed up in a later snapshot
- **Requires a different token than the rest of the project**: traffic stats are only visible
  to repo collaborators — `GITHUB_TOKEN` needs push access to the specific repo being tracked,
  not just public read access like `fetch_repo_facts.py`'s optional token
- **Acceptance**: report renderer validated first against synthetic data (a seeded spike + a
  fake `posted.json` correctly produced a "+1150% vs baseline, referrer domain matched"
  correlation line), then the real thing — user generated a fine-grained GitHub token scoped
  to `Administration: Read-only` on CiteScan, ran `fetch` for real, and `report` rendered
  actual traffic (13 views on launch day tapering to near-zero, `github.com` as the only real
  referrer so far) plus a real saved file. No posted-channel events yet since nothing's been
  published through Gate 4 for real — that section will exercise once one is

### P3 — (optional) Web UI
Only after the CLI has proven its value. Don't build a UI up front.

---

## 6. Technical choices

**v2 (current): runs inside Claude Code, not a standalone Python program**

- **Agent framework**: `.claude/skills/repo-diagnostician/SKILL.md` and the G2/G3 skills,
  executed by the user's own Claude Code session — works with either a Pro/Max subscription or
  an API key, transparent to the project code, no separate `ANTHROPIC_API_KEY` needed. Modeled
  on another project's (`ai-job-search`) architecture (`.claude/commands` + `.claude/skills` +
  `.claude/agents`, slash commands driving Claude Code to read files, run scripts, go online,
  and write results itself).
- **How the discipline is enforced**: v1 used Python code + `tool_choice` to force structured
  output, guaranteeing "each step only sees its designated input"; v2 replaced that with
  **explicit rules written into SKILL.md** ("this step may only cite X, never Y"), relying on
  Claude Code to follow them itself, with no code-level hard validation. This is an accepted
  trade-off: reliability takes a hit, in exchange for zero extra billing and not having to
  maintain a separately-metered API integration. Trade-off details in
  [doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md).
- **The deterministic part stays in Python**: `tools/fetch_repo_facts.py` — GitHub API
  fact-gathering, no LLM involved, Claude Code calls it via the `Bash` tool, playing the same
  role as the CLI scrapers in `ai-job-search`.
- **Data**: GitHub REST API (`GITHUB_TOKEN` optional, rate-limited to 60/hour without it),
  WebSearch (allowed during G1 step ③'s positioning stage to look up comparable projects)
- **State**: the filesystem is the database — each run gets its own directory, every
  intermediate artifact lands as md/json. **Readable, hand-editable, diffable — a natural fit
  for HITL**
- **Not introduced**: vector databases, message queues, any orchestration platform, and no
  more need for the `anthropic` SDK dependency

<details>
<summary>v1 (deprecated): the Python version that called the Messages API directly</summary>

The first version built was pure Python: the official `anthropic` SDK calling
`messages.create()`, each step forcing `tool_choice` to get structured JSON,
`ANTHROPIC_API_KEY` billed per token. It worked and was validated (see the build log), but the
user already had a Claude subscription, and running a separate API integration just to save a
few cents in token cost wasn't worth it — hence the switch to v2 above. v1's implementation and
validation record are still kept in the build log as a reference for "if this ever needs to
become a standalone tool distributable to other people" — v2's hard dependency is the user
having Claude Code open; if the goal is ever "no Claude Code dependency, a pure CLI tool," v1's
approach is still the right one.

</details>

```
runs/<owner>-<repo>/<timestamp>/
  ├── facts.json           Step 0, raw facts fetched by tools/fetch_repo_facts.py
  ├── analysis.json        G1 step ①
  ├── score.json           G1 step ②
  ├── gate_1.md            🚦 archive; human confirms/edits the json in conversation
  ├── positioning.json     G1 step ③
  ├── gate_2.md            🚦 archive; human picks positioning in conversation
  ├── improvements.json    G1 step ②.5
  ├── channels.json        G2
  ├── gate_3.md             🚦 archive; human picks channels in conversation
  ├── drafts/              G3
  ├── gate_4.md             🚦 archive; human-readable publish status log
  └── posted.json           G3 writes this when told something was posted;
                              machine-readable, P2's Tracker reads it for attribution

metrics.db                  P2 Tracker's SQLite store, repo root, gitignored — NOT per-run,
                              accumulates across all runs/repos since traffic history needs to
                              outlive any single run directory
reports/<owner>-<repo>/<timestamp>.md
                              P2 Tracker's saved report output, gitignored — same
                              owner-repo/timestamp convention as runs/, but a separate tree
                              since a report isn't tied to any single G1/G2/G3 run
```

---

## 7. Risks

| Risk | Mitigation |
|---|---|
| **Hallucinated channels** (a subreddit / awesome-list that doesn't exist) | G2 attempts WebFetch verification on every channel; genuinely unreachable ones with solid search evidence go into `unverifiable` (honest, not discarded), ones with neither are dropped into `rejected` |
| **Score drift** (the same repo scores very differently run to run) | G1 step ②'s input is restricted (only consumes step ①'s output) + fixed rubric + mandatory evidence citations; regression-test against a fixed sample repo |
| **Cross-step "flavor bleed"** (scoring/copy gets skewed by other content in the same context after merging agents) | Step boundaries are written into the prompt structure (explicitly "the following may only cite field X"), output goes through independent schema validation, rather than relying on agent separation for isolation |
| **Copy that reads the same everywhere** | A separate style guide per channel feeds into G3, instead of one generic prompt |
| **Platform bans** | No automated publishing. Red line. |
| **Too many suggestions to act on** | G2 (originally G4) caps output at 5 P0 items; the rest downgrade to backlog |
| **API rate limits** | GitHub token + cache results to the run directory |

---

## 8. Next steps

1. Build **G1 diagnostician** (three internal steps), run it on CiteScan, manually check
   analysis accuracy and whether scoring reproduces
2. Calibrate the rubric: run it against 3–5 more known projects (one high-star, one
   mid-range, one cold-start) to confirm the score distribution is sane
3. Get Gate 2 working end to end, producing CiteScan's positioning candidates, human picks one
4. Manually run CiteScan through one full promotion cycle and record the process — **that
   record becomes the prompt blueprint for G2/G3**

> Core principle: **do it by hand once before automating it**. An agent built without ever
> having promoted a project by hand will only produce correct-sounding filler.
