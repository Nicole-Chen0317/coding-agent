import unittest
from gcd import gcd


class TestGcd(unittest.TestCase):

    def test_normal_case(self):
        # 正常情况：经典互质与倍数关系
        self.assertEqual(gcd(12, 8), 4)
        self.assertEqual(gcd(54, 24), 6)
        self.assertEqual(gcd(17, 13), 1)  # 互质
        self.assertEqual(gcd(100, 25), 25)  # 倍数关系

    def test_one_is_multiple(self):
        # 一个数是另一个数的倍数
        self.assertEqual(gcd(10, 20), 10)
        self.assertEqual(gcd(20, 10), 10)

    def test_include_zero(self):
        # 边界情况：包含0
        self.assertEqual(gcd(0, 5), 5)
        self.assertEqual(gcd(5, 0), 5)
        self.assertEqual(gcd(0, 0), 0)

    def test_negative_numbers(self):
        # 负数：最大公约数通常取正
        self.assertEqual(gcd(-12, 8), 4)
        self.assertEqual(gcd(12, -8), 4)
        self.assertEqual(gcd(-12, -8), 4)

    def test_same_numbers(self):
        # 相同数
        self.assertEqual(gcd(7, 7), 7)

    def test_one(self):
        # 与1相关
        self.assertEqual(gcd(1, 1), 1)
        self.assertEqual(gcd(1, 100), 1)


if __name__ == '__main__':
    unittest.main()
