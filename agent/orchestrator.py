"""Generator-Critic 双智能体编排：Generator 执行 TDD，Critic 独立评审，迭代直到达标或超轮次。

两套独立上下文：
- gen_ctx 加载 GENERATOR_PROMPT，执行任务、工具调用、TDD；
- critic_ctx 加载 CRITIC_PROMPT，只做评审，永远不调用工具。

Critic 上下文不复制 Generator 的完整聊天历史，只把
【原始需求、源码、测试源码、pytest 输出】组装成一条 user 消息传入，减少 token 并保持评审客观。
"""
import hashlib
import re
import subprocess
import time
from pathlib import Path

from agent.config import Config
from agent.context import ContextManager
from agent.llm import LLM
from agent.loop import AgentLoop
from agent.system_prompt import CRITIC_PROMPT, GENERATOR_PROMPT
from agent.tools import ToolExecutor

SCORE_RE = re.compile(r"综合质量分数[：:]\s*([0-9]+(?:\.[0-9]+)?)")


class Orchestrator:
    def __init__(self, cfg: Config, llm: LLM, workdir: Path, auto_approve: bool = False):
        self.cfg = cfg
        self.llm = llm
        self.workdir = workdir
        self.executor = ToolExecutor(cfg, workdir, auto_approve=auto_approve)

    def run(self, task: str) -> str:
        # 生成侧上下文：加载 GENERATOR_PROMPT，执行任务、工具调用、TDD
        gen_ctx = ContextManager(GENERATOR_PROMPT)
        gen_ctx.append_user(task)
        gen_loop = AgentLoop(self.cfg, gen_ctx, self.llm, self.executor)

        score, review = 0.0, ""
        sources: dict[str, str] = {}
        test_output = ""
        for rnd in range(1, self.cfg.max_critic_rounds + 1):
            print(f"\n===== 第 {rnd} 轮 · Generator 执行 TDD =====")
            before = self._snapshot()
            gen_result = gen_loop.run()
            print(f"  [Generator] {gen_result[:160]}{'…' if len(gen_result) > 160 else ''}")

            sources = self._collect_changed(before)
            test_output = self._run_pytest(set(sources))

            print(f"\n===== 第 {rnd} 轮 · Critic 独立评审 =====")
            critic_ctx = ContextManager(CRITIC_PROMPT)
            critic_ctx.append_user(self._critic_material(task, sources, test_output))
            score, review = self._run_critic(critic_ctx)
            print(f"  [Critic] 得分 {score}/10")
            print("  ── Critic 评审意见 ──")
            print(review)

            # 终止条件 A：质量达标
            if score >= self.cfg.critic_pass_score:
                return self._final_report(rnd, score, review, sources, test_output, passed=True)

            # 未达标：把 Critic 意见回喂 Generator，进入下一轮
            gen_ctx.append_user(
                f"【Critic 评审反馈（第 {rnd} 轮，得分 {score}）】\n{review}\n"
                "请只针对上述缺陷修改代码，修改后重新运行测试确认通过。"
            )

        # 终止条件 B：达到轮次上限
        return self._final_report(
            self.cfg.max_critic_rounds, score, review, sources, test_output, passed=False
        )

    # ---------- 产物收集 ----------
    def _snapshot(self) -> dict[str, str]:
        return {
            p.name: self._file_hash(p)
            for p in self.workdir.glob("*.py")
            if p.name != "main.py"
        }

    def _collect_changed(self, before: dict[str, str]) -> dict[str, str]:
        """收集本轮新增/改动的 .py 文件内容（排除 agent 本体与入口）。

        用内容哈希而非 mtime 判断变更，避免文件系统时间戳分辨率导致的漏检。
        """
        changed: dict[str, str] = {}
        for p in self.workdir.glob("*.py"):
            if p.name == "main.py":
                continue
            if p.name not in before or before[p.name] != self._file_hash(p):
                changed[p.name] = p.read_text(encoding="utf-8", errors="replace")
        return changed

    @staticmethod
    def _file_hash(p: Path) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def _run_pytest(self, changed_files: set[str]) -> str:
        """重新运行 pytest，拿到权威测试输出（不依赖 Generator 自述）。"""
        test_files = [
            f for f in sorted(changed_files)
            if f.startswith("test_") or f.endswith("_test.py")
        ]
        cmd = ["python", "-m", "pytest", "-q"] + test_files
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.workdir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.cfg.tool_timeout,
            )
        except subprocess.TimeoutExpired:
            return "pytest 超时"
        return (proc.stdout or "") + "\n" + (proc.stderr or "")

    # ---------- Critic ----------
    def _critic_material(self, task: str, sources: dict[str, str], test_output: str) -> str:
        """把【需求、源码、测试源码、pytest 输出】组装成一条 user 消息，不携带完整历史。"""
        parts = [f"【原始用户需求】\n{task}"]
        for name, code in sources.items():
            parts.append(f"【文件：{name}】\n```\n{code}\n```")
        parts.append(f"【pytest 执行输出】\n{test_output}")
        return "\n\n".join(parts)

    def _run_critic(self, critic_ctx: ContextManager) -> tuple[float, str]:
        """调用一次模型得到评审，解析分数。Critic 不调用任何工具。"""
        text = self._chat_with_retry(critic_ctx.get_messages())
        critic_ctx.append_assistant(text)
        m = SCORE_RE.search(text)
        return (float(m.group(1)) if m else 0.0), text

    def _chat_with_retry(self, messages: list[dict]) -> str:
        """错误处理：API 调用失败时指数退避重试，连续失败才抛出。"""
        last: Exception | None = None
        for attempt in range(1, 4):
            try:
                resp = self.llm.chat(messages)
                return resp.choices[0].message.content or ""
            except Exception as e:
                last = e
                wait = 2 ** attempt
                print(f"  [警告] 模型调用失败（第 {attempt} 次）：{e}，{wait}s 后重试…")
                time.sleep(wait)
        raise RuntimeError(f"模型调用连续失败：{last}")

    def _final_report(
        self,
        rnd: int,
        score: float,
        review: str,
        sources: dict[str, str],
        test_output: str,
        passed: bool,
    ) -> str:
        lines = [
            "===== Generator-Critic 迭代结束 =====",
            f"迭代轮次：{rnd}",
            f"Critic 最终得分：{score}/10",
            "终止原因：" + ("质量达标（条件 A）" if passed else "达到轮次上限（条件 B）"),
            f"产物文件：{', '.join(sorted(sources)) or '无'}",
        ]
        return "\n".join(lines)
