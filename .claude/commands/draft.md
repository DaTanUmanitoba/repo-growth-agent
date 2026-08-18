---
description: 跑 G3 文案官——给 Gate 3 选定的每个渠道各写一份贴合平台调性的草稿，只产出草稿，不发布
---

对 `$ARGUMENTS`（一个 run 目录路径，或者一个 `owner/repo`——给 repo 名字就用 Glob 找它最新
一次的 run 目录）执行 `.claude/skills/growth-copywriter/SKILL.md` 里写的完整流程：Step 0
读定位+渠道 → Step 1 按 platform_type 分类 → Step 2（仅 awesome-list）WebFetch 现有格式 →
Step 3 写草稿到 `drafts/` → Gate 4（确认这些是草稿，不自动发布）。

严格执行红线：不调用任何能发帖/开 PR/提交内容的工具——`allowed-tools` 里本来就没有，物理上
做不到。草稿里出现的每个功能/数据点必须能在 `analysis.json` 里找到出处，找不到就不写。
