import pytest

from time_utils import convert_iso_to_date


def test_normal_case():
    """正常用例：标准输入"""
    assert convert_iso_to_date("2024-01-01 12:30:00") == "2024/01/01"


def test_edge_year_end():
    """边界用例：年份最后一天"""
    assert convert_iso_to_date("2024-12-31 23:59:59") == "2024/12/31"


def test_edge_leap_year():
    """边界用例：闰年2月29日"""
    assert convert_iso_to_date("2024-02-29 00:00:00") == "2024/02/29"


def test_edge_single_digit_month_day():
    """边界用例：单数月/日需补零"""
    assert convert_iso_to_date("2024-01-05 08:30:00") == "2024/01/05"


def test_with_microseconds():
    """兼容用例：含微秒的时间字符串"""
    assert convert_iso_to_date("2024-06-15 10:45:30.123456") == "2024/06/15"


def test_invalid_non_leap_year_feb_29():
    """异常用例：非闰年2月29日（应抛出 ValueError）"""
    with pytest.raises(ValueError):
        convert_iso_to_date("2023-02-29 12:00:00")


def test_invalid_none():
    """异常用例：None 输入"""
    with pytest.raises(ValueError):
        convert_iso_to_date(None)


def test_invalid_empty_string():
    """异常用例：空字符串输入"""
    with pytest.raises(ValueError):
        convert_iso_to_date("")


def test_invalid_month():
    """异常用例：非法月份"""
    with pytest.raises(ValueError):
        convert_iso_to_date("2023-13-45 12:00:00")


def test_invalid_date_string():
    """异常用例：完全乱码"""
    with pytest.raises(ValueError):
        convert_iso_to_date("abc")
