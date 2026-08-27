import pytest
from fibonacci import fib


def test_first_five_terms():
    """验证前 5 项: fib(0)=0, fib(1)=1, fib(2)=1, fib(3)=2, fib(4)=3"""
    expected = [0, 1, 1, 2, 3]
    for n, value in enumerate(expected):
        assert fib(n) == value


def test_fib_zero():
    """边界用例: fib(0) 应为 0"""
    assert fib(0) == 0


def test_fib_one():
    """边界用例: fib(1) 应为 1"""
    assert fib(1) == 1


def test_fib_larger_values():
    """较大 n 值正确性验证"""
    assert fib(10) == 55
    assert fib(20) == 6765
    assert fib(30) == 832040


def test_fib_negative_raises():
    """异常用例: 负数输入应抛出 ValueError"""
    with pytest.raises(ValueError):
        fib(-1)


def test_fib_non_integer_raises():
    """异常用例: 非整数输入应抛出 TypeError"""
    with pytest.raises(TypeError):
        fib(2.5)
    with pytest.raises(TypeError):
        fib("3")
    with pytest.raises(TypeError):
        fib(True)
