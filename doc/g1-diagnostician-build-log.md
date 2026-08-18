# G1 Diagnostician — Build Process and Reasoning

Records the decisions and trade-offs from building this on 2026-08-17, so future-me doesn't
have to re-guess "why did I write it this way."

## Scope

Only building the **G1 diagnostician** from Plan_MVP.md: the `analyze` command runs step ①
(analysis) + step ② (scoring), producing Gate 1; the `position` command runs step ③
(positioning), producing Gate 2. The G2 strategist and G3 copywriter aren't written yet.

## One: Why call the Messages API directly instead of the Claude Agent SDK

Plan_MVP.md's tech-choices section said "Claude Agent SDK," but when it came to actually
writing the code, it switched to calling the Messages API directly with the official
`anthropic` SDK. Reasoning:

The Agent SDK (the Claude Code kind)'s strength is autonomous looping — give it bash/file
tools and let it decide what to read and when to stop. But G1 needs exactly the opposite:
**step ②'s scoring is not allowed to decide what to read on its own — it may only look at step
①'s output.** That discipline is hard to guarantee with an autonomous agent loop (a model with
tools has the impulse to use them), but it falls out naturally from "directly-controlled Python
functions + one independent Messages API call per step + strict control over what messages
that call can see" — no extra constraints needed.

So:
- **GitHub fact-gathering**: pure Python + httpx, no LLM involved at all (`github_client.py`)
- **steps ①②③**: each an independent `client.messages.create()` call; the previous step's
  output is passed into the next step's prompt via a Python variable, rather than sharing one
  ever-growing conversation
- **Structured output**: uses Anthropic's tool-use trick — convert a pydantic model into a
  tool's `input_schema` (`model_json_schema()`), force `tool_choice` to point at that tool,
  then re-validate `tool_use.input` through pydantic on parse. Far more reliable than "ask the
  model to output JSON, then regex it out."

## Two: How the three-step discipline actually landed in code

| Step | Input | How it's enforced |
|---|---|---|
| step ① analyze | Only `RepoFacts.model_dump_json()` | System prompt explicitly forbids pulling in anything beyond RepoFacts; every field pairs with an `evidence` entry |
| step ② score | Only `AnalysisResult.model_dump_json()` (no RepoFacts, no repo url passed) | Same as above; `evidence_refs` must cite keys from analysis, never a new fact |
| step ③ position | `AnalysisResult` + `ScoreResult`, plus a `web_search` tool | Web search allowed to find comparable projects, but all 3 candidates must be grounded in capabilities that actually show up in AnalysisResult |

The three system prompts in `prompts.py` are the entire implementation of this discipline —
there's no code-level "filter" checking whether the model actually avoided inventing things,
it's pure prompt engineering. If it turns out later that the model routinely works around this
constraint (e.g. starts imagining things not in RepoFacts while scoring), a validation layer
can be added then — not over-engineered up front.

## Three: step ③'s web access + forced structured output, done in two phases

Anthropic's `web_search` is a server-side tool: within one `messages.create()` call, the model
can search repeatedly (per the docs: "This process can repeat multiple times throughout a
single request") before finally responding. But `tool_choice` can only force "the first tool
call must be X" — there's no way to express "use web_search freely first, then must call
emit_positioning at the end."

So `diagnostician.step3_position()` is split into two phases:
1. **Research phase**: `tool_choice="auto"`, `tools=[web_search, emit_positioning]`, the model
   decides for itself whether to search and whether to call emit_positioning once it's done.
   This is enough in most cases.
2. **Fallback phase**: if the first round only produced a text summary without calling
   emit_positioning, append a user message saying "research phase is over, now call
   emit_positioning," this time forcing `tool_choice` to point at it directly.

A known edge case (confirmed by checking the latest Anthropic docs, not specially handled in
code): if the model issues web_search and emit_positioning in the same batch of parallel tool
calls, the API returns `stop_reason: "tool_use"` without running the search first, and expects
the client tool's (emit_positioning's) result to be sent back before it will actually run the
search. This should be rare given the prompt design (the system prompt explicitly says
"search first, only call emit_positioning once you've judged the information sufficient") —
if it does happen, it'll error directly at `_find_tool_use` rather than silently producing a
wrong result. Deferred until real test cases accumulate.

`web_search_20250305` (the basic version) was confirmed current as of 2026-08-17 — good
enough, no need for the newer `web_search_20260209`/`20260318` (dynamic filtering,
response_inclusion controls) — those are for saving tokens, not needed at MVP-scale traffic.

## Four: trade-offs in GitHub fact-gathering (`github_client.py`)

Pure REST API, no repo cloning — trades away full code structure visibility (only the root
directory's file/folder listing is visible) in exchange for "no disk/git dependency, a handful
of HTTP calls and you're done." That's enough for the MVP's "first-impression
persuasiveness/onboarding cost/discoverability" scoring dimensions (all judged from README +
metadata), but if a finer-grained contribution-friendliness signal like "code structure
clarity" is ever needed, this would probably need upgrading to actually pull some file
contents.

