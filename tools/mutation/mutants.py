"""One-point mutants of a set of Python modules, drawn evenly over the files from a printed seed.

usage: python3 mutants.py --root CLONE --seed N --per-file K DIR... > mutants.json
"""
import argparse, ast, json, random, re, sys
from pathlib import Path

DECIDES = re.compile(r"counter|number|epoch|floor|digest|exit|refus|fail\(|raise|E-[A-Z]|state|RETIRED|RELEASED|REMOVED|ACTIVE|granted|pending|generation|successor|high")
BOUNDS = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">")}


class Source:
    def __init__(self, text: bytes):
        self.text = text
        self.starts = [0]
        for line in text.split(b"\n"):
            self.starts.append(self.starts[-1] + len(line) + 1)

    def span(self, node):
        return (self.starts[node.lineno - 1] + node.col_offset, self.starts[node.end_lineno - 1] + node.end_col_offset)

    def of(self, node):
        a, b = self.span(node)
        return self.text[a:b]


def mutants(source: Source, tree):
    """(line, kind, start, end, replacement, priority) for each mutation."""
    found = []
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def add(node, kind, span, new, decides=False):
        found.append((node.lineno, kind, span[0], span[1], new.decode("utf-8"), decides))

    def exits(body):
        return any(isinstance(n, (ast.Raise, ast.Return, ast.Continue, ast.Break)) for s in body for n in ast.walk(s))

    def annotation(node):
        while node in parents:
            up = parents[node]
            if (isinstance(up, (ast.arg, ast.AnnAssign)) and up.annotation is node) or (
                    isinstance(up, (ast.FunctionDef,)) and up.returns is node):
                return True
            node = up
        return False

    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            decides = exits(node.body) if not isinstance(node, ast.IfExp) else False
            add(node.test, "negate", source.span(node.test), b"(not (" + source.of(node.test) + b"))", decides)
        if isinstance(node, ast.comprehension):
            for test in node.ifs:
                add(test, "negate", source.span(test), b"(not (" + source.of(test) + b"))")
        if isinstance(node, ast.BoolOp):
            a, b = source.span(node.values[0])[1], source.span(node.values[1])[0]
            gap = source.text[a:b]
            old, new = (b"and", b"or") if isinstance(node.op, ast.And) else (b"or", b"and")
            if gap.count(old) == 1:
                left = source.of(node.values[0])
                rest = source.text[b:source.span(node)[1]]
                add(node, "and-or", source.span(node), b"((" + left + b") " + new + b" (" + rest + b"))", True)
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in BOUNDS:
            old, new = BOUNDS[type(node.ops[0])]
            a, b = source.span(node.left)[1], source.span(node.comparators[0])[0]
            gap = source.text[a:b]
            if gap.count(old.encode()) == 1:
                add(node, "bound", (a, b), gap.replace(old.encode(), new.encode()), True)
        if isinstance(node, ast.Constant) and not annotation(node):
            if isinstance(node.value, bool):
                add(node, "constant", source.span(node), str(not node.value).encode(), True)
            elif isinstance(node.value, int):
                add(node, "constant", source.span(node), str(node.value + 1).encode(), True)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            add(node, "drop-call", source.span(node), b"pass", True)
        if isinstance(node, ast.Raise):
            add(node, "drop-raise", source.span(node), b"pass", True)
        if isinstance(node, ast.Call):
            for a, b in zip(node.args, node.args[1:]):
                if isinstance(a, ast.Starred) or isinstance(b, ast.Starred) or source.of(a) == source.of(b):
                    continue
                (s, m), (n, e) = source.span(a), source.span(b)
                add(a, "swap-args", (s, e), source.of(b) + source.text[m:n] + source.of(a))
                break
    out = []
    lines = source.text.decode().split("\n")
    for line, kind, start, end, new, decides in found:
        data = source.text[:start] + new.encode() + source.text[end:]
        try:
            compile(data, "mutant", "exec")
        except SyntaxError:
            continue
        out.append(dict(line=line, kind=kind, start=start, end=end, new=new, old=source.text[start:end].decode(),
                        first=bool(decides and DECIDES.search(lines[line - 1] + (lines[line] if line < len(lines) else "")))))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-file", type=int, required=True)
    parser.add_argument("dirs", nargs="+")
    args = parser.parse_args()
    draw = random.Random(args.seed)
    drawn = {}
    for path in sorted(p for d in args.dirs for p in (args.root / d).glob("*.py") if p.name != "__init__.py"):
        source = Source(path.read_bytes())
        pool = mutants(source, ast.parse(source.text))
        print(f"{path.relative_to(args.root)}: {len(pool)} possible, {sum(m['first'] for m in pool)} first", file=sys.stderr)
        draw.shuffle(pool)
        pool.sort(key=lambda m: not m["first"])
        taken, seen = [], set()
        for m in pool:
            if m["line"] not in seen and len(taken) < args.per_file:
                seen.add(m["line"])
                taken.append(m | {"file": str(path.relative_to(args.root))})
        drawn[path] = taken
    order = [m for rank in range(args.per_file) for taken in drawn.values() if rank < len(taken) for m in [taken[rank]]]
    for number, m in enumerate(order):
        m["id"] = number
    print(f"seed {args.seed}: {len(order)} mutants", file=sys.stderr)
    json.dump(order, sys.stdout, indent=0)


main()
