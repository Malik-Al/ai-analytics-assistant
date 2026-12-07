import pytest

from olist_eval.compare import normalize, same_result


@pytest.mark.parametrize(
    ("cell", "expected"),
    [
        (2017, 2017.0),
        (6155806.9800001, 6155806.98),
        (0.1 + 0.2, 0.3),
        (True, 1.0),
        (" health_beauty ", "health_beauty"),
        (None, None),
    ],
)
def test_normalize(cell, expected):
    assert normalize(cell) == expected


def test_same_single_value_with_float_noise():
    assert same_result([[6155806.98]], [[6155806.9800001]])


def test_row_order_does_not_matter():
    assert same_result([["a", 1], ["b", 2]], [["b", 2], ["a", 1]])


def test_extra_and_reordered_columns_are_allowed():
    assert same_result([["a", 1], ["b", 2]], [[2, "b", 5], [1, "a", 9]])


def test_values_swapped_between_rows_do_not_match():
    # same values per column, but category ↔ amount is broken
    assert not same_result([["a", 1], ["b", 2]], [["a", 2], ["b", 1]])


def test_different_row_count_does_not_match():
    assert not same_result([[1]], [[1], [1]])


def test_duplicate_rows_are_counted():
    assert not same_result([[1], [1], [2]], [[1], [2], [2]])


def test_missing_column_does_not_match():
    assert not same_result([["a", 1]], [["a"]])


def test_wrong_value_does_not_match():
    # fan-out case: inflated revenue per category
    assert not same_result([["bed_bath_table", 100.0]], [["bed_bath_table", 669450.56]])


def test_both_empty_match():
    assert same_result([], [])