Other explicit simplifications, all flagged in code comments:
- README truncated past 6000 characters, flagged with `readme_truncated` so the model knows
  it isn't looking at the full text
- 90-day commit count uses the `since` param with `per_page=100`; if it happens to hit the
  100-item cap, flagged with `commits_last_90d_is_floor=True` (meaning "at least 100," not an
  exact count) — no pagination was added to get the exact figure, since for scoring purposes
  the coarse-grained "is activity maxed out" signal is already sufficient
- No issue-response-time analysis (one item under Plan_MVP.md's "Credibility" dimension) —
  this would need several more API calls and more complex logic, skipped for MVP; the rubric
  lets the model score this off coarse signals like "are there open issues, have they gone
  unanswered for a long time" instead

## Five: gate files don't get "written back"

The top of `gates.py` states clearly: `gate_1.md` / `gate_2.md` are rendered output for humans
to read, they are **never** parsed back into JSON. If a human spots a wrong judgment in step
①, they go edit `analysis.json` or `score.json` directly in that run's directory, then run
`rga position <run_dir>` (which reads the json files directly, without re-invoking the LLM for
scoring).

Considered doing "edit the markdown → diff parsing → write back to JSON," and dropped it:
turning freeform markdown text into structured data is itself a sub-problem that needs an LLM
to do reliably — not worth it at the MVP stage, easier to just let a human edit the JSON
directly (it's indented, editing one field isn't hard).

## Six: pitfalls hit along the way

**Windows terminals don't default to UTF-8**: when `argparse`'s `--help` output contains
Chinese text and stdout's encoding is cp1252 (a common default for non-Chinese-locale
Windows), it crashes outright with `UnicodeEncodeError`. Fixed by calling
`.reconfigure(encoding="utf-8")` on `sys.stdout`/`sys.stderr` at the top of `cli.py:main()`.
Any CLI targeting Windows users that wants to print non-ASCII text hits this — not specific to
this project, but had to be fixed or `--help` wouldn't even run.

## Seven: what got validated by testing, what didn't

Validated (doesn't need `ANTHROPIC_API_KEY`, exercises deterministic code only):
- `parse_repo_ref` handles both `https://github.com/owner/repo` and `owner/repo`
- `GitHubClient.fetch_facts` pulled `DaTanUmanitoba/CiteScan` for real, and the results matched
  expectations: `topics: []` (confirmed the earlier "discoverability near 0" judgment),
  `has_contributing/has_changelog/has_ci_workflows` were all `False`, `has_tests_dir` was
  `True` — consistent with manually looking at this repo
- The pydantic-to-tool-schema conversion (`_tool_def`) produces correctly-structured JSON
  Schema
- `gates.render_gate1` / `render_gate2` ran end to end on constructed fake data, markdown
  formatting looked right
- `rga --help` / `rga analyze --help` / `rga position --help` print Chinese output correctly
  after the encoding fix

**Not validated** (no `ANTHROPIC_API_KEY` configured in this environment):
- Whether the three real LLM calls in steps ①②③ actually work, whether forced tool_choice
  reliably produces valid JSON, whether the web_search two-phase fallback logic actually
  triggers as designed
- The full `rga analyze` → edit → `rga position` end-to-end flow

## Eight: next steps to validate

First thing once a key is available: `cp .env.example .env`, fill in `ANTHROPIC_API_KEY`
(`GITHUB_TOKEN` is optional, without it the GitHub API is rate-limited to 60/hour, which is
enough for a few test runs), then:

```bash
uv run rga analyze DaTanUmanitoba/CiteScan
# open the printed gate_1.md and check it
uv run rga position "<the run directory printed by the previous step>"
# open gate_2.md and pick a positioning
```

If the scoring/positioning results look obviously off, it's most likely imprecise wording in
the prompts — go adjust `prompts.py`, no need to touch `diagnostician.py`'s orchestration
logic.

Once that's run, go back to Plan_MVP.md section 8: run it against 3–5 known projects (one
high-star, one mid-range, one cold-start) to validate whether the score distribution is
reasonable — this genuinely requires a few real LLM calls to judge, can't be pre-answered in a
document.

> **Everything below this line is stale, see section nine.** The `rga analyze` / `rga
> position` / `prompts.py` setup above is v1's output (the Python version that called the
> Messages API directly) — that code has been deleted and replaced with Claude Code skills.
> This section stays because the validation methodology in it (calibrate the rubric against
> known projects, watch for score drift) still holds under v2 — only how you execute it
> changed: no more typing commands, just say "analyze xxx" directly in Claude Code.

---

## Nine: major architecture change — from Python + API key to a Claude Code skill (2026-08-17, same day)

Right after finishing and validating the first version, the user mentioned that another one of
their projects, `ai-job-search`, runs its agent off a Claude Pro/Max subscription, and asked
whether G1 could be hooked up to subscription usage instead of paying for tokens separately.

