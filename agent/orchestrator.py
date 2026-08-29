"""Generator-Critic 双智能体编排：Generator 执行 TDD，Critic 独立评审，迭代直到达标或超轮次。

流程：
1. 阶段1 Triage 任务分流（独立上下文）：先判定分类标签；needs-info / ready-for-human / wontfix 都不会进入 TDD；
2. 阶段3 TDD（独立 gen_ctx）：只有 ready-for-agent 才进入红-绿-重构开发；
3. 阶段4 Critic 评审（独立 critic_ctx）：只评审、打分，不调用工具。

上下文解耦：
- triage 用独立上下文，避免「只输出分类」的指令残留在 TDD 上下文里；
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

# Critic 按五个维度各打 0-10 分，外层取平均作为综合分。
# 维度名必须与 CRITIC_PROMPT 要求输出的维度字面完全一致，正则靠它锚定分数。
CRITIC_DIMENSIONS = ("逻辑正确性", "边界覆盖", "测试质量", "需求符合度", "可读性")
# 兜底：模型若仍输出旧的「综合质量分数：X/10」单分，也能解析。
SCORE_RE_LOOSE = re.compile(r"综合质量分数[^\d]{0,40}?(\d+(?:\.\d+)?)")
LABEL_RE = re.compile(
    r"任务分类[：:]\s*\*{0,2}(needs-info|ready-for-agent|ready-for-human|wontfix)\*{0,2}"
)
MAX_CLARIFY_ROUNDS = 3

LABEL_CN = {
    "needs-info": "信息不足，需要澄清",
    "ready-for-agent": "信息完备，可自主开发",
    "ready-for-human": "需人类决策/超出能力，无法自主完成",
    "wontfix": "需求不合理/不可实现，拒绝任务",
}


class Orchestrator:
    def __init__(self, cfg: Config, llm: LLM, workdir: Path, auto_approve: bool = False,
                 clarify=None):
        self.cfg = cfg
        self.llm = llm
        self.workdir = workdir
        self.executor = ToolExecutor(cfg, workdir, auto_approve=auto_approve)
        # clarify: callable(questions: str) -> str，交互模式下用于向用户追问澄清；None 表示非交互
        self.clarify = clarify

    def run(self, task: str) -> str:
        # 阶段1：Triage 任务分流（独立上下文，先判定分类，绝不让 needs-info 流入 TDD/Critic）
        label, triage_text, resolved_task = self._triage_loop(task)

        if label == "needs-info":
            return self._info_report(triage_text)
        if label in ("ready-for-human", "wontfix"):
            return self._reject_report(label, triage_text)

        # 阶段3：ready-for-agent → TDD + Critic 循环（全新 gen_ctx，避免 triage 指令残留）
        gen_ctx = ContextManager(GENERATOR_PROMPT)
        gen_ctx.append_user(resolved_task)
        gen_ctx.append_user(
            "分类已完成：任务分类：**ready-for-agent**（信息完备，可自主开发）。"
            "请进入阶段3 TDD 红-绿-重构开发。"
        )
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
            critic_ctx.append_user(self._critic_material(resolved_task, sources, test_output))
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

    # ---------- 阶段1 Triage 任务分流 ----------
    def _triage_loop(self, task: str) -> tuple[str, str, str]:
        """独立上下文反复判定分类，直到 ready-for-agent，或无法再澄清。

        返回 (label, triage_text, resolved_task)：
        resolved_task 是补全澄清后的最终需求，用于后续 TDD 上下文。
        """
        ctx = ContextManager(GENERATOR_PROMPT)
        ctx.append_user(task)
        label, text = self._triage_once(ctx)
        clarifications: list[str] = []

        rounds = 0
        while label == "needs-info":
            if self.clarify is None:
                return label, text, task
            rounds += 1
            if rounds > MAX_CLARIFY_ROUNDS:
                print("  [Triage] 澄清轮次已达上限，停止追问。")
                return label, text, task
            answer = self.clarify(text)
            if not answer:
                return label, text, task
            clarifications.append(answer)
            ctx.append_user(f"【用户澄清补充】\n{answer}")
            label, text = self._triage_once(ctx)

        resolved = task
        if clarifications:
            resolved = task + "\n\n【用户补充澄清】\n" + "\n".join(f"- {c}" for c in clarifications)
        return label, text, resolved

    def _triage_once(self, ctx: ContextManager) -> tuple[str, str]:
        """单次 Triage 判定：要求模型只输出分类标签，不调用工具、不写代码。"""
        ctx.append_user(
            "【阶段1：Triage 任务分流】请先完成分类，只输出一行 `任务分类：**xxx**`（四选一），"
            "并给出理由或澄清提问。本轮不要调用任何工具、不要写代码。"
        )
        text = self._chat_with_retry(ctx.get_messages())
        ctx.append_assistant(text)
        label = self._parse_label(text)
        if label is None:
            # 铁则要求必须输出标签；未输出则提醒一次重试，仍失败则保守按 needs-info 处理
            ctx.append_user("你未按要求输出 `任务分类：**xxx**` 标签，请重新只输出该标签与理由。")
            text = self._chat_with_retry(ctx.get_messages())
            ctx.append_assistant(text)
            label = self._parse_label(text)
        if label is None:
            print("  [警告] 模型未输出合法分类标签，按 needs-info 保守处理。")
            label = "needs-info"
        return label, text

    @staticmethod
    def _parse_label(text: str) -> str | None:
        m = LABEL_RE.search(text)
        return m.group(1) if m else None

    def _info_report(self, text: str) -> str:
        return (
            "===== Triage 结果：needs-info（信息不足，需澄清）=====\n"
            "智能体判定当前任务信息不足，未进入 TDD 开发。请补充以下信息后重新提交任务：\n\n"
            f"{text}\n\n"
            "（已停止，不进入 TDD / Critic 评审）"
        )

    def _reject_report(self, label: str, text: str) -> str:
        return (
            f"===== Triage 结果：{label}（{LABEL_CN.get(label, label)}）=====\n"
            f"{text}\n\n"
            "（已停止，不进入 TDD / Critic 评审）"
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
        """调用一次模型得到评审，解析分数。Critic 不调用任何工具，且用低温提高打分稳定性。"""
        text = self._chat_with_retry(
            critic_ctx.get_messages(), temperature=self.cfg.critic_temperature
        )
        critic_ctx.append_assistant(text)
        return self._parse_score(text), text

    @staticmethod
    def _parse_score(text: str) -> float:
        """解析 Critic 评分：优先取五个维度的平均，其次退化为旧的综合单分，最后返回 0.0。

        每个维度分需落在 [0,10]，越界或缺失的维度跳过；
        一个维度都没解析出来则回退单分正则，仍失败返回 0.0（宁可保守，不误判达标）。
        """
        scores: list[float] = []
        for dim in CRITIC_DIMENSIONS:
            m = re.search(rf"{dim}[：:]\s*(\d+(?:\.\d+)?)", text)
            if not m:
                continue
            s = float(m.group(1))
            if 0.0 <= s <= 10.0:
                scores.append(s)
        if scores:
            return round(sum(scores) / len(scores), 2)

        m = SCORE_RE_LOOSE.search(text)
        if m:
            s = float(m.group(1))
            return s if 0.0 <= s <= 10.0 else 0.0
        return 0.0

    def _chat_with_retry(self, messages: list[dict], temperature: float | None = None) -> str:
        """错误处理：API 调用失败时指数退避重试，连续失败才抛出。"""
        last: Exception | None = None
        for attempt in range(1, 4):
            try:
                resp = self.llm.chat(messages, temperature=temperature)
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
