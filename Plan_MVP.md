# Repo Growth Agent — MVP 计划

> **一句话定位**：输入一个 GitHub repo，输出一份可执行的增长方案 —— 诊断打分、定位、改造清单、投递渠道、分平台文案 —— 发布动作永远由人来按下确认键。
>
> **不是什么**：不是自动发帖机器人。不自动在 HN / Reddit / X / issue 区发内容。

---

## 0. 为什么要分 Agent（但不要分太细）

这几步的**输入源、评判标准、失败模式**本来就不同：

| 步骤 | 输入源 | 成功标准 | 典型失败 |
|---|---|---|---|
| 仓库分析 | 代码 + Git 历史 + API | 事实准确 | 编造不存在的功能 |
| 打分 | 分析结果 + 固定 rubric | 可复现、可对比 | 打分漂移、每次不一样 |
| 定位 | 分析 + 竞品 + 市场 | 人认可 | 自嗨、too generic |
| 提升计划 | 打分低项 | 可落地、有优先级 | 一口气列 40 条 |
| 渠道搜寻 | 联网搜索 | 渠道真实存在且对口 | 幻觉出不存在的 subreddit |
| 文案 | 定位 + 渠道调性 | 符合平台规则 | 一套文案发所有平台 |
| 数据追踪 | GitHub Traffic API | 归因正确 | 把自然增长算成渠道功劳 |

但**"步骤不同"不等于"每步都要一个独立 Agent"**。MVP 阶段，隔离幻觉靠的是**输出结构 + 工具权限约束**，不一定要靠"另开一个 Agent 身份"。同一个 Agent 内部分几步走、每步限定能读什么、能不能联网，一样能做到"打分不许现编、文案不许跑题"。7 步压缩成 **3 个 LLM Agent**：

- **诊断官（Diagnostician）** = 原 A1 分析 + A2 打分 + A3 定位候选。内部仍是三个顺序步骤，且第二步（打分）被显式限定"只准引用第一步产出的字段，不许重新翻代码" —— 纪律靠 prompt/工作流保留，不靠拆 Agent 保留。
- **策略官（Strategist）** = 原 A4 提升计划 + A5 渠道搜寻。两者都是"基于已确认的定位，规划下一步做什么"，渠道搜寻需要联网 + fetch 校验，提升计划不需要，合在一个 Agent 里按需调用工具即可。
- **文案官（Copywriter）** = 原 A6，不变。

**数据追踪（原 A7）不再算 LLM Agent** —— 定期拉 GitHub API、套模板出周报，是纯脚本活，不需要推理，降级为 P2 阶段的一个 cron 脚本，不占 Agent 数量。

**Orchestrator** 也不是"内容 Agent"，是状态机 + 门控逻辑（谁先跑、门开没开、失败重试），本身不调用 LLM 做创意判断，所以整套系统是 **3 个 LLM Agent + 1 个编排脚本 + 1 个追踪脚本**。

---

## 1. 系统架构

```
                     ┌──────────────┐
                     │ Orchestrator │  状态机 + HITL 门控（非 LLM）
                     └──────┬───────┘
              ┌─────────────┼──────────────┐
              ▼              ▼              ▼
       ┌─────────────┐ ┌───────────┐ ┌────────────┐
       │ Agent 1     │ │ Agent 2   │ │ Agent 3    │
       │ 诊断官      │→│ 策略官    │→│ 文案官     │
       │ 分析→打分   │ │ 提升计划  │ │ 分平台草稿 │
       │ →定位候选   │ │ +渠道搜寻 │ │            │
       └─────────────┘ └───────────┘ └────────────┘
                                             │
                                             ▼
                                      （P2）Tracker 脚本
                                      定期拉数据，非 Agent
```

### Agent 清单

