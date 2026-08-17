# repo-growth-agent

输入一个 GitHub repo，输出可执行的增长方案：诊断打分、定位、改造清单、投递渠道、分平台文案。发布动作永远由人确认，不做自动发帖。

详见 [Plan_MVP.md](Plan_MVP.md)。

## 快速开始

依赖 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
```

会自动创建 `.venv` 并装好依赖，不需要手动 `pip install` 或激活虚拟环境 —— 用 `uv run <command>` 即可在环境内执行。

配置 API key：

```bash
cp .env.example .env
# 编辑 .env，填入 ANTHROPIC_API_KEY（必填）和 GITHUB_TOKEN（可选，没有会被限流到 60 次/小时）
```

## 现状：G1 诊断官

只有 G1（分析 + 打分 + 定位）搭好了，G2（提升计划+渠道）、G3（文案）还没做，见 [Plan_MVP.md](Plan_MVP.md)。

```bash
uv run rga analyze DaTanUmanitoba/CiteScan
# 打印出一个 run 目录，打开里面的 gate_1.md 核对分析和打分是否准确

uv run rga position "runs/DaTanUmanitoba-CiteScan/<timestamp>"
# 打开 gate_2.md，从 3 个定位候选里选一个
```

搭建过程和设计取舍见 [doc/g1-diagnostician-build-log.md](doc/g1-diagnostician-build-log.md)。
