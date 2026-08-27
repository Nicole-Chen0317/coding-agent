"""对话历史与上下文管理：维护 OpenAI 格式消息列表，超预算时滑窗截断。"""
from agent.config import Config

SYSTEM_PROMPT = (
    "你是一个编程智能体，在一个软件项目的工作目录里工作，"
    "可以调用工具读写文件、列出目录、运行命令，来完成用户的编程任务。\n"
    "工作准则：\n"
    "1. 动手前先用 list_dir / read_file 了解现状；修改文件前先读它。\n"
    "2. 运行命令前想清楚后果，命令在工作目录下执行。\n"
    "3. 完成用户任务后，用简洁的中文总结你做了什么，之后不要再调用任何工具。"
)


class Context:
    """持有对话消息，负责在超出 token 预算时裁剪，始终保留 system 与最近的对话。"""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def add_assistant(self, content: str | None, tool_calls: list[dict] | None) -> None:
        msg: dict = {"role": "assistant", "content": content or ""}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        self.messages.append(msg)

    def add_tool(self, tool_call_id: str, name: str, result: str) -> None:
        self.messages.append(
            {"role": "tool", "tool_call_id": tool_call_id, "name": name, "content": result}
        )

    def to_openai(self) -> list[dict]:
        """返回裁剪到 token 预算内的消息列表：保留 system，再从最新往旧取。"""
        keep = [self.messages[0]]  # system 永不裁掉
        remaining = self.cfg.max_context_tokens - self._estimate(self.messages[0])
        picked: list[dict] = []
        for msg in reversed(self.messages[1:]):
            cost = self._estimate(msg)
            if cost > remaining:
                break
            remaining -= cost
            picked.append(msg)
        picked.reverse()
        return keep + picked

    @staticmethod
    def _estimate(msg: dict) -> int:
        """粗略 token 估算：中文约 1 字 1 token，这里按字符数/4 做保守估计。"""
        text = str(msg.get("content", ""))
        args = ""
        for tc in msg.get("tool_calls") or []:
            args += str(tc.get("function", {}).get("arguments", ""))
        return max(1, (len(text) + len(args)) // 4)
