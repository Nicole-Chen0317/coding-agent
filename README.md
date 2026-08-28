# 编程智能体 · Coding Agent

> 南京大学软件工程专业推免项目 —— 个人独立设计实现的本地编程智能体

一个通过与 LLM 交互、自主读写文件、执行命令来完成编程任务的命令行智能体（类似简化的 Claude Code / Codex / OpenCode）。**完全自研**，未使用任何 agent 框架或 SDK，仅调用模型厂商的 OpenAI 兼容 API。

📦 仓库地址：https://github.com/Nicole-Chen0317/coding-agent

## ✨ 特色功能

- **完全自研的 agent 闭环** —— 上下文管理、工具执行、输出解析、循环终止、错误处理全部自行编写，未依赖 LangChain / LlamaIndex / AutoGen 等任何 agent 框架或 SDK。
- **`<<TOOL>>` 文本标记工具协议** —— 模型通过文本标记声明工具调用，外层解析后本地执行，不依赖原生 `tool_calls`。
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
2. **Generator 执行 TDD**（独立 `gen_ctx`）—— 只有 `ready-for-agent` 才进入红-绿-重构开发，通过 `<<TOOL>>` 标记调用 `read_file` / `write_file` / `run_shell`。
3. **Critic 独立评审**（独立 `critic_ctx`）—— 只评审、打分（0–10），不调用工具；得分 ≥ 8.5 达标，否则把缺陷清单回喂 Generator 进入下一轮，最多迭代 5 轮。

## 🏗️ 架构

```
coding-agent/
├── main.py                 # CLI 入口（argparse）
├── agent/
│   ├── config.py           # 配置加载（环境变量 / .env）
│   ├── llm.py              # 模型调用层（DeepSeek，OpenAI 兼容）
│   ├── context.py          # 上下文管理（token 预算 + 滑窗截断）
│   ├── parser.py           # <<TOOL>> 输出解析
│   ├── tools.py            # 本地工具执行（read_file / write_file / run_shell）
│   ├── loop.py             # 主循环（思考—行动—观察）
│   ├── orchestrator.py     # Generator-Critic + Triage 编排
│   └── system_prompt.py    # Generator / Critic 系统提示
├── requirements.txt
├── .env.example
└── README.md
```

| 模块 | 职责 |
| --- | --- |
| `context.py` | 上下文管理与 token 预算；滑窗截断，system 首条永不裁剪 |
| `tools.py` | 本地工具执行；路径越界拦截、写操作人工确认 |
| `parser.py` | 解析模型输出中的 `<<TOOL>>` 标记 |
| `loop.py` | 主循环：解析标记 → 执行 → 回填 → 再调模型 |
| `orchestrator.py` | Generator-Critic 迭代 + Triage 分流 |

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

## 📋 技术栈

- **模型**：DeepSeek（`deepseek-chat`），OpenAI 兼容网关
- **语言**：Python 3.10+
- **依赖**：`openai`（API 客户端）、`python-dotenv`（读取 `.env`）
