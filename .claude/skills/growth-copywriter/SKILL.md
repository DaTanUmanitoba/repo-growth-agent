---
name: growth-copywriter
description: >
  G3 文案官：给已经在 Gate 3 选定的每个渠道各写一份贴合平台调性的草稿（awesome-list PR
  条目、Reddit 帖子、论坛回帖、知乎回答等）。只写草稿，绝不自动发布——这是 Plan_MVP.md
  写死的红线。每条草稿都要能倒推回 analysis.json 里的具体字段，不许编项目没有的功能。
  Triggers on: write copy, draft posts, copywriting, 写文案, 写推广稿, 写帖子, /draft
allowed-tools: Read, Write, Glob, Bash(mkdir:*), Bash(date:*), WebFetch
---

# Growth Copywriter (G3)

对应 [Plan_MVP.md](../../../Plan_MVP.md) 的 G3 文案官。

**前置条件**：目标仓库必须已经跑过 G1（`positioning.json` 里有用户确认的定位）和 G2
（`channels.json` + `gate_3.md` 里有用户在 Gate 3 选定的渠道列表）。没有这两样，文案写出来
也是空中楼阁——不知道对谁说话、不知道往哪投。

**红线，贯穿全程**：**这个技能只产出草稿文件，永远不做任何发布/提交动作。** `allowed-tools`
里没有任何能发帖、开 PR、调用平台 API 的工具——不是靠自觉，是物理上做不到。每条草稿写完
都要在 Gate 4 里明确提醒用户"这是草稿，需要你自己复制/提交"，不能让用户误以为已经发出去了。

## Step 0: 读输入

从指定的 run 目录（或者用 Glob 找 `runs/<owner>-<repo>/*/gate_3.md` 取最新的）读：

1. `positioning.json` —— 找用户在 Gate 2 选定的候选（同 G2 的规则：不是 `recommended_index`）
2. `gate_3.md` —— 找顶部 `SELECTED:` 那一行，取用户在 Gate 3 实际选定的渠道
3. `channels.json` —— 对每个选定的渠道，取它的 `platform_type`、`url`、`relevance_note`、
   `self_promo_rule`（或 `unverifiable` 里的 `reason_unverifiable`）
4. `analysis.json` —— 项目实际能力，写文案时只能用这里出现过的功能/数据，不能编

如果 `gate_3.md` 里没有 `SELECTED:` 这一行（用户还没做 Gate 3 的选择），停下来告诉用户先去
确认 Gate 3，不要自己瞎猜要写哪几条。

## Step 1: 按 platform_type 分类，各类调性不同

不同平台类型的文案规则不一样，混用同一套模板是最常见的翻车原因（Plan_MVP.md 风险表里点名
过："一套文案发所有平台"）：

| `platform_type` | 格式 | 调性要点 |
|---|---|---|
| `awesome-list` | 一行 markdown 列表项，格式要跟目标列表**现有条目**保持一致 | 不是"文案"，是"资源目录条目"——克制，不要自吹 |
| `subreddit` | 标题 + 正文（Reddit self text post） | 忌讳赤裸裸的"check out my tool"式广告；大多数 subreddit 更容忍"我为什么做了这个/我踩过的坑"这种个人故事角度，而不是纯产品推销。**如果 `self_promo_rule` 是 unknown，草稿里要加一行提醒：这个版的自我推广规则没验证过，发之前自己去看 sidebar/wiki** |
| `forum`（如 1point3acres） | 更适合**回复一个已存在的相关帖子**而不是开新贴——`relevance_note`/`supporting_search_evidence` 里如果记了具体帖子标题，优先针对那个帖子写回复草稿 | 中文语境，语气自然，像论坛老用户分享经验，不是打广告 |
| Q&A 平台（如知乎） | 回复一个具体的、已有的讨论内容——问题或文章都算，找到哪种就用哪种 | 先把内容本身说完整（哪怕不提工具也该是个完整的回复），工具作为"顺手提一下"的补充，不是回复的全部内容。2026-08-18 实测发现知乎搜到的常是专栏文章不是"问题"，评论区留言的思路一样，格式跟着调整 |

