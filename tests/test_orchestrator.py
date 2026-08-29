"""Orchestrator 静态解析方法（triage 标签 / critic 分数）的单元测试。

这些方法不依赖网络与 API key，可直接调用验证。
"""
import pytest

from agent.orchestrator import Orchestrator


@pytest.mark.parametrize(
    "text,expected",
    [
        ("任务分类：**needs-info**", "needs-info"),
        ("任务分类：ready-for-agent", "ready-for-agent"),
        ("任务分类:**wontfix**", "wontfix"),
        ("任务分类： ready-for-human", "ready-for-human"),
        ("这里没有标签", None),
    ],
)
def test_parse_label(text, expected):
    assert Orchestrator._parse_label(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("综合质量分数：8.5/10", 8.5),     # 严格锚定 /10
        ("综合质量分数 9 /10", 9.0),
        ("综合质量分数：**8**", 8.0),       # 宽松兜底
        ("综合质量分数：11/10", 0.0),       # 越界 → 保守 0
        ("没有分数", 0.0),
    ],
)
def test_parse_score(text, expected):
    assert Orchestrator._parse_score(text) == expected
