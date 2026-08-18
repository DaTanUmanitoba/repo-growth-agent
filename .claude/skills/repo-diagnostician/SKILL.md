---
name: repo-diagnostician
description: >
  分析一个 GitHub repo：拉取事实、按固定 rubric 打分、生成 3 个定位候选。
  三步各自限定只能看什么输入，靠这份说明里写清楚的规则来保证，不靠拆多个
  agent。Triggers on: diagnose repo, analyze repo, 分析仓库, 诊断仓库,
  仓库打分, repo growth, /diagnose
allowed-tools: Read, Write, Bash(python tools/fetch_repo_facts.py:*), Bash(mkdir:*), Bash(date:*), WebSearch, Glob
---

# Repo Diagnostician (G1)

对应 [Plan_MVP.md](../../../Plan_MVP.md) 的 G1 诊断官。三步：拉事实 → 打分 → 定位候选，
每步用什么输入是**写死在这份文档里的规则**，不是代码层面的硬约束——这是这次从 Python+API
架构迁移过来时接受的取舍，见 [doc/g1-diagnostician-build-log.md](../../../doc/g1-diagnostician-build-log.md)
的迁移记录。

**核心纪律，贯穿全程**：每一步的判断都要能倒推出证据（引用上一步产出里的具体字段或原文片段）。
拿不出证据的判断不许写。宁可写"未提供/无法判断"，不许编。

## 触发方式

用户说"分析一下 xxx 这个仓库"、"diagnose <repo>"、"/diagnose <repo>"，或直接给一个
GitHub URL 让你评估增长潜力。

## Step 0: 建立 run 目录

```bash
mkdir -p "runs/<owner>-<repo>/<timestamp>"
```
timestamp 用 `date -u +%Y%m%dT%H%M%SZ`。然后跑事实抓取（纯脚本，不过 LLM）：

```bash
python tools/fetch_repo_facts.py <owner>/<repo> --out "runs/<owner>-<repo>/<timestamp>/facts.json"
```

如果这一步报错（仓库不存在、限流），把错误原样告诉用户并停下，不要往下猜。

## Step 1: 分析（只看 facts.json）

Read 刚才写的 `facts.json`。**这一步只准引用这个文件里的字段，不准用 WebFetch/WebSearch
去看仓库实际代码或网页，不准凭经验脑补"这类项目通常……"**。判断不出来的字段如实填
`null` / `"未提供"`。

写 `analysis.json`，结构：

```json
{
  "one_liner_position": "仓库自述的一句话定位，前几行没有就是 null",
  "has_demo_visual": true,
  "has_live_demo": true,
  "quickstart_command_present": true,
  "quickstart_estimated_minutes": 5,
  "dependency_friction": "low | medium | high",
  "topics_quality_note": "对 topics 数量/关键词质量的简短判断",
  "contribution_friendly_note": "CONTRIBUTING/good-first-issue/代码结构清晰度的简短判断",
  "has_license": true,
  "license_spdx": "MIT",
  "has_ci": false,
  "has_tests": true,
  "has_changelog": false,
  "commits_last_90d": 9,
  "commit_activity_note": "90 天内 9 次提交，对应判断：偶尔维护 / 活跃 / 几乎停滞，简短说明",
  "stars": 1,
  "forks": 0,
  "community_note": "对 star/fork 数量级的简短判断——是几乎没有关注度、起步阶段、还是已有一定的社区规模",
  "evidence": {
    "has_demo_visual": "README 里 screenshot.png 那段引用，或 facts.json 具体字段名"
  }
}
```

`has_license`/`license_spdx`/`has_ci`/`has_tests`/`has_changelog`/`commits_last_90d`/`stars`/`forks`
这几项是从 `facts.json` 直接搬过来的客观事实（不是判断），Step 2 打分"可信度"和"社区资产"这两个
维度要用。**这几项漏了 Step 2 就完全没法评估那两个维度，只能按信息不足给低分**——2026-08-17
第一次跑 CiteScan 时就踩过这个坑，schema 里补上了。

`evidence` 里每个字段名对应上面某条判断，value 是原文引用或 `facts.json` 里的字段名。数字/布尔
类的客观字段（`stars`、`has_license` 这类）不强制要求单独写 evidence，本身就是从 facts.json 原样
抄过来的，出处等于字段名。

**仍然覆盖不到的信息**（rubric 提到但 `facts.json` 压根没抓）：issue 响应速度、讨论区活跃度、
外部提及数。这几项 Step 2 打分时如实按信息不足处理，不要因为想凑数据就去联网查——Step 1/2 都
不允许联网，联网调研是 Step 3 的事。

## Step 2: 打分（只看 analysis.json）

**这一步只准引用刚写的 `analysis.json`，不准重新 Read facts.json，不准重新看仓库。**
这是为了让打分可复现——两次跑同一个仓库，分数不该因为"这次多看了一眼代码"而漂移。

固定 rubric，总分 100：

| 维度 | 权重 | 检查项 |
|---|---:|---|
| 首屏说服力 | 25 | 一句话定位是否在前 3 行 / 有无 demo GIF 或截图 / 有无 live demo 链接 / badge 是否克制 |
| 上手成本 | 20 | quickstart 能否 5 分钟跑通 / 是否有免安装入口 / 依赖是否吓人 / 有无 copy-paste 可执行的第一条命令 |
| 可发现性 | 20 | GitHub topics 数量与质量 / description 关键词 / 有无外部文章可被搜索命中 / 有无 awesome-list 收录 |
| 可信度 | 15 | LICENSE / 测试 / CI / 近 90 天提交活跃度 / issue 响应 / 有无 CHANGELOG |
| 贡献友好 | 10 | CONTRIBUTING / good-first-issue / 代码结构清晰度 |
| 社区资产 | 10 | star / fork / 讨论区 / 外部提及数 |

