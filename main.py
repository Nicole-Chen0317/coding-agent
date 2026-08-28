"""命令行入口：读取配置、初始化组件，进入交互对话或执行单条任务（Generator-Critic 工作流）。"""
import argparse
import sys
from pathlib import Path

from agent.config import Config
from agent.llm import LLM
from agent.orchestrator import Orchestrator


def _clarify_interactive(questions: str) -> str:
    """交互模式下，把 needs-info 的澄清提问展示给用户并读取补充回答。"""
    print(f"\n[需要澄清] 智能体提出以下问题：\n{questions}")
    try:
        return input("澄清补充 > ").strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def main() -> int:
    ap = argparse.ArgumentParser(description="编程智能体（DeepSeek + Generator-Critic）")
    ap.add_argument("--workdir", default=".", help="agent 的工作目录（读写/命令都在此目录内）")
    ap.add_argument("--auto", "-y", action="store_true", help="自动批准写文件与命令（不逐条确认）")
    ap.add_argument("--task", help="执行单条任务后退出（非交互）；缺省进入交互对话")
    args = ap.parse_args()

    try:
        cfg = Config.from_env()
    except RuntimeError as e:
        print(f"配置错误：{e}", file=sys.stderr)
        return 1

    workdir = Path(args.workdir).resolve()
    if not workdir.is_dir():
        print(f"工作目录不存在：{workdir}", file=sys.stderr)
        return 1

    llm = LLM(cfg)
    clarify = None if args.task else _clarify_interactive
    orch = Orchestrator(cfg, llm, workdir, auto_approve=args.auto, clarify=clarify)

    print(f"工作目录：{workdir}\n模型：{cfg.model}\n（输入 /exit 退出）\n")

    if args.task:
        return _run_and_print(orch, args.task)

    while True:
        try:
            user = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user:
            continue
        if user in ("/exit", "/quit", "exit"):
            break
        _run_and_print(orch, user)
    return 0


def _run_and_print(orch: Orchestrator, task: str) -> int:
    try:
        answer = orch.run(task)
    except Exception as e:
        print(f"\n[错误] {e}", file=sys.stderr)
        return 1
    print(f"\n{answer}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
