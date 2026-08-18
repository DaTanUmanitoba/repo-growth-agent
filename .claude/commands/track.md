---
description: Run the P2 tracker — pull traffic stats and/or generate a report for a repo
---

For `$ARGUMENTS` (an `owner/repo`, optionally followed by `fetch`, `report`, or nothing for
both), run `tools/track_metrics.py`. This is a plain script, not a skill with judgment calls —
just run it and show the output:

- `fetch <owner>/<repo>` pulls today's traffic snapshot into `metrics.db`. Requires
  `GITHUB_TOKEN` to belong to an account with push access to that specific repo — if it fails
  with a 403, tell the user that plainly rather than retrying.
- `report <owner>/<repo>` renders the accumulated traffic + channel-correlation report from
  `metrics.db` and any `posted.json` files under `runs/<owner>-<repo>/*/`.

If `$ARGUMENTS` doesn't specify which subcommand, run `fetch` first, then `report`, and show
both outputs. Don't editorialize on the numbers beyond what the script itself already prints —
it already states plainly where the report is a correlation and not proof.