| ID | 名称 | 内部步骤 | 工具 | 输出 |
|---|---|---|---|---|
| **G1** | 诊断官 Diagnostician | ① 拉取仓库事实（README/代码结构/依赖/demo/活跃度）→ ② 按固定 rubric 打分（含逐项 checklist），**只准引用①的字段，不重新读repo** → ②.5 针对 fail/partial 项生成改造清单（P0 ≤5 条 + backlog）→ ③ 生成 3 个定位候选 | GitHub API, file read, web search（仅③用） | `analysis.json` + `score.json` + `improvements.json` + `positioning.json` |
| **G2** | 策略官 Strategist（已搭，见 [.claude/skills/channel-scout](.claude/skills/channel-scout/SKILL.md)） | 搜真实渠道（subreddit/论坛/awesome-list/newsletter）并**逐条尝试 WebFetch 验证**——打得开的进 `channels`，打不开但有扎实搜索证据的进 `unverifiable`（诚实标注，不装作验证过也不当幻觉丢），两者都没有的才进 `rejected` | WebSearch + WebFetch | `channels.json` |
| **G3** | 文案官 Copywriter（已搭，见 [.claude/skills/growth-copywriter](.claude/skills/growth-copywriter/SKILL.md)） | 按每个已选渠道的 `platform_type` 各写一稿（awesome-list 条目/Reddit 帖子/论坛回帖/知乎回答格式各不同），只产出草稿到 `drafts/`，`allowed-tools` 里物理上没有能发布的工具 | file write（仅 awesome-list 类型用 WebFetch 看现有格式） | `drafts/*.md` + `gate_4.md` |
| — | Orchestrator（非 LLM） | 编排、状态持久化、HITL 门控、失败重试——在 v2 架构下这个角色由用户自己 + Claude Code 的对话流程承担，没有单独的代码 | 全部 | 各 run 目录下的文件本身就是状态 |
| — | Tracker 脚本（P2，非 LLM） | 定期拉 star/traffic/referrer，套模板出周报 | GitHub API, cron | `metrics.db` + 周报 |

**关键纪律没丢**：诊断官内部第②步（打分）依然是"锁死输入"的 —— 不联网、不重新读 repo，只吃第①步的结构化输出，保证打分可复现、跨项目可比。合并的是 Agent 身份，不是这条规则。

**G2 范围调整**：原计划 G2 = 提升计划 + 渠道搜寻，实际搭的时候把"提升计划"挪进了 G1 的
Step 2.5——原因是改造清单本来就是"针对打分里的 fail/partial 项给建议"，跟打分同一个数据源，
放在 G1 里一次性给出更省一轮 run，也不用在 G1/G2 之间传递"哪些是低分项"这种信息。G2 现在
专心做渠道搜寻这一件事。

---

## 2. Human-in-the-Loop 门控

四道门不变，只是挂在 3 个 Agent 身上，而不是 7 个：

```
G1 诊断官 · 步骤①②（分析+打分）
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 1：事实核对                    │
        │ "分析里有说错的地方吗？"                │
        │ 人改一处 → 打分重算                    │
        └─────┬─────────────────────────────────┘
              ▼
     G1 诊断官 · 步骤③（定位候选）
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 2：定位确认（最关键的一道）      │
        │ 给 3 个候选定位，人选 1 个或自己写       │
        │ 定位错了，后面所有文案都是废的           │
        └─────┬─────────────────────────────────┘
              ▼
         G2 策略官（渠道搜寻）
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 3：渠道范围裁剪                 │
        │ 渠道清单勾选，默认全不勾，人主动选       │
        │ （跟 Gate 1/2 不同：这道门默认不接受）   │
        └─────┬─────────────────────────────────┘
              ▼
           G3 文案官
              │
        ┌─────▼─────────────────────────────────┐
        │ 🚦 Gate 4：发布确认（永不自动化）        │
        │ 逐条 review → 复制 → 人自己去发         │
        │ 系统只记录"我发了"，不代发              │
        └─────┬─────────────────────────────────┘
              ▼
      （P2）Tracker 脚本 → 下一轮
```

**Gate 4 的红线**：MVP 到 V2 都不做自动发布。原因有三 —— (1) HN/Reddit 反自动化极严，封号风险实打实；(2) 自动化内容对社区是污染，反噬项目口碑；(3) 人在发布前的最后一眼，是幻觉的最后一道过滤网。

**门控实现**：每道门写一个 `gate_N.md` 到工作目录，里面是待确认内容 + 人可直接编辑的字段。人改完文件，orchestrator 读回来继续。CLI 阶段这样最省事，也天然留了审计记录。

---

## 3. 打分 Rubric（G1 步骤②的固定标准）

总分 100，每项必须附**证据引用**（指向步骤①输出的具体字段），不给证据的分数无效。

| 维度 | 权重 | 检查项 |
|---|---:|---|
| **首屏说服力** | 25 | 一句话定位是否在前 3 行 / 有无 demo GIF 或截图 / 有无 live demo 链接 / badge 是否克制 |
| **上手成本** | 20 | quickstart 能否 5 分钟跑通 / 是否有免安装入口 / 依赖是否吓人 / 有无 copy-paste 可执行的第一条命令 |
| **可发现性** | 20 | GitHub topics 数量与质量 / description 关键词 / 有无外部文章可被搜索命中 / 有无 awesome-list 收录 |
| **可信度** | 15 | LICENSE / 测试 / CI / 近 90 天提交活跃度 / issue 响应 / 有无 CHANGELOG |
| **贡献友好** | 10 | CONTRIBUTING / good-first-issue / 代码结构清晰度 |
| **社区资产** | 10 | star / fork / 讨论区 / 外部提及数 |

