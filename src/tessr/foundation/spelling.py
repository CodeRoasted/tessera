"""How far apart two spellings are: the one edit distance every "did you mean" counts, shared by the
engine's suggestions and the command line's, which imports nothing but `foundation` (ADR-19)."""

from __future__ import annotations


def distance(left: str, right: str) -> int:
    """The Damerau–Levenshtein distance between two strings, over their code points: the fewest insertions,
    deletions, substitutions and transpositions of two adjacent code points (Lowrance–Wagner, unrestricted)."""
    far = len(left) + len(right)
    table = [[far] * (len(right) + 2) for _ in range(len(left) + 2)]
    for i in range(len(left) + 1):
        table[i + 1][1] = i
    for j in range(len(right) + 1):
        table[1][j + 1] = j
    last_row: dict[str, int] = {}
    for i in range(1, len(left) + 1):
        last_column = 0
        for j in range(1, len(right) + 1):
            row, column = last_row.get(right[j - 1], 0), last_column
            same = left[i - 1] == right[j - 1]
            if same:
                last_column = j
            table[i + 1][j + 1] = min(table[i][j] + (0 if same else 1), table[i + 1][j] + 1, table[i][j + 1] + 1,
                                      table[row][column] + (i - row - 1) + 1 + (j - column - 1))
        last_row[left[i - 1]] = i
    return table[len(left) + 1][len(right) + 1]


def one_apart(left: str, right: str) -> bool:
    """Whether `distance(left, right)` is 1, read from the first code point where they differ: one inserted, deleted or
    replaced there, or two adjacent ones swapped, and the rest equal."""
    if left == right or abs(len(left) - len(right)) > 1:
        return False
    at = 0
    for one, other in zip(left, right):
        if one != other:
            break
        at += 1
    if len(left) != len(right):
        shorter, longer = sorted((left, right), key=len)
        return shorter[at:] == longer[at + 1:]
    return left[at + 1:] == right[at + 1:] or (
        left[at:at + 2] == right[at:at + 2][::-1] and left[at + 2:] == right[at + 2:])
