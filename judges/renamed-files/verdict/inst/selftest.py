#!/usr/bin/env python3
"""The model alone, on cases worked by hand from ADR-21.2's sentences.   usage: selftest.py"""
import model as m

D = lambda place, text, n=None: m.Doc(place, text.encode(), 1, n)
r = lambda place, text: m.Record(place, m.oid(text.encode()))
find = m.find_old
A, B = D("a.md", "# A\n\nold\n"), D("b.md", "# B\n\nbee\n")
N, N2 = D("NOTE-1.md", "# n\n", 1), D("NOTE-1.md", "# n2\n", 1)
CASES = [
    ("by its place", find([A, B], 1, [r("a.md", "x")]), A, "place"),
    ("the text before the place", find([A, B], 1, [r("a.md", "# B\n\nbee\n")]), B, "text"),
    ("record by record, the oldest first", find([A, B], 1, [r("z.md", "x"), r("b.md", "y"), r("a.md", "# A\n\nold\n")]), B, "place"),
    ("a recorded text whatever its line endings", find([A, B], 1, [r("z.md", "# B\r\n\r\nbee\r\n")]), B, "text"),
    ("blank lines at the end count in a recorded text", find([A, B], 1, [r("z.md", "# B\n\nbee\n\n")]), None, None),
    ("the number first", find([A, N], 1, [r("a.md", "# A\n\nold\n")]), N, "number"),
    ("two that state one number state it for neither", find([A, N, N2], 1, [r("a.md", "q")]), A, "place"),
    ("nothing found is new", find([A, B], 1, [r("z.md", "x")]), None, None),
]
for what, got, doc, why in CASES:
    assert (got.doc if got else None) is doc and (got.why if got else None) == why, what
assert m.canon(b"# B\r\n\r\nbee\r\n\r\n") == m.canon(B.data), "unchanged apart from endings and blank lines at the end"
over = D("x.md", "# T\n\n## K\n" + "k" * 120 + "\n")
shape = m.Shape(max_bytes=100, section_max_bytes=100, fields=("Owner",))
assert [f[0] for f in m.findings(over, shape, None)] == ["E-SHAPE-BYTES", "E-SHAPE-BYTES", "E-SHAPE-FIELD"]
assert m.findings(over, shape, over) == []
print(f"{len(CASES) + 3} cases hold")
