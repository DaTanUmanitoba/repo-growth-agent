# Changelog

Format loosely follows [Keep a Changelog](https://keepachangelog.com/). No tagged releases
yet — this is the history of the initial build, in `0.1.0`.

## [0.1.0] — 2026-08-17 to 2026-08-18

Initial build of all four pipeline stages, each validated against a real repo
([CiteScan](https://github.com/DaTanUmanitoba/CiteScan)) before being called done.

### Added

- **G1 diagnostician** (`.claude/skills/repo-diagnostician`) — analyzes a repo, scores it
  against a fixed rubric with a per-item checklist, generates a prioritized revise plan, and
  proposes 3 positioning candidates. Two human-confirmation gates (fact check, positioning
  pick).
- **G2 channel scout** (`.claude/skills/channel-scout`) — finds real distribution channels for
  a confirmed positioning, individually fetch-verifying every candidate. Channels that can't
  be opened due to a tool-level restriction (e.g. Reddit) but have solid search evidence are
  labeled `unverifiable` rather than discarded or falsely marked verified. A third gate,
  defaulting to nothing selected.
- **G3 copywriter** (`.claude/skills/growth-copywriter`) — writes one platform-matched draft
  per selected channel. Never publishes anything — no tool capable of it is even available to
  the skill. A fourth gate confirms drafts only, never auto-posts.
- **P2 tracker** (`tools/track_metrics.py`) — pulls GitHub traffic stats and persists them
  locally (GitHub only retains 14 days), correlates posted-channel dates against traffic
  movement. Explicitly framed as correlation, not proof.
- `tools/fetch_repo_facts.py` — the only GitHub-API-dependent, non-LLM script; deterministic
  fact-gathering that every other stage builds on.
- Slash commands for all four stages: `/diagnose`, `/scout`, `/draft`, `/track`.

### Changed

- Rebuilt from an initial Python + `anthropic` SDK implementation (calling the Messages API
  directly, billed per token) into a Claude Code skill-based architecture that runs on
  whatever account — subscription or API key — the user already has Claude Code logged into.
  See [doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md) for the full
  rationale; the original implementation is preserved in
  [Plan_MVP_v1_backup.md](Plan_MVP_v1_backup.md) as a reference in case a standalone,
  non-Claude-Code-dependent tool is ever needed.
- Translated all project documentation and code comments from Chinese (the language this
  project was originally built in) to English.

### Fixed

- `channel-scout`'s verification logic originally only had two outcomes (verified / rejected),
  which would have discarded Reddit and other tool-blocked-but-real communities as
  hallucinations. Added a third `unverifiable` outcome.
- `track_metrics.py report` originally only saved a file when `--out` was passed explicitly;
  by default it printed to the terminal and saved nothing. Now always saves to
  `reports/<owner>-<repo>/<timestamp>.md` unless redirected elsewhere with `--out`.
