"""对话历史与上下文管理：维护消息列表，token 滑窗截断时固定保留 system 首条。"""

SYSTEM_PROMPT = (
    "你是一个编程智能体，在一个软件项目的工作目录里工作，"
    "可以调用工具读写文件、列出目录、运行命令，来完成用户的编程任务。\n"
    "工作准则：\n"
    "1. 动手前先用 list_dir / read_file 了解现状；修改文件前先读它。\n"
    "2. 运行命令前想清楚后果，命令在工作目录下执行。\n"
    "3. 完成用户任务后，用简洁的中文总结你做了什么，之后不要再调用任何工具。"
)


class ContextManager:
    """持有对话消息，负责 token 滑窗截断。

    不变量：self.messages[0] 永远是 system 消息，prune 永远不会删除它。
    """

    def __init__(self):
        # system 提示固定放在最头部（index 0），禁止被截断丢弃
        self.messages: list[dict] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

    def append_user(self, content: str) -> None:
        self.messages.append({"role": "user", "content": content})

    def append_assistant(
        self, content: str | None, tool_calls: list[dict] | None = None
    ) -> None:
        msg: dict = {"role": "assistant", "content": content or ""}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        self.messages.append(msg)

    def append_tool(self, tool_call_id: str, name: str, result: str) -> None:
        self.messages.append(
            {"role": "tool", "tool_call_id": tool_call_id, "name": name, "content": result}
        )

    def get_messages(self) -> list[dict]:
        return self.messages

    def prune(self, token_budget: int) -> None:
        """token 滑窗截断：只裁剪 user/assistant/tool，保留 index 0 的 system 消息。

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

        # 若截断点恰好把某条 assistant 的 tool_calls 与它的 tool 结果拆开，
        # 尾部开头会出现孤立的 tool 消息，丢弃它们，避免 API 收到无主的 tool 结果。
        while kept_reversed and kept_reversed[0].get("role") == "tool":
            kept_reversed.pop(0)

        self.messages = [system] + kept_reversed

    @staticmethod
    def _estimate(msg: dict) -> int:
        """粗略 token 估算：中文约 1 字 1 token，这里按字符数/4 做保守估计。"""
        text = str(msg.get("content", ""))
        args = ""
        for tc in msg.get("tool_calls") or []:
            args += str(tc.get("function", {}).get("arguments", ""))
        return max(1, (len(text) + len(args)) // 4)
