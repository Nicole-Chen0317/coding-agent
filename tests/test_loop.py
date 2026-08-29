"""AgentLoop 原生 tool_calls 主循环的单元测试：用假 LLM 验证工具执行与回填。

不需要真实 DeepSeek 请求——FakeLLM 按顺序吐出预设 message，专门验证
「解析 tool_calls → 本地执行 → role:"tool" 回填 → 终止」这条链路。
"""
import json
from types import SimpleNamespace

from agent.config import Config
from agent.context import ContextManager
from agent.loop import AgentLoop
from agent.tools import ToolExecutor


def _tool_call(tc_id, name, args):
    return SimpleNamespace(
        id=tc_id,
        function=SimpleNamespace(name=name, arguments=json.dumps(args)),
    )


def _msg(content="", tool_calls=None):
    return SimpleNamespace(content=content, tool_calls=tool_calls or [])


class FakeLLM:
    """按顺序返回预设 message，并记录每次 chat 收到的 messages 与 tools。"""

    def __init__(self, messages):
        self._messages = list(messages)
        self.seen_messages = []
        self.seen_tools = []

    def chat(self, messages, tools=None):
        self.seen_messages.append(messages)
        self.seen_tools.append(tools)
        return SimpleNamespace(choices=[SimpleNamespace(message=self._messages.pop(0))])


def _make(cfg, llm, tmp_path):
    ctx = ContextManager("s")
    exe = ToolExecutor(cfg, tmp_path, auto_approve=True)
    return ctx, exe


def test_loop_executes_tool_then_returns_final_answer(tmp_path):
    cfg = Config(api_key="x", base_url="x", model="x")
    llm = FakeLLM([
        _msg(tool_calls=[_tool_call("c1", "write_file", {"file_path": "out.txt", "content": "hello"})]),
        _msg(content="完成"),
    ])
    ctx, exe = _make(cfg, llm, tmp_path)

    result = AgentLoop(cfg, ctx, llm, exe).run()

    assert result == "完成"
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "hello"


def test_loop_backfills_tool_messages_into_context(tmp_path):
    cfg = Config(api_key="x", base_url="x", model="x")
    llm = FakeLLM([
        _msg(tool_calls=[_tool_call("c1", "write_file", {"file_path": "a.py", "content": "x=1"})]),
        _msg(content="done"),
    ])
    ctx, exe = _make(cfg, llm, tmp_path)

    AgentLoop(cfg, ctx, llm, exe).run()

    assert [m["role"] for m in ctx.messages] == ["system", "assistant", "tool", "assistant"]
    assert ctx.messages[1]["tool_calls"][0]["function"]["name"] == "write_file"
    assert ctx.messages[2]["tool_call_id"] == "c1"


def test_loop_passes_tool_schemas_to_llm(tmp_path):
    cfg = Config(api_key="x", base_url="x", model="x")
    llm = FakeLLM([_msg(content="done")])
    ctx, exe = _make(cfg, llm, tmp_path)

    AgentLoop(cfg, ctx, llm, exe).run()

    names = {t["function"]["name"] for t in llm.seen_tools[0]}
    assert names == {"read_file", "write_file", "run_shell"}


def test_loop_survives_tool_error_and_continues(tmp_path):
    cfg = Config(api_key="x", base_url="x", model="x")
    llm = FakeLLM([
        _msg(tool_calls=[_tool_call("c1", "read_file", {"file_path": "../secret"})]),
        _msg(content="ok"),
    ])
    ctx, exe = _make(cfg, llm, tmp_path)

    result = AgentLoop(cfg, ctx, llm, exe).run()

    assert result == "ok"
    assert "工具执行出错" in ctx.messages[2]["content"]  # 错误被回填，不抛出
