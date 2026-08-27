"""模型调用层：只负责向 DeepSeek（OpenAI 兼容网关）发请求，不含任何 agent 逻辑。"""
from openai import OpenAI

from agent.config import Config


class LLM:
    def __init__(self, cfg: Config):
        self._client = OpenAI(api_key=cfg.api_key, base_url=cfg.base_url)
        self.model = cfg.model

    def chat(self, messages: list[dict], tools: list[dict]):
        """返回 OpenAI 风格的 chat.completions 响应。"""
        return self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
