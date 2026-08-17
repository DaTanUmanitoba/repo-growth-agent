# G1 诊断官 — 搭建过程与思路

记录 2026-08-17 这次搭建的决策和取舍，方便以后回来看不用重新猜"当时为什么这么写"。

## 目标范围

只搭 Plan_MVP.md 里的 **G1 诊断官**：`analyze` 命令跑完 step①(分析)+step②(打分)，产出 Gate 1；
`position` 命令跑 step③(定位)，产出 Gate 2。G2 策略官、G3 文案官还没写。

## 一、为什么直接调 Messages API，而不是 Claude Agent SDK

Plan_MVP.md 技术选型那节写的是"Claude Agent SDK"，实际写代码时改成了直接用 `anthropic` 官方 SDK
调 Messages API。原因：

Agent SDK（Claude Code 那套）的强项是自主循环 —— 给它 bash/文件工具，让它自己决定读什么、什么时候
停。但 G1 恰恰需要相反的东西：**step②打分不许自己决定读什么，只准看 step①的输出**。这条纪律用
自主 agent 循环很难保证（模型有工具就有冲动去用），但用"直接控制的 Python 函数 + 每步单独一次
Messages API 调用 + 严格控制这次调用能看到什么 messages"就是自然结果，不需要额外约束。

所以：
- **GitHub 事实抓取**：纯 Python + httpx，完全不过 LLM（`github_client.py`）
- **step①②③**：各自独立一次 `client.messages.create()` 调用，上一步的输出通过 Python 变量传给
  下一步的 prompt，而不是共享一个越滚越长的 conversation
- **结构化输出**：用 Anthropic 的 tool-use 技巧 —— 把 pydantic 模型转成 tool 的
  `input_schema`（`model_json_schema()`），`tool_choice` 强制指向那个 tool，解析
  `tool_use.input` 时再过一遍 pydantic 校验。比"让模型输出 JSON 然后正则提取"可靠得多。

## 二、三步纪律具体怎么落的代码

| 步骤 | 输入 | 强制方式 |
|---|---|---|
| step① 分析 | 只有 `RepoFacts.model_dump_json()` | system prompt 明确禁止引入 RepoFacts 之外的信息；每个字段配一条 `evidence` |
| step② 打分 | 只有 `AnalysisResult.model_dump_json()`（不传 RepoFacts，不传 repo url） | 同上；`evidence_refs` 必须引用 analysis 里的 key，不能是新事实 |
| step③ 定位 | `AnalysisResult` + `ScoreResult`，外加 `web_search` 工具 | 允许联网找同类项目，但 3 个候选必须扎根于 AnalysisResult 里体现的能力 |

`prompts.py` 里三条 system prompt 就是这条纪律的全部实现 —— 没有代码层面的"过滤器"去检查模型
是不是真的没编，这是纯 prompt 工程。如果以后发现模型经常绕过这条限制（比如打分时开始脑补
RepoFacts 里没有的东西），再考虑加验证层，现在先不过度设计。

## 三、step③ 联网 + 强制结构化输出，两阶段实现

Anthropic 的 `web_search` 是 server-side 工具：一次 `messages.create()` 调用内，模型可以反复搜索
（文档原话："This process can repeat multiple times throughout a single request"），最后再回复。
但 `tool_choice` 只能强制"第一步必须调用哪个 tool"，没法表达"先自由用 web_search，最后必须调用
emit_positioning"。

所以 `diagnostician.step3_position()` 分两段：
1. **研究阶段**：`tool_choice="auto"`，`tools=[web_search, emit_positioning]`，模型自己决定搜不搜、
   搜完是否直接调用 emit_positioning。多数情况下这一步就够了。
2. **兜底阶段**：如果第一轮模型只是输出了文字总结、没调用 emit_positioning，追加一条 user 消息
   "研究阶段结束，现在调用 emit_positioning"，这次把 `tool_choice` 强制指向它。

已知边界情况（查了 Anthropic 最新文档确认，没有在代码里特殊处理）：如果模型在同一批 parallel tool
calls 里同时发起 web_search 和 emit_positioning，API 会先返回 `stop_reason: "tool_use"` 而不执行
搜索，要求你先把 client tool（emit_positioning）的结果送回去，API 才会真正跑搜索。这种情况在我们
的 prompt 设计下应该很少见（system prompt 里明确说"先搜索，判断信息够了再调用 emit_positioning"），
真出现了会在 `_find_tool_use` 处直接报错，不会静默出错的结果。留到实测积累到case后再处理。

`web_search_20250305`（basic 版本）是 2026-08-17 查证过的当前有效值，够用，没上更新的
`web_search_20260209`/`20260318`（动态过滤、response_inclusion 控制）—— 这些是省 token 用的，
MVP 阶段流量小，不需要。

## 四、GitHub 事实抓取的取舍（`github_client.py`）

纯 REST API，不 clone 仓库 —— 换取"不需要磁盘/git 依赖，几次 HTTP 调用就出结果"。代价是拿不到
完整代码结构，只能看 repo 根目录列出的文件/文件夹名。对 MVP 的"首屏说服力/上手成本/可发现性"这几
个打分维度来说足够（都是靠 README + 元数据判断的），但如果以后要判断"代码结构清晰度"这类更细的
贡献友好度指标，可能得升级成实际拉取部分文件内容。

