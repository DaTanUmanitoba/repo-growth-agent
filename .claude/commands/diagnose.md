---
description: Run the G1 diagnostician — analyze a GitHub repo, score it, and produce positioning candidates
---

For `$ARGUMENTS` (a GitHub repo, formatted as `owner/repo` or a full URL), execute the full
workflow written in `.claude/skills/repo-diagnostician/SKILL.md`: Step 0 fetch facts → Step 1
analyze → Step 2 score → Gate 1 (stop and wait for confirmation) → Step 3 positioning
candidates → Gate 2 (stop and wait for a positioning pick).

Follow the step order and discipline in SKILL.md strictly — don't skip any step, and don't
proceed to Step 3 after Gate 1 without waiting for confirmation.
