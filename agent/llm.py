"""模型调用层：只负责向 DeepSeek（OpenAI 兼容网关）发请求，不含任何 agent 逻辑。"""
from openai import OpenAI

from agent.config import Config


class LLM:
    def __init__(self, cfg: Config):
        self._client = OpenAI(api_key=cfg.api_key, base_url=cfg.base_url)
        self.model = cfg.model

    def chat(self, messages: list[dict]):
        """纯文本调用，返回 OpenAI 风格的 chat.completions 响应。

        工具由 system 提示用 <<TOOL>> 标记描述，不走原生 tool_calls。
        """
        return self._client.chat.completions.create(
            model=self.model,
            messages=messages,
        )
