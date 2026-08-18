---
description: Run the G2 strategist — find real, fetch-verified distribution channels for a repo whose positioning is already confirmed
---

For `$ARGUMENTS` (a run directory path, or an `owner/repo` — given a repo name, use Glob to
find its most recent G1 diagnostician run directory), execute the full workflow written in
`.claude/skills/channel-scout/SKILL.md`: Step 0 read positioning → Step 1 search for candidate
channels → Step 2 verify each one via WebFetch → Gate 3 (stop and wait for the user to pick).

Follow the discipline in SKILL.md strictly: candidates can't enter the list without being
verified; failed verifications must be recorded in `rejected`, not quietly dropped; Gate 3
defaults to nothing selected — wait for the user to explicitly say which ones they want.