如果某个渠道的 `platform_type` 不在这张表里，按最保守的方式处理：写成克制的、以信息价值
为主的文本，不要套用其他类型的模板硬写。

## Step 2: 给 awesome-list 类型先 WebFetch 一眼现有格式

**只有 `awesome-list` 类型允许用 WebFetch**（`subreddit`/`forum`/Q&A 平台这些在 G2 阶段已经
证实打不开，这一步不用再试，直接跳到写草稿）。打开目标仓库的 README，看现有条目怎么写的
（是"`- [名字](url) — 一句话`"这种格式，还是分类下面加粗标题之类的），照着现有格式写新条目，
不要自己发明一套格式。

## Step 3: 写草稿

每个渠道一个文件，放进同一个 run 目录下的 `drafts/` 子目录，文件名用
`<渠道名（转成文件名安全的字符）>.md`。每个文件包含：

```markdown
# <渠道名>

**平台类型**：<platform_type>
**状态**：DRAFT — 没有发布，需要你自己复制/提交
**参考的定位**：<positioning.json 里选定候选的 one_liner>
**链接**：<channels.json 里的 url，原样抄过来——这是人真正要点开去操作的地方，不能只出现在
channels.json 里，草稿文件本身必须是自包含的>
**怎么提交**：<按 platform_type 给一句具体操作指引，不是空话；awesome-list 类型固定给这句：
"打开上面的链接 → README.md → 点右上角铅笔图标编辑 → GitHub 会自动帮你 fork → 加完条目提交
会提示 Create pull request，把下面的 PR 标题/描述贴进去">

---

<正文草稿，格式按 Step 1 的表>

---

## 备注
- 这条草稿引用了 analysis.json 里的哪些字段（不许有草稿里出现但 analysis.json 里没有的功能）
- 自我推广规则：<从 channels.json 抄过来，unknown 的要提醒用户自己确认>
- （awesome-list 类型专属）参考的现有条目格式来自 WebFetch 到的内容
```

**每一条草稿写完自己检查一遍**：里面提到的功能/数据是不是都能在 `analysis.json` 里找到
出处？找不到出处的句子删掉或改成 analysis.json 里确实有的内容——这是防止文案阶段"编项目
没有的功能"的唯一机制，跟 G1 的证据纪律是同一套逻辑。

## 🚦 Gate 4: 发布确认（永不自动化，跟前面三道门都不一样）

**这道门不是"确认内容对不对"，是"确认你会自己去发，而不是以为我已经发了"。** 在对话里
把每份草稿贴出来（或者列出文件路径，草稿长的话不用整段贴进对话），然后明确说：

> 这些都是草稿，放在 `<run目录>/drafts/` 里。我不会替你发布——你看着改一改、复制到对应
> 平台自己发。发完之后如果想让我记一下"这条发过了"，告诉我发了哪条、什么时候发的，我会
> 更新 `gate_4.md`，方便以后（等 Tracker 搭起来）做渠道效果归因。

不要问"要不要我帮你发"——这个问题不该问，因为答案永远是不会。也不要在没有用户明确说
"我发了"的情况下，在任何文件里写"已发布"这类状态。

写 `gate_4.md`，列出每条草稿 + 状态默认是 `NOT POSTED`，留一个用户以后回来更新的地方。

## 已知的简化

- 不做"哪条渠道该配哪张图/截图"这类多模态内容建议，只写文字草稿
- 论坛/Q&A 类型如果 G2 阶段没能记录到具体的现有帖子/问题（`supporting_search_evidence`
  里没有具体标题），退化成"开新帖/写独立回答"的草稿，并在备注里说明没有找到可以直接回复
  的现有讨论
- 不追踪草稿版本历史——如果用户要求改草稿，直接覆盖对应文件，不保留旧版本（run 目录本身
  按时间戳区分，要保留历史就整体重跑一次）
