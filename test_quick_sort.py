import pytest
from quick_sort import quick_sort


def test_empty_list():
    assert quick_sort([]) == []


def test_single_element():
    assert quick_sort([42]) == [42]


def test_normal_unsorted():
    assert quick_sort([3, 1, 4, 1, 5, 9, 2, 6]) == [1, 1, 2, 3, 4, 5, 6, 9]


def test_reverse_sorted():
    assert quick_sort([5, 4, 3, 2, 1]) == [1, 2, 3, 4, 5]


def test_duplicate_elements():
    assert quick_sort([2, 1, 2, 1, 2]) == [1, 1, 2, 2, 2]


def test_all_same_elements():
    assert quick_sort([7, 7, 7, 7]) == [7, 7, 7, 7]
