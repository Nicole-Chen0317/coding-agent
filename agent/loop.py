"""主循环：解析 → 执行工具 → 回填 → 再调模型，并实现循环终止条件与错误处理。"""
import json
import time

from agent.config import Config
from agent.context import ContextManager
from agent.llm import LLM
from agent.parser import parse_message
from agent.tools import TOOL_SCHEMAS, ToolExecutor


class AgentLoop:
    def __init__(self, cfg: Config, ctx: ContextManager, llm: LLM, executor: ToolExecutor):
        self.cfg = cfg
        self.ctx = ctx
        self.llm = llm
        self.executor = executor

    def run(self) -> str:
        """驱动一轮「思考—行动—观察」循环，直到满足终止条件，返回最终回答。"""
        for turn in range(1, self.cfg.max_turns + 1):
            resp = self._call_with_retry()
            message = resp.choices[0].message
            finish = resp.choices[0].finish_reason

            content, tool_calls = parse_message(message)

            # 终止条件 1：模型不再要求调用工具 → 输出最终答案
            if not tool_calls:
                self.ctx.append_assistant(content)
                return content or "（模型未返回内容）"

            # 终止条件 2：finish_reason=stop 却仍带工具调用（异常），保守终止
            if finish == "stop":
                self.ctx.append_assistant(content)
                return content or "（完成）"

            # 记录助手消息（含工具调用）
            self.ctx.append_assistant(content, tool_calls)

            # 逐个执行工具，结果回填为 tool 消息，供模型在下一轮观察
            for tc in tool_calls:
                name = tc["function"]["name"]
                try:
                    args = json.loads(tc["function"]["arguments"])
                except json.JSONDecodeError:
                    args = {}
                if not isinstance(args, dict):
                    args = {}
                result = self.executor.execute(name, args)
                print(f"  [工具] {name}({json.dumps(args, ensure_ascii=False)[:80]})")
                self.ctx.append_tool(tc["id"], name, result)

        # 终止条件 3：超过最大轮次，强制停止，避免无限循环
        return f"（已达最大轮次 {self.cfg.max_turns}，任务可能未完成，请继续下指令）"

    def _call_with_retry(self):
        """错误处理：API 调用失败时指数退避重试，连续失败才抛出。"""
        last: Exception | None = None
        for attempt in range(1, 4):
            try:
                self.ctx.prune(self.cfg.max_context_tokens)
                return self.llm.chat(self.ctx.get_messages(), TOOL_SCHEMAS)
            except Exception as e:
                last = e
                wait = 2 ** attempt
                print(f"  [警告] 模型调用失败（第 {attempt} 次）：{e}，{wait}s 后重试…")
                time.sleep(wait)
        raise RuntimeError(f"模型调用连续失败：{last}")
