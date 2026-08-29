"""本地工具执行：read_file / write_file / run_shell，在工作目录内本地执行。

工具集合由 agent/llm.py 的 TOOLS schema 通过原生 tool_calls 声明，本模块只负责
真正落地执行，并把结果以文本形式返回给上层（以 role:"tool" 消息回填）。
"""
import subprocess
from pathlib import Path

from agent.config import Config

MAX_READ_BYTES = 200_000
MAX_READ_LINES = 4000


class ToolExecutor:
    """在工作目录内本地执行工具；写操作 / 命令执行默认要求人工确认。"""

    MUTATING = {"write_file", "run_shell"}

    def __init__(self, cfg: Config, workdir: Path, auto_approve: bool = False):
        self.cfg = cfg
        self.workdir = workdir.resolve()
        self.auto_approve = auto_approve

    def execute(self, name: str, args: dict) -> str:
        """执行单个工具，始终返回字符串结果（包括错误），由主循环回传给模型。"""
        if name in self.MUTATING and not self.auto_approve:
            if not self._confirm(name, args):
                return "用户拒绝了该操作。请改用其它方式完成，或向用户解释原因。"
        handler = getattr(self, f"_tool_{name}", None)
        if handler is None:
            return f"未知工具：{name}（仅支持 read_file / write_file / run_shell）"
        try:
            return handler(**args)
        except Exception as e:  # 执行错误也作为结果回传，让模型自行纠错
            return f"工具执行出错：{type(e).__name__}: {e}"

    def _confirm(self, name: str, args: dict) -> bool:
        brief = args.get("cmd") or args.get("file_path") or ""
        ans = input(f"  ⚠ 即将执行 {name}: {brief}  [y/N] ").strip().lower()
        return ans in ("y", "yes")

    # ---------- 本地实现 ----------
    def _resolve(self, file_path: str) -> Path:
        p = (self.workdir / file_path).resolve()
        # 禁止越出工作目录，防止读写工作目录之外的文件
        if not str(p).startswith(str(self.workdir)):
            raise ValueError(f"路径越出工作目录：{file_path}")
        return p

    def _tool_read_file(self, file_path: str) -> str:
        p = self._resolve(file_path)
        data = p.read_bytes()
        if len(data) > MAX_READ_BYTES:
            return f"文件过大（{len(data)} 字节），已拒绝整读，请用 run_shell 分段查看。"
        text = data.decode("utf-8", errors="replace")
        lines = text.splitlines()
        if len(lines) > MAX_READ_LINES:
            head = "\n".join(f"{i+1}\t{line}" for i, line in enumerate(lines[:MAX_READ_LINES]))
            return head + f"\n...（已截断，文件共 {len(lines)} 行）"
        return "\n".join(f"{i+1}\t{line}" for i, line in enumerate(lines))

    def _tool_write_file(self, file_path: str, content: str) -> str:
        p = self._resolve(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"已写入 {file_path}（{len(content)} 字符）"

    def _tool_run_shell(self, cmd: str) -> str:
        try:
            proc = subprocess.run(
                cmd,
                shell=True,
                cwd=str(self.workdir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.cfg.tool_timeout,
            )
        except subprocess.TimeoutExpired:
            return f"命令超时（>{self.cfg.tool_timeout}s）：{cmd}"
        parts = []
        if (proc.stdout or "").strip():
            parts.append(proc.stdout.strip())
        if (proc.stderr or "").strip():
            parts.append("[stderr]\n" + proc.stderr.strip())
        body = "\n".join(parts) if parts else "（无输出）"
        return f"退出码 {proc.returncode}\n{body}"
