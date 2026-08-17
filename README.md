# repo-growth-agent

输入一个 GitHub repo，输出可执行的增长方案：诊断打分、定位、改造清单、投递渠道、分平台文案。发布动作永远由人确认，不做自动发帖。

详见 [Plan_MVP.md](Plan_MVP.md)。

## 快速开始

依赖 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
```

会自动创建 `.venv` 并装好依赖，不需要手动 `pip install` 或激活虚拟环境 —— 用 `uv run <command>` 即可在环境内执行。
