"""ToolExecutor 的单元测试：工具落地、路径越界拦截、人工确认。"""
import pytest

from agent.config import Config
from agent.tools import ToolExecutor


@pytest.fixture
def cfg():
    return Config(api_key="x", base_url="x", model="x")


@pytest.fixture
def exe(tmp_path, cfg):
    # auto_approve=True 跳过人工确认，专注测执行逻辑
    return ToolExecutor(cfg, tmp_path, auto_approve=True)


def test_read_file_returns_numbered_lines(exe, tmp_path):
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    out = exe.execute("read_file", {"file_path": "a.py"})
    assert "1\tx = 1" in out
    assert "2\ty = 2" in out


def test_read_file_rejects_path_traversal(exe):
    out = exe.execute("read_file", {"file_path": "../secret.txt"})
    assert "工具执行出错" in out
    assert "路径越出工作目录" in out


def test_write_file_creates_file(exe, tmp_path):
    out = exe.execute("write_file", {"file_path": "b.py", "content": "print('hi')"})
    assert "已写入 b.py" in out
    assert (tmp_path / "b.py").read_text(encoding="utf-8") == "print('hi')"


def test_write_file_rejects_path_traversal(exe):
    out = exe.execute("write_file", {"file_path": "../x.py", "content": "x"})
    assert "工具执行出错" in out


def test_run_shell_returns_exit_code_and_output(exe):
    out = exe.execute("run_shell", {"cmd": "echo hi"})
    assert "退出码 0" in out
    assert "hi" in out


def test_run_shell_returns_nonzero_exit_code(exe):
    out = exe.execute("run_shell", {"cmd": 'python -c "import sys; sys.exit(3)"'})
    assert "退出码 3" in out


def test_unknown_tool_returns_error(exe):
    out = exe.execute("delete_everything", {})
    assert "未知工具" in out


def test_mutating_tool_asks_confirmation_and_can_decline(cfg, tmp_path, monkeypatch):
    exe = ToolExecutor(cfg, tmp_path, auto_approve=False)
    monkeypatch.setattr("builtins.input", lambda _: "n")
    out = exe.execute("write_file", {"file_path": "x.py", "content": "x"})
    assert "用户拒绝了该操作" in out
    assert not (tmp_path / "x.py").exists()


def test_mutating_tool_approves_and_runs(cfg, tmp_path, monkeypatch):
    exe = ToolExecutor(cfg, tmp_path, auto_approve=False)
    monkeypatch.setattr("builtins.input", lambda _: "y")
    exe.execute("write_file", {"file_path": "x.py", "content": "x"})
    assert (tmp_path / "x.py").exists()
