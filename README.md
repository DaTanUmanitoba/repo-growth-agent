# repo-growth-agent

输入一个 GitHub repo，输出可执行的增长方案：诊断打分、定位、改造清单、投递渠道、分平台文案。发布动作永远由人确认，不做自动发帖。

详见 [Plan_MVP.md](Plan_MVP.md)。

## 快速开始

依赖 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
```

会自动创建 `.venv` 并装好依赖，不需要手动 `pip install` 或激活虚拟环境。

GitHub token 可选（`export GITHUB_TOKEN=...`），没有会被限流到 60 次/小时。

## 现状：G1 诊断官 + G2 渠道搜寻

G1（分析 + 打分 + 改造清单 + 定位）和 G2（渠道搜寻）搭好了，G3（文案）还没做，见
[Plan_MVP.md](Plan_MVP.md)。

**跑在 Claude Code 里，不是独立 Python 程序** —— 用你自己的 Claude 账户（Pro/Max 订阅或 API
key 都行），不需要单独配 `ANTHROPIC_API_KEY`。在这个仓库目录下打开 Claude Code，说：

```
分析一下 DaTanUmanitoba/CiteScan
```

或者 `/diagnose DaTanUmanitoba/CiteScan`。它会拉 GitHub 事实、分析、打分（带逐项 checklist），
给出改造清单，在对话里停下来等你确认（Gate 1）；确认后生成 3 个定位候选给你选（Gate 2）。

定位确认之后，说"帮它找渠道"或者 `/scout DaTanUmanitoba/CiteScan`，会围绕选定的定位联网搜
subreddit/论坛/awesome-list，**每条渠道都实际打开验证过**才会进清单，验证失败的会记录原因
而不是悄悄丢掉。列完之后停下来等你勾选要投哪几个（Gate 3，默认全不选）。

`tools/fetch_repo_facts.py` 是唯一的独立脚本 —— 纯拉数据，不过 LLM，可以单独跑着看：

```bash
uv run python tools/fetch_repo_facts.py DaTanUmanitoba/CiteScan
```

搭建过程、两版架构的取舍见 [doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md)。
