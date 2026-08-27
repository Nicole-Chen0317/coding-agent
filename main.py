"""命令行入口：读取配置、初始化组件，进入交互对话或执行单条任务。"""
import argparse
import sys
from pathlib import Path

from agent.config import Config
from agent.context import ContextManager
from agent.llm import LLM
from agent.loop import AgentLoop
from agent.tools import ToolExecutor


def main() -> int:
    ap = argparse.ArgumentParser(description="编程智能体（DeepSeek + 本地工具）")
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

    ctx = ContextManager()
    llm = LLM(cfg)
    executor = ToolExecutor(cfg, workdir, auto_approve=args.auto)
    loop = AgentLoop(cfg, ctx, llm, executor)

    print(f"工作目录：{workdir}\n模型：{cfg.model}\n（输入 /exit 退出）\n")

    if args.task:
        ctx.append_user(args.task)
        return _run_and_print(loop)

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
        ctx.append_user(user)
        _run_and_print(loop)
    return 0


def _run_and_print(loop: AgentLoop) -> int:
    try:
        answer = loop.run()
    except Exception as e:
        print(f"\n[错误] {e}", file=sys.stderr)
        return 1
    print(f"\nagent> {answer}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
