"""主循环：解析 <<TOOL>> 标记 → 本地执行 → 结果回填 → 再调模型，实现终止条件与错误处理。"""
import json
import time

from agent.config import Config
from agent.context import ContextManager
from agent.llm import LLM
from agent.parser import parse_response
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
            text = self._call_with_retry()
            prose, calls = parse_response(text)

            # 没有可执行工具：要么是最终回答，要么是标记格式错误
            if not calls:
                if "<<TOOL>>" in text:
                    # 模型想调工具但 JSON 解析失败 → 回传提示，不视为终止
                    self.ctx.append_assistant(text)
                    self.ctx.append_user(
                        "⚠️ 你的 <<TOOL>> 标记内 JSON 无法解析，"
                        "请严格按规范重新输出工具调用，或直接给出最终回答。"
                    )
                    continue
                # 终止条件 1：模型不再调用工具 → 输出最终回答
                self.ctx.append_assistant(text)
                return text

            # 记录助手文本，逐个执行工具，结果回填给模型观察
            self.ctx.append_assistant(text)
            results = []
            for c in calls:
                result = self.executor.execute(c["name"], c["args"])
                print(f"  [工具] {c['name']}({json.dumps(c['args'], ensure_ascii=False)[:80]})")
                results.append(
                    f"{c['name']}({json.dumps(c['args'], ensure_ascii=False)}):\n{result}"
                )
            self.ctx.append_user("[工具执行结果]\n" + "\n\n".join(results))

        # 终止条件 2：超过最大轮次，强制停止，避免死循环
        return f"（已达最大轮次 {self.cfg.max_turns}，任务可能未完成，请继续下指令）"

    def _call_with_retry(self) -> str:
        """错误处理：API 调用失败时指数退避重试，连续失败才抛出。"""
        last: Exception | None = None
        for attempt in range(1, 4):
            try:
                self.ctx.prune(self.cfg.max_context_tokens)
                resp = self.llm.chat(self.ctx.get_messages())
                return resp.choices[0].message.content or ""
            except Exception as e:
                last = e
                wait = 2 ** attempt
                print(f"  [警告] 模型调用失败（第 {attempt} 次）：{e}，{wait}s 后重试…")
                time.sleep(wait)
        raise RuntimeError(f"模型调用连续失败：{last}")
