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


def test_parse_score_averages_five_dimensions():
    text = (
        "逻辑正确性：8/10\n"
        "边界覆盖：6/10\n"
        "测试质量：7/10\n"
        "需求符合度：9/10\n"
        "可读性：5/10\n"
    )
    assert Orchestrator._parse_score(text) == 7.0  # (8+6+7+9+5)/5


def test_parse_score_averages_partial_dimensions():
    text = "逻辑正确性：8/10 边界覆盖：6/10"  # 只出现两个维度
    assert Orchestrator._parse_score(text) == 7.0


def test_parse_score_skips_out_of_range_dimension():
    text = (
        "逻辑正确性：8/10 边界覆盖：15/10 测试质量：8/10 "
        "需求符合度：8/10 可读性：8/10"
    )
    assert Orchestrator._parse_score(text) == 8.0  # 15 越界被跳过，剩下四个 8


def test_parse_score_falls_back_to_legacy_single_score():
    assert Orchestrator._parse_score("综合质量分数：8.5/10") == 8.5


def test_parse_score_returns_zero_when_nothing_parsed():
    assert Orchestrator._parse_score("没有分数") == 0.0
