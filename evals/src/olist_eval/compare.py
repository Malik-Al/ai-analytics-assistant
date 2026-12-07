"""Execution accuracy: does the agent's SQL return the same data as the reference SQL?"""

from collections import Counter
from itertools import permutations

type Cell = str | int | float | bool | None
type Row = list[Cell]


def normalize(cell: Cell) -> Cell:
    """Make equal values compare equal: 2017 == 2017.0, 0.1 + 0.2 == 0.3 (2 decimals)."""
    if isinstance(cell, int | float):  # bool too: True == 1, like is_late::int in SQL
        return round(float(cell), 2)
    if isinstance(cell, str):
        return cell.strip()
    return cell  # None


def same_result(expected: list[Row], actual: list[Row]) -> bool:
    """Same rows in any order; actual may have extra columns, in any column order."""
    if len(expected) != len(actual):
        return False
    if not expected:
        return True

    want = Counter(tuple(normalize(cell) for cell in row) for row in expected)
    got_rows = [tuple(normalize(cell) for cell in row) for row in actual]

    # Try every way to pick len(expected columns) columns from actual, in every order.
    for columns in permutations(range(len(got_rows[0])), len(expected[0])):
        got = Counter(tuple(row[i] for i in columns) for row in got_rows)
        if got == want:
            return True
    return False
