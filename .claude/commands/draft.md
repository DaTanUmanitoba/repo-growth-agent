---
description: Run the G3 copywriter — write a platform-matched draft for each channel selected in Gate 3, drafts only, never published
---

For `$ARGUMENTS` (a run directory path, or an `owner/repo` — given a repo name, use Glob to
find its most recent run directory), execute the full workflow written in
`.claude/skills/growth-copywriter/SKILL.md`: Step 0 read positioning + channels → Step 1
classify by `platform_type` → Step 2 (awesome-list only) WebFetch the existing format →
Step 3 write drafts to `drafts/` → Gate 4 (confirm these are drafts, not auto-published).

Enforce the red line strictly: never call any tool that can post, open a PR, or submit
content anywhere — `allowed-tools` doesn't have one, so this is physically impossible. Every
feature/data point that appears in a draft must trace back to `analysis.json`, or it doesn't
get written.