分档：**0–40 先别推广，推了也留不住人** ｜ **41–70 改完首屏再推** ｜ **71+ 重点砸渠道**

---

## 4. 实例：CiteScan（已实拉验证）

`https://github.com/DaTanUmanitoba/CiteScan` —— Scholar Citation Integrity Detector，Python 3.11 + Streamlit，MIT，1 star。

**G1 步骤① 事实**：description 写得很好（已含关键词 + 受众）；README 有 quickstart / 测试 / 部署 / 数据源 / 项目结构 / 已知限制 / 截图；有 Streamlit Cloud 免安装 demo。

**G1 步骤② 打分初判**：这个项目**不是 README 烂**，而是**分发为零**。可发现性一项接近 0 分 —— 这类项目的天然受众（申请 PhD 的学生）根本不在 GitHub 上闲逛。

**G1 步骤③ 定位方向**：候选一是"学术诚信检测工具"（面向研究者/期刊，市场小但精准），候选二是"选导师避坑器"（面向申请者，人群巨大、痛点极强、传播性高）。**候选二明显更好** —— 但这正是 Gate 2 该让人拍板的，不是 agent 说了算。

**G2 渠道方向**（人群决定渠道）：r/gradadmissions、r/PhD、一亩三分地、知乎"如何选导师"、Twitter 学术圈、以及 awesome-open-science 类列表。**注意这些渠道大多不在 GitHub 生态里** —— 这恰恰说明渠道搜寻必须联网真搜 + fetch 校验，而不是套模板。

**结论**：CiteScan 是"好产品 + 零分发"的典型样本，非常适合当第一个 dogfood 目标。

---

## 5. 分期交付

### P0 — MVP ✅ 已完成
`repo url → 一份 markdown 报告`

- **G1 诊断官** 跑通（分析 → 打分+checklist → 改造清单 → 定位候选，四个内部步骤串行）
- Gate 1、Gate 2 在对话里确认，`gate_N.md` 留档
- 输出：诊断报告 + 逐维度 checklist + 打分 + P0 改造清单（≤5条）+ backlog + 定位候选
- **验收**：拿 CiteScan 实跑了两轮——第一轮打了 51 分，照着改造清单把仓库改完之后重跑，
  涨到 74 分，改造清单里 5 条 P0 建议全部命中对应的 checklist 项。验收通过。

### P1 — 渠道与文案 ✅ 全部搭完
- **G2 策略官（渠道搜寻）已搭**，见 [.claude/skills/channel-scout](.claude/skills/channel-scout/SKILL.md)——
  提升计划那半原计划的范围挪进了 G1（见上面"G2 范围调整"），G2 现在只做渠道搜寻，
  **每条渠道必须逐条尝试 WebFetch 校验**——真打不开还有实证的进 `unverifiable`（诚实标注，
  不当幻觉丢），两者都没有的才 `rejected`，防幻觉
- Gate 3：渠道范围裁剪，默认全不选，人主动挑
- **G3 文案官已搭**，见 [.claude/skills/growth-copywriter](.claude/skills/growth-copywriter/SKILL.md)——
  按每个已选渠道的 `platform_type` 分别写草稿（awesome-list 条目、Reddit 帖子、论坛回帖、
  Q&A 平台回答各一套模板），`allowed-tools` 里没有任何能发布的工具，物理上做不到自动发布
- Gate 4：发布确认，红线是"确认这些是草稿，你自己去发"，不是"内容对不对"——不问"要不要我
  帮你发"，答案永远是不会
- **验收**：拿 CiteScan 实跑——G2 搜到 9 条渠道（4 条 verified 的 awesome-list + 5 条
  unverifiable 的社区，`rejected` 为空），用户全部选定；G3 待验收（下一步）

### P2 — 追踪闭环（脚本，非 Agent）
- Tracker 脚本：定时拉 `/traffic/views`、`/traffic/clones`、`/traffic/popular/referrers`
- 渠道归因：发布时间戳 vs. referrer 峰值对齐
- 周报：哪个渠道有效 → 反馈给下一轮 G2 调整

### P3 —（可选）Web UI
CLI 验证有价值之后再说。别一上来做界面。

---

## 6. 技术选型

**v2（当前）：跑在 Claude Code 里，不是独立 Python 程序**

