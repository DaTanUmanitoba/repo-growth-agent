# Repo Growth Agent — MVP Plan

> **One-liner**: input a GitHub repo, output an actionable growth plan — diagnostic score,
> positioning, revise plan, distribution channels, per-platform copy — publishing is always a
> button a human presses.
>
> **What this is not**: not an auto-posting bot. Doesn't post content on HN / Reddit / X /
> issue trackers automatically.

---

## 0. Why multiple agents are needed

A single agent can't do this — not because there's "a lot of tasks," but because these steps
have **completely different input sources, success criteria, and failure modes**:

| Step | Input source | Success criterion | Typical failure |
|---|---|---|---|
| Repo analysis | Code + git history + API | Factual accuracy | Fabricating features that don't exist |
| Scoring | Analysis results + fixed rubric | Reproducible, comparable | Score drift, different every run |
| Positioning | Analysis + competitors + market | Human approval | Self-indulgent, too generic |
| Revise plan | Low-scoring items | Actionable, prioritized | Dumping 40 items at once |
| Channel scouting | Web search | Channel genuinely exists and fits | Hallucinating a subreddit that doesn't exist |
| Copywriting | Positioning + channel tone | Matches platform norms | One draft blasted to every platform |
| Traffic tracking | GitHub Traffic API | Correct attribution | Crediting a channel for organic growth |

Mixed into one prompt, the model ends up crossing wires between "fact extraction" and
"creative liberty" — the most common failure mode for systems like this. **The core value of
splitting them up is isolating hallucination**: the analysis agent may only cite what it
actually read; the creative agent may only build on the analysis agent's conclusions.

---

## 1. System architecture

```
                        ┌──────────────┐
                        │ Orchestrator │  state machine + HITL gates
                        └──────┬───────┘
         ┌─────────────┬───────┼────────┬──────────────┐
         ▼             ▼       ▼        ▼              ▼
    ┌─────────┐  ┌─────────┐ ┌──────┐ ┌─────────┐ ┌─────────┐
    │A1 Analyze│→│A2 Score │ │A3 Pos│ │A5 Channel│ │A7 Track │
    └─────────┘  └────┬────┘ └──┬───┘ └────┬────┘ └─────────┘
                      ▼         ▼          ▼
                  ┌─────────────────┐  ┌─────────┐
                  │ A4 Revise Plan  │  │A6 Copy  │
                  └─────────────────┘  └─────────┘
```

### Agent roster

| ID | Name | Responsibility | Tools | Output |
|---|---|---|---|---|
| **A1** | Repo Analyst | Fetch and understand the repo: README, code structure, dependencies, demo, git activity, issue/PR state | GitHub API, file read | `analysis.json` |
| **A2** | Scorer | Score against a fixed rubric, cite evidence for every item | None (pure reasoning, restricted input) | `score.json` |
| **A3** | Positioner | One-line positioning, ICP, keywords, competitor comparison, differentiation | web search | `positioning.md` |
| **A4** | Improver | Generate a revise plan for low-scoring items (README rewrite, topics, docs, demo suggestions) | file write | `improvements/` |
| **A5** | Channel Scout | Find real, on-target distribution channels: awesome-lists, subreddits, forums, newsletters, conferences | web search + fetch | `channels.json` |
| **A6** | Copywriter | Write drafts matched to each channel's tone (HN / Reddit / X / Juejin / V2EX all differ) | None | `drafts/` |
| **A7** | Tracker | Periodically pull stars/traffic/referrers, attribute to channels | GitHub API, cron | `metrics.db` + weekly report |
| **O** | Orchestrator | Orchestration, state persistence, HITL gates, retry on failure | Everything | `run_state.json` |

**A2's special design**: the Scorer has no web access and doesn't read the raw repo, it only
consumes A1's structured output. This is what keeps scoring reproducible and comparable across
projects.

---

## 2. Human-in-the-Loop gates

This is the backbone of the whole system, not a patch bolted on. Four gates, and at each one
the human can **approve / edit / send back**:

