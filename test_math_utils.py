import unittest

from math_utils import add


class TestAdd(unittest.TestCase):
    def test_add_positive(self):
        self.assertEqual(add(1, 2), 3)

    def test_add_negative(self):
        self.assertEqual(add(-5, -3), -8)

    def test_add_mixed(self):
        self.assertEqual(add(-1, 1), 0)

    def test_add_zero(self):
        self.assertEqual(add(0, 0), 0)

    def test_add_float(self):
        self.assertEqual(add(1.5, 2.5), 4.0)


if __name__ == "__main__":
    unittest.main()
