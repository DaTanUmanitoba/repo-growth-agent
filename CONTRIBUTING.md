# Contributing

Small personal project, but happy to take issues and PRs.

## Setup

```bash
uv sync
```

## Running tests

```bash
uv run pytest
```

## Project layout

See the "Project structure" section in [README.md](README.md) for what lives where.
[Plan_MVP.md](Plan_MVP.md) has the architecture and design rationale; `doc/*-build-log.md`
has the specific decisions and trade-offs behind each piece (G1/G2/G3/P2).

## Making a change

- `tools/*.py` are plain scripts — add tests alongside any behavior change (`tests/`), and
  make sure `uv run pytest` passes before opening a PR.
- `.claude/skills/*/SKILL.md` are the actual instructions Claude Code follows — treat wording
  changes there as seriously as code changes, since imprecise wording changes behavior. If you
  change one, say what you tested it against in the PR description.
- Opening an issue first for anything non-trivial is appreciated, so we can align on approach
  before you put time into a PR.
