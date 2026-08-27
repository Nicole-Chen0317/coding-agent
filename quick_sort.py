def quick_sort(arr):
    """
    使用快速排序算法对列表进行排序。

    参数:
        arr: 待排序的列表，元素需支持比较操作。

    返回:
        排序后的新列表。原列表不会被修改。

    示例:
        >>> quick_sort([3, 1, 2])
        [1, 2, 3]
    """
    if len(arr) <= 1:
        return arr

    pivot = arr[0]
    # 小于等于基准值的元素放在左侧，大于基准值的放在右侧
    less_than_pivot = [x for x in arr[1:] if x <= pivot]
    greater_than_pivot = [x for x in arr[1:] if x > pivot]

    # 递归排序左右子列表，并与基准值合并
    return quick_sort(less_than_pivot) + [pivot] + quick_sort(greater_than_pivot)