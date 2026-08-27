def gcd(a, b):
    """计算两个整数的最大公约数（使用欧几里得算法）。

    参数：
        a (int): 第一个整数
        b (int): 第二个整数

    返回：
        int: a 和 b 的最大公约数（非负）
    """
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a