其他明确的简化，都在代码注释里标了：
- README 超过 6000 字截断，标 `readme_truncated`，模型会知道自己看到的不是全文
- 90 天内 commit 数用 `since` 参数配合 `per_page=100`，如果刚好碰到 100 条上限，标
  `commits_last_90d_is_floor=True`（意思是"至少 100 条"，不是精确值）—— 没有做翻页拿精确值，
  对打分来说"活跃度是否触顶"这个粗粒度信息已经够用
- 没做 issue 响应时间分析（Plan_MVP.md 提到的"可信度"维度里的一项）——这个需要额外几次 API 调用
  且逻辑更复杂，MVP 先跳过，rubric 里这一项让模型基于"有没有开 issue、issue 是否长期不理"这类
  粗粒度信号打分即可

## 五、Gate 文件不做"回写"

`gates.py` 顶部写清楚了：`gate_1.md` / `gate_2.md` 是给人看的渲染结果，**不会**被解析回 JSON。
如果人发现 step①的判断错了，直接去改这次 run 目录下的 `analysis.json` 或 `score.json`，然后跑
`rga position <run_dir>`（它直接读 json 文件，不会重新调用 LLM 打分）。

考虑过做"编辑 markdown → 解析差异 → 写回 JSON"，放弃了：markdown 自由文本转结构化数据本身就是一
个需要 LLM 才能可靠做的子问题，MVP 阶段不值得，还不如让人直接编 JSON（反正 JSON 是缩进过的，改一
个字段不难）。

## 六、踩到的坑

**Windows 终端默认编码不是 UTF-8**：`argparse` 的 `--help` 输出中文时，如果 stdout 编码是
cp1252（Windows 非中文 locale 的常见默认值），会直接 `UnicodeEncodeError` 崩溃。修法是在
`cli.py:main()` 开头对 `sys.stdout`/`sys.stderr` 调 `.reconfigure(encoding="utf-8")`。这是所有
面向 Windows 用户、又想输出中文的 CLI 都会踩的坑，不是这个项目特有的，但必须修，否则 `--help`
都跑不起来。

## 七、实测验证了什么，没验证什么

已验证（不需要 ANTHROPIC_API_KEY，跑的是确定性代码）：
- `parse_repo_ref` 能解析 `https://github.com/owner/repo` 和 `owner/repo` 两种写法
- `GitHubClient.fetch_facts` 实拉了 `DaTanUmanitoba/CiteScan`，结果符合预期：`topics: []`（验证
  了之前判断的"可发现性几乎 0 分"）、`has_contributing/has_changelog/has_ci_workflows` 全是
  `False`、`has_tests_dir` 是 `True`，跟手动看这个仓库的印象一致
- pydantic 模型转 tool schema（`_tool_def`）产出的 JSON Schema 结构正确
- `gates.render_gate1` / `render_gate2` 用构造的假数据跑通，Markdown 格式正常
- `rga --help` / `rga analyze --help` / `rga position --help` 在修完编码问题后正常输出中文

**没有验证**（因为这次环境里没有配 `ANTHROPIC_API_KEY`）：
- step①②③ 三次真实 LLM 调用有没有跑通、tool_choice 强制输出是否真的稳定拿到合法 JSON、
  web_search 的两阶段兜底逻辑是否真的按预期触发
- 完整 `rga analyze` → 编辑 → `rga position` 的端到端流程

## 八、下一步验证

拿到 key 后第一件事：`cp .env.example .env`，填 `ANTHROPIC_API_KEY`（`GITHUB_TOKEN` 可选，没有
会被 GitHub API 限到 60 次/小时，够跑几次测试），然后：

```bash
uv run rga analyze DaTanUmanitoba/CiteScan
# 打开打印出的 gate_1.md 核对
uv run rga position "<上一步打印的 run 目录>"
# 打开 gate_2.md 选定位
```

如果打分/定位结果明显离谱，大概率是 prompt 里的措辞不够精确，回 `prompts.py` 调整，不用动
`diagnostician.py` 的编排逻辑。

跑完之后，回 Plan_MVP.md 第 8 节：拿 3–5 个已知项目（一个高 star、一个中等、一个冷启动）验证分数
分布是否合理——这个必须真跑几次真实 LLM 调用才能判断，现在没法在文档里预先给答案。

> **以下命令已经过时，见第九节**。上面这套 `rga analyze` / `rga position` / `prompts.py` 是
> v1（直接调 Messages API 的 Python 版）的产物，代码已经删掉了，改成了 Claude Code 技能。
> 保留这一节是因为里面的验证方法论（拿已知项目校准 rubric、看打分是否漂移）在 v2 下同样成立，
> 只是执行方式变了——不用敲命令了，直接在 Claude Code 里说"分析 xxx"。

---

## 九、架构大改：从 Python + API key 换成 Claude Code 技能（2026-08-17 同一天）