分档：0–40 先别推广，推了也留不住人 ｜ 41–70 改完首屏再推 ｜ 71+ 重点砸渠道

写 `score.json`。每个维度除了总分和 rationale，还要把 rubric 表格里那一行的每一条检查项
拆成 `checklist`——rubric 写了几条检查项，`checklist` 就有几条，一一对应，不能少写：

```json
{
  "dimensions": [
    {
      "name": "首屏说服力", "weight": 25, "score": 18,
      "checklist": [
        {"item": "一句话定位是否在前 3 行", "status": "pass", "note": "description 字段本身就是"},
        {"item": "有无 demo GIF 或截图", "status": "pass", "note": "README 有 screenshot.png"},
        {"item": "有无 live demo 链接", "status": "pass", "note": "..."},
        {"item": "badge 是否克制", "status": "unknown", "note": "analysis.json 没有对应字段"}
      ],
      "rationale": "...",
      "evidence_refs": ["has_demo_visual", "one_liner_position"]
    }
  ],
  "total": 62,
  "tier": "41-70",
  "summary": "一两句话总评"
}
```

`status` 只能是 `pass` / `fail` / `partial` / `unknown`（`unknown` = analysis.json 没有对应
数据，不是"默认及格"也不是"默认不及格"）。每个维度的 `evidence_refs` 必须引用 `analysis.json`
里的字段名，不能是新事实，不能为空。

## Step 2.5: 改造清单（针对低分/fail 项，给可执行的动作）

**这一步只准针对 score.json 里 `checklist` 状态是 `fail` 或 `partial` 的具体条目提建议**，
不许无中生有加动作，也不许对已经 `pass` 的条目瞎建议。**只做这个仓库自己能改的事**（README、
topics、CONTRIBUTING、CHANGELOG、CI workflow 这类）——找渠道、写推广文案不是这一步的事，
G2/G3 还没搭，遇到这类建议直接写进 backlog 并注明"需要 G2 渠道搜寻/G3 文案，暂缓"。

写 `improvements.json`：

```json
{
  "p0": [
    {
      "action": "给仓库加 GitHub topics",
      "why": "可发现性维度里 topics 检查项是 fail，且这是权重最大的信号",
      "target_dimension": "可发现性",
      "effort": "low",
      "how": "在仓库 Settings 页面加 topics，建议：citation-analysis, academic-integrity, ...",
      "expected_impact": "可发现性从 fail 变 pass，这一维度的分应该能明显往上走"
    }
  ],
  "backlog": [
    {"action": "...", "why": "...", "note": "为什么先不做（成本高/影响小/依赖还没搭的能力）"}
  ]
}
```

`p0` **最多 5 条**，按"影响大、成本低"排序，超过 5 条的挪到 `backlog`。每条 `p0` 必须能在
`why` 里指回 `score.json` 里某个具体 `checklist` 条目，不能凭感觉加。

## 🚦 Gate 1: 事实核对 + 改造清单（先停下，等用户确认）

在对话里把这些内容按顺序渲染出来，**顺手也写一份 `gate_1.md`** 到 run 目录留档：

1. 一句话定位、总分/分档
2. **每个维度的完整 checklist**（不是只给分数和一句话总评——rubric 里写了几条检查项，这里
   就要一条条列出 pass/fail/partial/unknown，让人一眼看出这个维度具体是哪几条在扣分）
3. `improvements.json` 的 P0 改造清单（每条带 why + how + 预期影响），backlog 单独列一小节

渲染完之后问：

> 分析、打分、改造清单有没有说错/漏掉的地方？确认没问题的话我接着做定位候选；要改的话
> 直接告诉我改哪，我会更新对应的 json 文件再往下走。

**在用户回应之前不要往下做 Step 3。** 这是真正的人工确认点，不是走个形式。如果用户指出
某个判断错了，直接编辑对应的 json 文件（不用重新跑 Step 1/2 的 LLM 判断，除非用户要求
重新分析），然后继续。

## Step 3: 定位候选（看 analysis.json + score.json，允许联网）

这一步可以用 WebSearch 查同类项目、竞品，帮判断目标受众和差异化是否站得住、是否
too generic。**但 3 个候选必须扎根于 analysis.json 里体现的项目实际能力，不能凭空编一个
仓库没有的功能。**

3 个候选之间要有真实的策略差异（受众不同、切入角度不同），不要 3 个换汤不换药。

写 `positioning.json`：

```json
{
  "candidates": [
    {"one_liner": "...", "target_audience": "...", "keywords": ["..."],
     "differentiation": "...", "rationale": "..."}
  ],
  "recommended_index": 1,
  "recommendation_rationale": "为什么这个最好"
}
```

必须正好 3 个候选。

## 🚦 Gate 2: 定位确认（最关键的一道，同样先停下）

在对话里列出 3 个候选 + 你推荐哪个及理由，写 `gate_2.md` 留档，然后问：

> 选一个候选，或者你自己写一个都行——定位错了，后面渠道和文案全是白做。

等用户选定后再继续（渠道搜寻/文案属于 G2/G3，目前还没搭）。

## 已知的 MVP 简化

- `gate_1.md` / `gate_2.md` 是给人看的存档，不会被解析回 JSON。要改判断就直接编对应的
  `.json` 文件，不用指望编辑 markdown 能生效。
- `tools/fetch_repo_facts.py` 的 README 截断在 6000 字符、90 天 commit 数在 100 条封顶——
  细节见脚本本身的注释。
- 没有做 issue 响应时间分析（可信度维度里的一项），信息不足就在打分时如实反映，不用为了
  凑数据去猜。
