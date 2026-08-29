"""主循环：模型原生 tool_calls → 本地执行 → 结果回填 → 再调模型，实现终止条件与错误处理。"""
import json
import time

from agent.config import Config
from agent.context import ContextManager
from agent.llm import TOOLS, LLM
from agent.tools import ToolExecutor


class AgentLoop:
    def __init__(self, cfg: Config, ctx: ContextManager, llm: LLM, executor: ToolExecutor):
        self.cfg = cfg
        self.ctx = ctx
        self.llm = llm
        self.executor = executor

    def run(self) -> str:
        """驱动「思考—行动—观察」循环，直到满足终止条件，返回最终回答文本。"""
        for turn in range(1, self.cfg.max_turns + 1):
            msg = self._call_with_retry()

            # 终止条件 1：模型不再调用工具 → 输出最终回答
            if not msg.tool_calls:
                content = msg.content or ""
                self.ctx.append_assistant(content)
                return content

            # 记录 assistant 的 tool_calls 消息，逐个执行工具，结果以 role:"tool" 回填
            self.ctx.messages.append(self._to_message_dict(msg))
            for tc in msg.tool_calls:
                args = self._parse_args(tc.function.arguments)
                result = self.executor.execute(tc.function.name, args)
                print(f"  [工具] {tc.function.name}({json.dumps(args, ensure_ascii=False)[:80]})")
                self.ctx.append_tool(tc.id, result)

        # 终止条件 2：超过最大轮次，强制停止，避免死循环
        return f"（已达最大轮次 {self.cfg.max_turns}，任务可能未完成，请继续下指令）"

    @staticmethod
    def _to_message_dict(msg) -> dict:
        """把 API 返回的 message 转成可回填上下文的 dict（含 tool_calls）。"""
        return {
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in msg.tool_calls
            ],
        }

    @staticmethod
    def _parse_args(arguments: str) -> dict:
        """把 tool_call 的 arguments（JSON 字符串）解析成 dict，非法时退化为空。"""
        try:
            args = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        return args if isinstance(args, dict) else {}

    def _call_with_retry(self):
        """错误处理：API 调用失败时指数退避重试，连续失败才抛出。返回 message 对象。"""
        last: Exception | None = None
        for attempt in range(1, 4):
            try:
                self.ctx.prune(self.cfg.max_context_tokens)
                resp = self.llm.chat(self.ctx.get_messages(), tools=TOOLS)
                return resp.choices[0].message
            except Exception as e:
                last = e
                wait = 2 ** attempt
                print(f"  [警告] 模型调用失败（第 {attempt} 次）：{e}，{wait}s 后重试…")
                time.sleep(wait)
        raise RuntimeError(f"模型调用连续失败：{last}")
