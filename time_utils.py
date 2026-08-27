from datetime import datetime


# 输入时间字符串的预期格式（无毫秒）
_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# 输入时间字符串的格式（含毫秒）
_TIME_FORMAT_WITH_MICROSECONDS = "%Y-%m-%d %H:%M:%S.%f"
# 输出日期字符串格式
_DATE_FORMAT = "%Y/%m/%d"
# 期望的输入格式说明（用于异常提示）
_EXPECTED_FORMAT_HINT = "YYYY-MM-DD HH:MM:SS"


def convert_iso_to_date(time_str: str) -> str:
    """
    将 ISO 8601 格式的时间字符串转换为 "YYYY/MM/DD" 格式。

    支持的输入格式：
        - "YYYY-MM-DD HH:MM:SS"（日期与时间用空格分隔）
        - "YYYY-MM-DD HH:MM:SS.ffffff"（可选微秒部分）

    Args:
        time_str: 输入时间字符串。

    Returns:
        格式化为 "YYYY/MM/DD" 的日期字符串。

    Raises:
        ValueError: 当输入为 None、空字符串或格式不合法时抛出。
    """
    _validate_input(time_str)

    dt = _parse_datetime(time_str)
    return dt.strftime(_DATE_FORMAT)


def _validate_input(time_str: str) -> None:
    """校验输入是否为空值（None、非字符串或空白字符串）。"""
    if time_str is None or not isinstance(time_str, str) or time_str.strip() == "":
        raise ValueError("输入必须是非空字符串")


def _parse_datetime(time_str: str) -> datetime:
    """解析时间字符串，兼容可选的微秒部分。"""
    # 先尝试标准格式
    try:
        return datetime.strptime(time_str, _TIME_FORMAT)
    except ValueError:
        pass

    # 再尝试带微秒的格式
    try:
        return datetime.strptime(time_str, _TIME_FORMAT_WITH_MICROSECONDS)
    except ValueError:
        raise ValueError(
            f"时间格式不合法，期望格式为 '{_EXPECTED_FORMAT_HINT}'，实际输入: {time_str}"
        )
