# 编程智能体 · Coding Agent

> 一个通过与 LLM 交互、自主读写文件、执行命令来完成编程任务的命令行智能体

## ✨ 特色功能

- **完全自研的 agent 闭环** —— 上下文管理、工具执行、循环终止、错误处理全部自行编写，未依赖 LangChain / LlamaIndex / AutoGen 等任何 agent 框架或 SDK。
- **原生 tool_calls 工具调用** —— 通过 OpenAI 兼容的原生 function calling 声明 `read_file` / `write_file` / `run_shell` 三个工具，由外层本地执行并把真实结果（stdout/stderr/退出码）回填给模型。
- **Generator-Critic 双智能体编排** —— Generator 执行 TDD 开发，Critic 以独立上下文评审打分，迭代直到达标或超轮次。
- **Triage 任务分流** —— 任务先经四分类标签（`needs-info` / `ready-for-agent` / `ready-for-human` / `wontfix`）分流：信息不足主动澄清、不可做明确拒绝，只有 `ready-for-agent` 才进入开发。
- **TDD 红-绿-重构** —— 先写测试、再实现、再重构，以 pytest 作为权威验收。
- **安全边界** —— 路径越界拦截；写文件与命令执行默认人工确认（`--auto` 可跳过）。

## 🚀 快速开始

### 环境

- Python 3.10+

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置

复制 `.env.example` 为 `.env`，填入 API Key（凭据不入库）：

```bash
cp .env.example .env
# 编辑 .env：DEEPSEEK_API_KEY=sk-...
```

### 运行

```bash
python main.py                      # 进入交互对话
python main.py --task "任务描述"     # 执行单条任务后退出
python main.py --workdir 目录 --auto # 指定工作目录并自动批准写操作/命令
```

## 🔄 工作流程

1. **Triage 任务分流**（独立上下文）—— 先判定任务分类：`needs-info` 主动澄清（最多 3 轮）、`ready-for-human` / `wontfix` 明确拒绝，均不进入开发。
2. **Generator 执行 TDD**（独立 `gen_ctx`）—— 只有 `ready-for-agent` 才进入红-绿-重构开发，通过原生 `tool_calls` 调用 `read_file` / `write_file` / `run_shell`。
3. **Critic 独立评审**（独立 `critic_ctx`）—— 只评审、打分（0–10），不调用工具；得分 ≥ 8.5 达标，否则把缺陷清单回喂 Generator 进入下一轮，最多迭代 5 轮。

> 工具只注入给 Generator 主循环；Triage / Critic 上下文不传 `tools`，因此物理上无法调用工具。

## 🏗️ 架构

```
coding-agent/
├── main.py                 # CLI 入口（argparse）
├── agent/
│   ├── config.py           # 配置加载（环境变量 / .env）
│   ├── llm.py              # 模型调用层（DeepSeek，OpenAI 兼容）+ 工具 schema
│   ├── context.py          # 上下文管理（token 预算 + 滑窗截断）
│   ├── tools.py            # 本地工具执行（read_file / write_file / run_shell）
│   ├── loop.py             # 主循环（tool_calls → 执行 → 回填 → 再调模型）
│   ├── orchestrator.py     # Generator-Critic + Triage 编排
│   └── system_prompt.py    # Generator / Critic 系统提示
├── tests/                  # 单元测试（无需 API key）
├── conftest.py             # pytest 路径引导
├── requirements.txt
├── .env.example
└── README.md
```

| 模块 | 职责 |
| --- | --- |
| `llm.py` | 模型调用层；定义 `TOOLS` schema，`tools` 非空时走原生 tool_calls |
| `context.py` | 上下文管理与 token 预算；滑窗截断，system 首条永不裁剪 |
| `tools.py` | 本地工具执行；路径越界拦截、写操作人工确认 |
| `loop.py` | 主循环：执行 `tool_calls` → 结果以 `role:"tool"` 回填 → 再调模型 |
| `orchestrator.py` | Generator-Critic 迭代 + Triage 分流 |

## 🧪 测试

```bash
python -m pytest tests/ -q    # 28 passed
```

测试不依赖网络与 API key，覆盖：

- `test_tools.py`：工具落地、路径越界拦截、人工确认
- `test_context.py`：system 保留、滑窗截断、tool 消息
- `test_orchestrator.py`：triage 标签 / critic 分数解析
- `test_loop.py`：用假 LLM 验证原生 tool_calls 主循环（执行、回填、终止）

> 运行测试需要 `pytest`：`pip install pytest`。

## ⚙️ 配置项

所有配置来自环境变量或 `.env`（凭据不入库）：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 必填 | 模型 API Key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | API 网关地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |
| `AGENT_MAX_TURNS` | `30` | 单次 Generator 工具循环轮次上限 |
| `AGENT_MAX_CONTEXT_TOKENS` | `60000` | 上下文 token 预算 |
| `AGENT_TOOL_TIMEOUT` | `120` | 单条命令超时（秒） |
| `AGENT_MAX_CRITIC_ROUNDS` | `5` | Critic 迭代轮次上限 |
| `AGENT_CRITIC_PASS_SCORE` | `8.5` | Critic 达标分数 |
| `AGENT_CRITIC_TEMPERATURE` | `0.0` | Critic 评审温度（低温提高打分稳定性） |

## 📋 技术栈

- **模型**：DeepSeek（`deepseek-chat`），OpenAI 兼容网关（原生 tool_calls）
- **语言**：Python 3.10+
- **依赖**：`openai`（API 客户端）、`python-dotenv`（读取 `.env`）
- **测试**：`pytest`
