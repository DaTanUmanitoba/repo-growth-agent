---
description: 跑 G1 诊断官——分析一个 GitHub repo，打分，给出定位候选
---

对 `$ARGUMENTS`（一个 GitHub 仓库，格式 `owner/repo` 或完整 URL）执行
`.claude/skills/repo-diagnostician/SKILL.md` 里写的完整流程：Step 0 抓事实 → Step 1 分析 →
Step 2 打分 → Gate 1（停下等确认）→ Step 3 定位候选 → Gate 2（停下等选定位）。

严格按 SKILL.md 里的步骤顺序和纪律执行，不要跳过任何一步，也不要在 Gate 1 之后不等确认就
接着做 Step 3。