```
A1 Analyze → A2 Score
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 1: Fact check                    │
        │ "Anything wrong in the analysis?"        │
        │ Human corrects one thing → everything     │
        │ downstream recalculates                   │
        └─────┬─────────────────────────────────┘
              ▼
           A3 Positioning
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 2: Positioning confirmation      │
        │ (the most important one)                 │
        │ 3 candidates, human picks 1 or writes own │
        │ Wrong positioning = everything downstream │
        │ is wasted work                            │
        └─────┬─────────────────────────────────┘
              ▼
      A4 Revise Plan + A5 Channel Scouting
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 3: Scope trimming                 │
        │ Revise items checked (P0 checked by       │
        │ default)                                  │
        │ Channel list checked (nothing checked by  │
        │ default, human picks actively)            │
        └─────┬─────────────────────────────────┘
              ▼
           A6 Copywriting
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
           A7 Track → next round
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

## 3. Scoring rubric (A2's fixed standard)

100 points total, every item needs a **cited piece of evidence** (pointing at a specific field
from A1's output) — a score without evidence is invalid.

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

**A1 facts**: the description is well-written (already has keywords + audience); the README
has quickstart / tests / deployment / data sources / project structure / known limitations /
screenshots; there's a no-install demo on Streamlit Cloud.

**A2 initial take**: this project **isn't a bad README**, it's **zero distribution**.
Discoverability is near 0 — this kind of project's natural audience (students applying to PhD
programs) simply doesn't browse GitHub.

**A3 positioning directions**: Candidate 1 is "academic integrity detection tool" (targeting
researchers/journal editors, a small but precise market), Candidate 2 is "advisor red-flag
checker" (targeting applicants, a huge audience, strong pain point, high viral potential).
**Candidate 2 is clearly stronger** — but that's exactly the call Gate 2 should leave to the
human, not the agent.

**A5 channel directions** (audience determines channels): r/gradadmissions, r/PhD,
1point3acres, Zhihu's "how to choose an advisor" threads, academic Twitter, and
awesome-open-science-style lists. **Note that most of these channels aren't in the GitHub
ecosystem at all** — which is exactly why the Channel Scout has to be a real web search, not a
template.

**Conclusion**: CiteScan is a textbook example of "good product, zero distribution" — a great
first dogfooding target.

---

## 5. Phased delivery

### P0 — MVP (build this first)
`repo url → a markdown report`

- A1 + A2 + A3 + A4, run in sequence
- Gate 1 and Gate 2 confirmed via files
- Output: diagnostic report + score + positioning candidates + README rewrite draft
- **Acceptance**: run it against CiteScan once; I look at the report's suggestions myself and
  am willing to act on them

### P1 — Channels and copy
- A5 Channel Scout (**must include URL verification**: every channel found has to actually
  fetch successfully, guarding against hallucination)
- A6 Copywriter, one draft per channel + that channel's rule reminders (e.g. HN doesn't allow
  clickbait titles, each subreddit's own self-promotion rules)
- Gate 3, Gate 4

### P2 — Tracking loop
- A7 Tracker: periodically pull `/traffic/views`, `/traffic/clones`,
  `/traffic/popular/referrers`
- Channel attribution: align publish timestamps against referrer spikes
- Weekly report: which channels worked → feeds back into A5 for the next round

### P3 — (optional) Web UI
Only after the CLI has proven its value. Don't build a UI up front.

---

## 6. Technical choices

- **Language**: Python 3.11+
- **Agent framework**: Claude Agent SDK, model `claude-sonnet-5` (creative steps like A3
  positioning can try `claude-opus-5`)
- **Data**: GitHub REST API (traffic needs a token with repo push permission), web search
- **State**: the filesystem is the database — each run gets its own directory, every
  intermediate artifact lands as md/json. **Readable, hand-editable, diffable — a natural fit
  for HITL**
- **Not introduced**: vector databases, message queues, any orchestration platform. All
  over-engineering at the MVP stage.

```
runs/<repo>/<timestamp>/
  ├── analysis.json       A1
  ├── score.json          A2
  ├── gate_1.md            🚦 human edits here
  ├── positioning.md      A3
  ├── gate_2.md             🚦 human picks here
  ├── improvements/       A4
  ├── channels.json        A5
  ├── gate_3.md              🚦 human checks boxes here
  ├── drafts/              A6
  └── gate_4.md              🚦 human publishes here
```

---

## 7. Risks

| Risk | Mitigation |
|---|---|
| **Hallucinated channels** (a subreddit / awesome-list that doesn't exist) | Every A5 result must fetch-verify successfully to enter the list; failed verification is dropped outright |
| **Score drift** (the same repo scores very differently run to run) | A2's input is restricted + fixed rubric + mandatory evidence citations; regression-test against a fixed sample repo |
| **Copy that reads the same everywhere** | A separate style guide per channel feeds into A6, instead of one generic prompt |
| **Platform bans** | No automated publishing. Red line. |
| **Too many suggestions to act on** | A4 caps output at 5 P0 items; the rest downgrade to backlog |
| **API rate limits** | GitHub token + cache results to the run directory |

---

## 8. Next steps

1. Build A1 + A2, run against CiteScan, manually check analysis accuracy
2. Calibrate the rubric: run it against 3–5 more known projects (one high-star, one
   mid-range, one cold-start) to confirm the score distribution is sane
3. Wire up A3 + Gate 2, produce CiteScan's positioning candidates
4. Manually run CiteScan through one full promotion cycle and record the process — **that
   record becomes the prompt blueprint for A5/A6**

> Core principle: **do it by hand once before automating it**. An agent built without ever
> having promoted a project by hand will only produce correct-sounding filler.
