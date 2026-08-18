---
description: 跑 G2 策略官——给一个已经定位确认过的仓库找真实存在、fetch 验证过的投递渠道
---

对 `$ARGUMENTS`（一个 run 目录路径，或者一个 `owner/repo`——给 repo 名字就用 Glob 找它最新
一次跑 G1 诊断的 run 目录）执行 `.claude/skills/channel-scout/SKILL.md` 里写的完整流程：
Step 0 读定位 → Step 1 搜候选渠道 → Step 2 逐条 WebFetch 验证 → Gate 3（停下等用户勾选）。

严格按 SKILL.md 里的纪律执行：搜到的候选不能不验证就进清单；验证失败的必须记进
`rejected` 而不是悄悄丢掉；Gate 3 默认全不选，等用户明确告诉你选哪几条。
