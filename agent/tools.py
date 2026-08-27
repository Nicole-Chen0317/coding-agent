"""工具定义与本地执行：工具的 JSON Schema + 在工作目录内的本地实现。"""
import subprocess
from pathlib import Path

from agent.config import Config

# 单个文件读取上限，避免一次性把超大文件塞进上下文
MAX_READ_BYTES = 200_000
MAX_READ_LINES = 4000

# --- 工具 Schema（发给模型，由模型决定何时调用哪个）---
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "列出工作目录下某个目录的内容（文件与子目录名）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对工作目录的路径，'.' 表示根目录"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取一个文本文件的内容（按行号标注，超出上限会截断）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对工作目录的文件路径"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "创建或覆盖一个文件（自动创建父目录）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string", "description": "要完整写入的文件内容"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "在工作目录下执行一条 shell 命令，返回 stdout/stderr 与退出码。",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "要执行的命令"},
                },
                "required": ["command"],
            },
        },
    },
]


class ToolExecutor:
    """在工作目录内本地执行工具；写操作 / 命令执行默认要求人工确认。"""

    MUTATING = {"write_file", "run_command"}

    def __init__(self, cfg: Config, workdir: Path, auto_approve: bool = False):
        self.cfg = cfg
        self.workdir = workdir.resolve()
        self.auto_approve = auto_approve

    def execute(self, name: str, args: dict) -> str:
        """执行单个工具，始终返回字符串结果（包括错误），由主循环回传给模型。"""
        # 写操作与命令执行默认逐条确认，避免误删/误执行
        if name in self.MUTATING and not self.auto_approve:
            if not self._confirm(name, args):
                return "用户拒绝了该操作。请改用其它方式完成，或向用户解释原因。"
        handler = getattr(self, f"_tool_{name}", None)
        if handler is None:
            return f"未知工具：{name}"
        try:
            return handler(**args)
        except Exception as e:  # 执行错误也作为结果回传，让模型自行纠错
            return f"工具执行出错：{type(e).__name__}: {e}"

    def _confirm(self, name: str, args: dict) -> bool:
        brief = args.get("command") or args.get("path") or ""
        ans = input(f"  ⚠ 即将执行 {name}: {brief}  [y/N] ").strip().lower()
        return ans in ("y", "yes")

    # ---------- 本地实现 ----------
    def _resolve(self, path: str) -> Path:
        p = (self.workdir / path).resolve()
        # 禁止越出工作目录，防止读写工作目录之外的文件
        if not str(p).startswith(str(self.workdir)):
            raise ValueError(f"路径越出工作目录：{path}")
        return p

    def _tool_list_dir(self, path: str = ".") -> str:
        p = self._resolve(path)
        if not p.is_dir():
            return f"不是目录：{path}"
        entries = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name))
        lines = [("[dir] " if e.is_dir() else "      ") + e.name for e in entries]
        return "\n".join(lines) if lines else "（空目录）"

    def _tool_read_file(self, path: str) -> str:
        p = self._resolve(path)
        data = p.read_bytes()
        if len(data) > MAX_READ_BYTES:
            return f"文件过大（{len(data)} 字节），已拒绝整读，请用 run_command 分段查看。"
        text = data.decode("utf-8", errors="replace")
        lines = text.splitlines()
        if len(lines) > MAX_READ_LINES:
            head = "\n".join(f"{i+1}\t{line}" for i, line in enumerate(lines[:MAX_READ_LINES]))
            return head + f"\n...（已截断，文件共 {len(lines)} 行）"
        return "\n".join(f"{i+1}\t{line}" for i, line in enumerate(lines))

    def _tool_write_file(self, path: str, content: str) -> str:
        p = self._resolve(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"已写入 {path}（{len(content)} 字符）"

    def _tool_run_command(self, command: str) -> str:
        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=str(self.workdir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.cfg.tool_timeout,
            )
        except subprocess.TimeoutExpired:
            return f"命令超时（>{self.cfg.tool_timeout}s）：{command}"
        parts = []
        if (proc.stdout or "").strip():
            parts.append(proc.stdout.strip())
        if (proc.stderr or "").strip():
            parts.append("[stderr]\n" + proc.stderr.strip())
        body = "\n".join(parts) if parts else "（无输出）"
        return f"退出码 {proc.returncode}\n{body}"
