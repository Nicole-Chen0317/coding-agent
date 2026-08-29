"""对话历史与上下文管理：维护消息列表，token 滑窗截断时固定保留 system 首条。"""
from agent.system_prompt import GENERATOR_PROMPT


class ContextManager:
    """持有对话消息，负责 token 滑窗截断。

    不变量：self.messages[0] 永远是 system 消息，prune 永远不会删除它。
    """

    def __init__(self, system_prompt: str | None = None):
        # system 提示固定放在最头部（index 0），禁止被截断丢弃；
        # 不同角色注入不同提示（GENERATOR_PROMPT / CRITIC_PROMPT），默认生成侧。
        prompt = system_prompt if system_prompt is not None else GENERATOR_PROMPT
        self.messages: list[dict] = [
            {"role": "system", "content": prompt}
        ]

    def append_user(self, content: str) -> None:
        self.messages.append({"role": "user", "content": content})

    def append_assistant(self, content: str) -> None:
        self.messages.append({"role": "assistant", "content": content})

    def append_tool(self, tool_call_id: str, content: str) -> None:
        self.messages.append(
            {"role": "tool", "tool_call_id": tool_call_id, "content": content}
        )

    def get_messages(self) -> list[dict]:
        return self.messages

    def prune(self, token_budget: int) -> None:
        """token 滑窗截断：只裁剪 user/assistant，保留 index 0 的 system 消息。

        从最新往旧累加，凑出一段不超过预算的连续尾部；system 永远保留，不参与裁剪。
        """
        system = self.messages[0]
        tail = self.messages[1:]

        kept_reversed: list[dict] = []
        remaining = token_budget - self._estimate(system)
        for msg in reversed(tail):
            cost = self._estimate(msg)
            if cost > remaining:
                break
            remaining -= cost
            kept_reversed.append(msg)
        kept_reversed.reverse()

        self.messages = [system] + kept_reversed

    @staticmethod
    def _estimate(msg: dict) -> int:
        """粗略 token 估算：中文约 1 字 1 token，这里按字符数/4 做保守估计。

        tool_calls 的参数不落在 content 字段，单独累计，避免滑窗低估。
        """
        n = len(str(msg.get("content", "")))
        for tc in msg.get("tool_calls", []):
            n += len(str(tc.get("function", {}).get("arguments", "")))
        return max(1, n // 4)