第一版做完、也实测验证过之后，用户提到自己另一个项目 `ai-job-search` 用的是 Claude Pro/Max
订阅账户跑 agent，问能不能把 G1 也接上订阅额度、别单独花 token 钱。

### 查证：订阅额度接不进 `anthropic` 这个包

先确认了一个事实性问题：Claude.ai 的 Pro/Max 订阅额度，能不能喂给标准的 `anthropic` Python
SDK（也就是 v1 用的这个，`client.messages.create()`）？

答案是**不能**。订阅额度只能通过两个入口消费：claude.ai 网页/App，或者 **Claude Agent SDK**
（`claude_agent_sdk` 包）配合 `claude setup-token` 生成的 headless OAuth token。标准的
`anthropic` 包不认这个 token，只认 `ANTHROPIC_API_KEY`（按 token 计费）或 Console 的 API-key
风格 OAuth（同样走计费）。而 Claude Agent SDK 提供的是 Claude Code 那一整套自主循环（内置
bash/文件工具），不是"messages.create() 换个认证方式"那么简单——真要接，v1 里"强制 tool_choice
拿干净 JSON"这套结构化输出保证就没了，得让模型在文本里吐 JSON 再解析，可靠性打折。

### 真正的答案：直接看用户另一个项目怎么做的

查看 `../ai-job-search` 才发现问题问错了方向。那个项目**根本没有调 API 的 Python/JS 代码**——
它是纯 Claude Code 项目：`CLAUDE.md` + `.claude/commands/`（斜杠命令）+ `.claude/skills/` +
`.claude/agents/`（子 agent 定义）。"agent" 就是 Claude Code 本身在跑，用户登录的是订阅还是
API key 对项目代码完全透明。

拿它的 `/rank` 命令（`.claude/commands/rank.md`）对照，发现它跟 G1 的设计目标几乎一样，只是
换了一套实现机制：

| G1 v1（Python+API） | ai-job-search 的做法 |
|---|---|
| `messages.create()` + `tool_choice` 强制结构化输出 | Markdown 命令文件，指挥 Claude Code 自己去做 |
| "打分只准看 analysis.json" 靠 Python 变量隔离输入 | 靠**写在命令/技能文件里的规则**强调"只准引用 XX" |
| 可并行的步骤靠 Python 多线程/多次 API 调用 | 直接用 **Agent 工具**并行派发 `general-purpose` 子 agent |
| Gate 文件等人编辑后靠代码读回继续 | HITL 就是**对话里自然的一句话**，等人回复再继续 |
| 需要 `ANTHROPIC_API_KEY`，按 token 计费 | 零额外配置，用户已经登录 Claude Code 的账户直接生效 |

`allowed-tools`（skill frontmatter 里限定这个技能能用哪些工具）也是个意外收获——它是"纪律"
在这套架构下的另一种落地方式：不是靠 Python 精确控制每次 API 调用能看到什么，而是靠技能文件
声明"这一步只准用这几个工具"，配合文档里写清楚"这一步只准引用上一步产出的哪个文件"。

### 决定

给了用户两个选项（保留 v1，还是重做成 v2），用户选了**重做成 Claude Code 技能**。做了这些改动：

1. 删掉 `src/repo_growth_agent/` 里所有调 `anthropic` SDK 的代码（`diagnostician.py`、
   `prompts.py`、`cli.py`、`config.py`、`runstore.py`）——这套东西存在的唯一理由就是"Python
   代码精确控制每次 LLM 调用能看到什么输入"，换了架构这个理由不成立了
2. `github_client.py` 的事实抓取逻辑保留，搬到 `tools/fetch_repo_facts.py`，从 pydantic 模型
   改成普通 dataclass（不再需要拿它生成 LLM tool schema，pydantic 那层抽象没意义了），当一个
   独立脚本用，跟 ai-job-search 里那些 bun CLI 扮演一样的角色——纯拉数据，不过 LLM
3. 新建 `.claude/skills/repo-diagnostician/SKILL.md`，把 step①②③ 的纪律从"Python system
   prompt 字符串"改写成"技能文档里的执行步骤"，rubric 表格原样保留
4. `pyproject.toml` 去掉 `anthropic`、`python-dotenv`、打包相关配置——现在只是一个普通脚本
   目录，不是要 pip install 的包了

### 这次取舍的代价，写清楚不要忘

v1 的"强制 tool_choice + pydantic 校验"是**代码层面的硬保证**：拿到的 JSON 一定符合 schema，
打分维度一定引用了存在的字段。v2 换成"技能文档里写的规则"，是**软约束**——依赖 Claude Code
（也就是我自己）认真读并遵守这些规则，没有校验器会在违反时报错。这是主动接受的降级，换来的是
零额外计费、不用维护一份独立的 API 集成。如果以后发现"分析步骤经常无视 facts.json 凭空判断"
这类问题，说明软约束不够用了，到时候再考虑要不要加校验层（比如让 Claude 写完 json 后跑一个
Python 脚本校验字段），而不是现在就先加上。

v1 的代码和这份文档前面几节没删——如果以后想把这个项目做成"不依赖 Claude Code、可以 pip
install 分发给别人用的独立工具"，那条路子还是对的，到时候回来翻这份记录就行。
