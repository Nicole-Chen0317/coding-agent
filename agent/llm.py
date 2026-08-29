"""模型调用层：只负责向 DeepSeek（OpenAI 兼容网关）发请求，不含任何 agent 逻辑。"""
from openai import OpenAI

from agent.config import Config

# 原生 tool_calls 的工具 schema：仅 read_file / write_file / run_shell 三个本地工具。
# 工具名与参数和 agent/tools.py 的 ToolExecutor 一一对应。
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取工作目录内的文件，返回带行号的文本内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "工作目录内的相对路径",
                    }
                },
                "required": ["file_path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "把完整字符串内容写入工作目录内的文件（覆盖已有文件）",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "工作目录内的相对路径",
                    },
                    "content": {
                        "type": "string",
                        "description": "文件的完整字符串内容",
                    },
                },
                "required": ["file_path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "在工作目录内执行一条 shell 命令，返回退出码与 stdout/stderr",
            "parameters": {
                "type": "object",
                "properties": {
                    "cmd": {
                        "type": "string",
                        "description": "要执行的命令",
                    }
                },
                "required": ["cmd"],
            },
        },
    },
]


class LLM:
    def __init__(self, cfg: Config):
        self._client = OpenAI(api_key=cfg.api_key, base_url=cfg.base_url)
        self.model = cfg.model

    def chat(self, messages: list[dict], tools: list[dict] | None = None, temperature: float | None = None):
        """调用 DeepSeek（OpenAI 兼容）。tools 非空时走原生 tool_calls，否则纯文本。

        Generator 主循环传 tools；Triage / Critic 不传，保证它们永远无法调用工具。
        temperature 用于 Critic 低温评审；None 表示用服务端默认值。
        """
        kwargs: dict = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
        if temperature is not None:
            kwargs["temperature"] = temperature
        return self._client.chat.completions.create(**kwargs)
