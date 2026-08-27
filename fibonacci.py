def fib(n):
    """返回斐波那契数列第 n 项（第 0 项为 0，第 1 项为 1）。

    Args:
        n: 非负整数，指示项索引。

    Returns:
        第 n 个斐波那契数。

    Raises:
        TypeError: 当 n 不是整数（bool 除外）时。
        ValueError: 当 n 为负数时。
    """
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n must be an integer")
    if n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 0
    if n == 1:
        return 1

    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b