### Checking the facts: subscription usage can't plug into the `anthropic` package

First confirmed a factual question: can Claude.ai's Pro/Max subscription usage be fed to the
standard `anthropic` Python SDK (i.e. the one v1 used, `client.messages.create()`)?

The answer is **no**. Subscription usage can only be consumed through two entry points:
claude.ai's web/app, or the **Claude Agent SDK** (the `claude_agent_sdk` package) paired with
a headless OAuth token generated by `claude setup-token`. The standard `anthropic` package
doesn't recognize that token — it only accepts `ANTHROPIC_API_KEY` (metered billing) or the
Console's API-key-style OAuth (also metered). And the Claude Agent SDK provides the entire
Claude Code autonomous-loop harness (built-in bash/file tools) — it's not as simple as
"messages.create() with a different auth method." Actually wiring it up would mean losing v1's
"forced tool_choice for clean JSON" structured-output guarantee — the model would have to spit
out JSON in plain text for parsing instead, a real reliability hit.

### The actual answer: look at how the user's other project does it

Looking at `../ai-job-search` revealed the question itself was pointed the wrong way. That
project **has no API-calling Python/JS code at all** — it's a pure Claude Code project:
`CLAUDE.md` + `.claude/commands/` (slash commands) + `.claude/skills/` + `.claude/agents/`
(subagent definitions). The "agent" is just Claude Code itself running; whether the user is
logged in with a subscription or an API key is completely transparent to the project code.

Comparing it against its `/rank` command (`.claude/commands/rank.md`) showed it aims for
almost exactly the same thing G1 does, just through a different implementation mechanism:

| G1 v1 (Python+API) | ai-job-search's approach |
|---|---|
| `messages.create()` + `tool_choice` forcing structured output | A markdown command file directing Claude Code to do it itself |
| "scoring may only see analysis.json" enforced via Python variable isolation | Enforced via **rules written into the command/skill file** insisting "only cite X" |
| Parallelizable steps use Python threading/multiple API calls | Directly dispatches parallel `general-purpose` subagents via the **Agent tool** |
| Gate files, read back by code after a human edits them | HITL is just **a natural sentence in the conversation**, waits for a reply then continues |
| Needs `ANTHROPIC_API_KEY`, billed per token | Zero extra config, works immediately under whatever account the user is already logged into Claude Code with |

`allowed-tools` (restricting which tools a skill can use, set in its frontmatter) turned out to
be a bonus find too — it's another way "discipline" gets enforced under this architecture: not
Python precisely controlling what each API call can see, but a skill file declaring "this step
may only use these tools," paired with documentation spelling out "this step may only cite
this specific file the previous step produced."

### The decision

Gave the user two options (keep v1, or rebuild as v2), and the user chose to **rebuild it as a
Claude Code skill**. Changes made:

1. Deleted all `anthropic`-SDK-calling code under `src/repo_growth_agent/`
   (`diagnostician.py`, `prompts.py`, `cli.py`, `config.py`, `runstore.py`) — the only reason
   that code existed was "Python code precisely controlling what each LLM call can see," and
   that reason no longer applies under the new architecture
2. Kept `github_client.py`'s fact-gathering logic, moved it to `tools/fetch_repo_facts.py`,
   converted from a pydantic model to a plain dataclass (no longer needs to generate an LLM
   tool schema from it, so that layer of abstraction serves no purpose) — used as a standalone
   script, playing the same role as the bun CLIs in ai-job-search: pure data-fetching, no LLM
   involved
3. Created `.claude/skills/repo-diagnostician/SKILL.md`, rewriting steps ①②③'s discipline
   from "Python system prompt strings" into "execution steps in a skill document," the rubric
   table carried over unchanged
4. Stripped `anthropic`, `python-dotenv`, and the packaging config out of `pyproject.toml` —
   this is now just a plain script directory, not a pip-installable package

### The cost of this trade-off, written down so it isn't forgotten

v1's "forced tool_choice + pydantic validation" was a **code-level hard guarantee**: the JSON
you got back was guaranteed schema-conformant, and every scoring dimension was guaranteed to
cite a field that actually exists. v2 replaced that with "rules written in a skill
document" — a **soft constraint**, relying on Claude Code (i.e. me) to read and follow those
rules carefully, with no validator that errors on violation. This is a deliberately accepted
downgrade, in exchange for zero extra billing and not having to maintain a separate API
integration. If it turns out later that "the analysis step routinely ignores facts.json and
improvises," that'll mean the soft constraint isn't holding up, and a validation layer can be
considered then (e.g. have Claude run a Python script to check the fields after writing the
json) — rather than adding it preemptively now.

v1's code and the earlier sections of this document weren't deleted — if this project is ever
turned into a "doesn't depend on Claude Code, pip-installable, distributable to other people"
tool, that approach is still the right one; come back and reread this record when that day
comes.
