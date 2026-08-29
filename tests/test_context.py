"""ContextManager 的单元测试：system 保留、滑窗截断、tool 消息。"""
from agent.context import ContextManager


def test_system_is_first_and_preserved_after_prune():
    ctx = ContextManager("sys")
    ctx.append_user("aaaa")
    ctx.append_user("bbbb")
    ctx.prune(1)  # 极小预算 → 只留 system
    assert len(ctx.messages) == 1
    assert ctx.messages[0] == {"role": "system", "content": "sys"}


def test_prune_keeps_recent_tail_within_budget():
    ctx = ContextManager("s")  # system 估算 = 1
    ctx.append_user("abab")    # 估算 1
    ctx.append_user("cdcd")    # 估算 1
    ctx.prune(3)               # 剩余 2，两条都留
    assert [m["content"] for m in ctx.messages] == ["s", "abab", "cdcd"]


def test_prune_drops_oldest_when_over_budget():
    ctx = ContextManager("s")
    ctx.append_user("abab")
    ctx.append_user("cdcd")
    ctx.prune(2)               # 剩余 1，只留最新的 cdcd
    assert [m["content"] for m in ctx.messages] == ["s", "cdcd"]


def test_append_tool_adds_role_tool_message():
    ctx = ContextManager("s")
    ctx.append_tool("call_1", "结果")
    assert ctx.messages[-1] == {"role": "tool", "tool_call_id": "call_1", "content": "结果"}


def test_estimate_counts_tool_call_arguments():
    msg = {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"arguments": "x" * 40}}],
    }
    assert ContextManager._estimate(msg) == 10  # 40 字符 // 4