- **Agent 框架**：`.claude/skills/repo-diagnostician/SKILL.md` + 未来的 G2/G3 skill，由用户自己
  的 Claude Code 会话执行 —— 用 Pro/Max 订阅或 API key 都行，对项目代码透明，不需要单独配
  `ANTHROPIC_API_KEY`。仿照另一个项目 `ai-job-search` 的架构（`.claude/commands` + `.claude/skills`
  + `.claude/agents`，斜杠命令驱动 Claude Code 自己去读文件、跑脚本、联网、写结果）。
- **纪律怎么保**：v1 用 Python 代码 + `tool_choice` 强制结构化输出来保证"每步只看规定的输入"；
  v2 换成**写在 SKILL.md 里的明确规则**（"这一步只准引用 XX，不准 YY"），靠 Claude Code 自己遵守，
  没有代码层面的硬校验。这是接受的取舍：可靠性打了折扣，换来零额外计费 + 不用维护一份单独收费
  的 API 集成。取舍细节见 [doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md)。
- **确定性部分留在 Python**：`tools/fetch_repo_facts.py` —— GitHub API 事实抓取，不过 LLM，Claude
  Code 用 `Bash` 工具调用它，跟 ai-job-search 里那些 CLI 抓取工具的角色一样。
- **数据**：GitHub REST API（`GITHUB_TOKEN` 可选，没有限流到 60/小时）、WebSearch（G1 步骤③定位
  候选阶段允许联网查同类项目）
- **状态**：文件系统即数据库 —— 每次 run 一个目录，所有中间产物落盘为 md/json。**可读、可手改、可
  diff，天然适配 HITL**
- **不引入**：向量库、消息队列、任何 orchestration 平台，也不再需要 `anthropic` SDK 依赖

<details>
<summary>v1（已废弃）：直接调 Messages API 的 Python 版本</summary>

最初搭的是纯 Python 版：`anthropic` 官方 SDK 调 `messages.create()`，每个步骤强制 `tool_choice`
拿结构化 JSON，`ANTHROPIC_API_KEY` 按 token 计费。跑通过、验证过（见 build log），但用户已有
Claude 订阅，为了省几分钱的 token 费单独跑一套 API 集成不划算，于是切到了上面的 v2。v1 的具体
实现和验证记录仍保留在 build log 里，作为"如果以后要做成可分发给别人用的独立工具"时的参考——
v2 的强依赖是用户自己开着 Claude Code，如果目标是"不需要 Claude Code、纯命令行工具"，v1 的路子
还是对的。

</details>

```
runs/<owner>-<repo>/<timestamp>/
  ├── facts.json           Step 0，tools/fetch_repo_facts.py 抓的原始事实
  ├── analysis.json        G1 步骤①
  ├── score.json           G1 步骤②
  ├── gate_1.md            🚦 存档，人在对话里确认/改 json
  ├── positioning.json     G1 步骤③
  ├── gate_2.md            🚦 存档，人在对话里选定位
  ├── improvements/        G2（还没搭）
  ├── channels.json        G2
  ├── drafts/              G3
  └── ...                  Gate 3/4 还没设计，等 G2/G3 落地再定
```

---

## 7. 风险

| 风险 | 应对 |
|---|---|
| **幻觉渠道**（不存在的 subreddit / awesome-list） | G2 每条渠道结果必须 fetch 验证通过才进清单；验证失败直接丢弃 |
| **打分漂移**（同一 repo 两次跑分数差很多） | G1 步骤②输入受限（只吃步骤①产出）+ 固定 rubric + 强制证据引用；回归测试用固定样本 repo 校验 |
| **合并后步骤间"串味"**（打分/文案被同一次上下文里的其他内容带偏） | 步骤边界写进 prompt 结构（明确"以下只允许引用 XX 字段"），产出走独立 schema 校验，而不是靠拆 Agent 隔离 |
| **文案千篇一律** | 每个渠道单独的 style guide 作为 G3 的输入，而不是一个通用 prompt |
| **平台封号** | 不做自动发布。红线。 |
| **建议太多做不完** | G2 强制输出不超过 5 条 P0；其余降级到 backlog |
| **API 限流** | GitHub token + 结果缓存到 run 目录 |

---

## 8. 下一步

1. 搭 **G1 诊断官**（三个内部步骤），用 CiteScan 跑通，人工核对分析准确率、打分是否可复现
2. 校准 rubric：再拿 3–5 个已知项目（一个高 star、一个中等、一个冷启动）验证分数分布合理
3. 跑通 Gate 2，产出 CiteScan 的定位候选，人工选定
4. 手动完成 CiteScan 的一轮推广，把过程记录下来 —— **这份记录就是 G2/G3 的 prompt 蓝本**

> 核心原则：**先手动做一遍，再自动化**。没亲手推过一次项目，写出来的 agent 只会生成正确的废话。
