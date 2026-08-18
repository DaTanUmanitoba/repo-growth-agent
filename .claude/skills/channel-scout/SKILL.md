---
name: channel-scout
description: >
  G2 策略官：给已经跑过 G1 诊断、定位已经在 Gate 2 确认过的仓库找真实存在的投递渠道
  （subreddit、论坛、newsletter、awesome-list）。每条渠道必须 WebFetch 验证通过才能进
  清单，验证不通过直接丢弃并记录原因——这是防止幻觉出不存在渠道的唯一机制。
  Triggers on: find channels, channel scouting, scout channels, 渠道搜寻, 找渠道,
  找地方推广, 找投放渠道, /scout
allowed-tools: Read, Write, Glob, Bash(mkdir:*), Bash(date:*), WebSearch, WebFetch
---

# Channel Scout (G2)

对应 [Plan_MVP.md](../../../Plan_MVP.md) 的 G2 策略官。**原计划里 G2 还包含"提升计划"，
但那部分已经在 G1 诊断官的 Step 2.5 里做掉了**（见
[repo-diagnostician/SKILL.md](../repo-diagnostician/SKILL.md)），所以这个技能实际只做
渠道搜寻这一半。

**前置条件**：目标仓库必须已经跑过 G1 诊断官，并且在 Gate 2 确认过定位（`positioning.json`
里要能看出用户选的是哪个候选，不是只有 agent 的推荐）。没有这个前提就没法搜渠道——渠道
是围着"目标受众是谁"转的，定位没定，渠道搜了也是瞎搜。

**核心纪律**：这一步允许联网搜索，但**搜出来的候选不能直接进清单**，必须逐条用 WebFetch
实际打开验证。验证不通过的要写进 `rejected`，不是悄悄丢掉——`rejected` 列表本身就是"纪律
真的被执行了"的证据。

## 触发方式

用户说"帮 xxx 找渠道"、"channel scouting for <repo>"、"/scout <repo 或 run 目录>"，或者在
G1 Gate 2 确认定位之后接着说"找渠道"。

## Step 0: 定位输入

如果用户给的是一个 run 目录路径，直接用。如果只给了 repo 名字，用 Glob 找
`runs/<owner>-<repo>/*/positioning.json`，取时间戳最新的那个目录。

Read 这个目录里的 `positioning.json`：**取用户在 Gate 2 里实际选的候选，不是
`recommended_index`**。如果从对话历史或文件里都看不出用户选的是哪个，直接问用户，不要
凭 `recommended_index` 替用户做主。

也 Read 同目录的 `analysis.json`，了解项目实际能力——避免后面写渠道相关性说明时编造项目
没有的功能。

## Step 1: 搜渠道候选（联网，这一步先不验证）

围绕**选定候选**的 `target_audience` 和 `keywords` 用 WebSearch：
- Reddit 子版（搜关键词 + "best subreddit for"，或关键词 + site:reddit.com）
- 垂直论坛/社区（英文/中文都搜——如果受众信号里有中文社区特征，比如候选定位提到的知乎/
  一亩三分地这类，也要搜中文渠道，不要只搜英文）
- awesome-list（搜"awesome-list" + 关键词）
- newsletter（搜关键词 + newsletter）

一次搜索通常能拿到 10-20 个候选，先都记下来（名字+URL+搜索时看到的简介），不做取舍判断，
全部进 Step 2 逐条验证。

## Step 2: 逐条 WebFetch 验证（不许跳过任何一条）

**每条候选都要实际 WebFetch 打开确认**，看三件事：

1. 链接真实可访问（不是 404、不是已下线、不是域名被抢注）
2. 内容确实匹配这条候选声称的主题（不是搜索关键词凑巧命中一个不相关页面）
3. 有没有自我推广相关的规则（subreddit 的 self-promotion 规则、要求先攒 karma、只能发在
   固定的 weekly thread 这类）——fetch 到什么就记什么，没看到明确规则就写 `"unknown"`，
   不要脑补"应该是这样"

验证通过的和验证失败的都要写进 `channels.json`：

```json
{
  "run_dir": "runs/<owner>-<repo>/<timestamp>",
  "positioning_selected": "候选 2：Advisor Red-Flag Checker",
  "channels": [
    {
      "name": "r/gradadmissions",
      "url": "https://www.reddit.com/r/gradadmissions/",
      "platform_type": "subreddit",
      "relevance_note": "为什么这个渠道匹配选定候选的受众/定位，具体到人群不是泛泛而谈",
      "verified": true,
      "verification_note": "WebFetch 到的内容摘要，说明确实活跃且主题相符",
      "self_promo_rule": "从 fetch 到的规则页/侧边栏摘录；没看到明确规则就填 unknown"
    }
  ],
  "rejected": [
    {"candidate": "搜到但验证没过的名字/URL", "reason": "404 / 内容不符 / 已废弃 / 具体原因"}
  ]
}
```

`rejected` 数组允许为空，但如果 Step 1 搜到的候选一个都没被拒绝，先怀疑自己是不是验证做
得不够严格，而不是直接当作"这次搜索质量特别高"。

## 🚦 Gate 3: 渠道范围裁剪（默认全不选，跟 G1 的门不一样）

**这道门默认状态是"全不选"，不是"默认接受"。** G1 的两道门是"事实/定位对不对，人来확认"，
这道门不一样——渠道要不要投，是用户自己的时间投入和个人形象判断，不是靠"对不对"能回答的
问题，所以不能像 Gate 1/2 那样给个"默认接受，有问题再说"的基调。

在对话里列出所有 `verified: true` 的渠道（名字 + 相关性说明 + 自我推广规则），**顺手写一份
`gate_3.md`** 到同一个 run 目录，也简要提一下 `rejected` 里有几条、为什么被拒（证明验证是
认真做的）。然后问：

> 这些渠道里，你想先投哪几个？告诉我编号——我接下来只会针对你选的这些渠道做事（以后 G3
> 写文案的时候），没选的不会自动进入下一步。

**在用户明确选定之前不要假设"全选"或"全不选"。** 等用户回复后，把选定的渠道记录下来
（比如在 `gate_3.md` 顶部加一行 `SELECTED: r/gradadmissions, r/PhD`），后面 G3（文案，
还没搭）接手时直接读这个。

## 已知的简化

- 这一步只做"存在性 + 相关性"验证，不做"渠道质量/流量打分"——渠道值不值得投，交给用户
  自己判断，不越俎代庖
- newsletter/邮件列表这类没有公开页面可以 WebFetch 验证的，直接跳过，不列入候选——除非能
  找到公开的介绍页/往期归档页可以验证
- 不做自动发帖，不碰任何账号相关操作——这是 Plan_MVP.md 写死的红线，这个技能的
  `allowed-tools` 里也没有能发帖的工具，物理上做不到
- 一次搜索/验证的渠道数量没有硬性上限，但如果验证通过的超过 10 条，Gate 3 展示时按相关性
  排序，不要堆一个未排序的长列表让用户自己挑
