"""Draws every candidate mutant of `src/tessr`, each statement's few most telling ones, the dangerous files first.

usage: python3 tools/mutation/whole_draw.py --tree COPY --out mutants.jsonl [--settled settled.jsonl] [FILE ...]
       python3 tools/mutation/whole_draw.py settled --repository REPO --tree COPY --out settled.jsonl
       python3 tools/mutation/whole_draw.py replay --tree COPY --settled settled.jsonl --out replay.jsonl [--count 60]

One JSON object a line: `id` (a hash of the edit, the same at every draw), `file` under `src/tessr/`, `line` and `last`
(the lines mutated), `stmt` (the statement's own lines, first and last), `function` ("" outside any), `kind`, `start`,
`end`, `old`, `new` (a byte span and its text), `outer` ([name, first line] of the outermost function, null outside
any), `tier`, and `after`. A replacement holds as many lines as what it replaces, so that several mutants can stand
in one file.

What is drawn. A fault that only the weakest test would miss says little, so where one mutant is red whenever another
is, only the other is drawn; the weaker one comes as a fallback, `after` naming the mutants of which none may be
killed before it is run: it then tells a hole in the boundary from a line whose result no test looks at.
- `operand`: one operand of an `and` or an `or` dropped, each in turn. Swapping the word is red on every input where a
  dropped operand is, so it is not drawn.
- `bound`: `<` and `<=`, `>` and `>=` exchanged. A constant moved by one in the comparison is the same fault.
- `element`: one element of the literal set that an `in` reads dropped, each in turn up to 8.
- `negate`: a condition reversed; alone when the condition holds none of the above, else a fallback. The same for a
  comparison that is returned, stored or passed.
- `raise`, `return`, `continue`, `break`: the statement removed, where something follows it. The negation of an `if`
  that holds this one statement is its fallback.
- `call`, `store`, `add`: a call made for its effect, an assignment to an attribute or an item (outside `__init__`), an
  `x += y` removed.
- `handler`: an `except` body emptied; one that is already `pass` re-raises.
- `constant`: a number plus one, True and False exchanged.
- `swap`: the first two arguments of a call of the package's own function exchanged, where nothing else is drawn.
- `nothing`: `return None`, for a function that has no other mutant.
Left out: annotations, docstrings, f-strings and the arguments of a raise (messages), logging, `TYPE_CHECKING`,
assertions, `frozen=True` and its like, cache sizes, indexes such as `x[0]`, durations, `foundation/unicode15.py`.

`settled` rebuilds what the three campaigns of 2026-12-23 settled, from their branches: their draws are repeated with
their own tools and seeds, and their reports and verdict files say what became of each mutant. The draw leaves out a
mutant of its own when a settled one of the same kind stood on the same text at the same line, and that line has not
changed since the commit they ran on. `replay` draws from those settled mutants, to be run again by whole_run.py:
`whole_report.py --against` then compares the verdicts.
"""

from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TIERS = ("registries", "recovery", "citations", "migrations", "engine", "foundation", "documents", "config", "kb",
         "doors")
LEFT_OUT = {"foundation/unicode15.py"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
BOUNDS = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">")}
CONDITIONS = (ast.If, ast.While, ast.IfExp)
QUIET_WORDS = {"frozen", "slots", "strict", "check", "text", "capture_output", "daemon", "eq", "kw_only", "repr", "maxsize",
               "indent", "cache"}
DURATION = re.compile(r"SECONDS|TIMEOUT|INTERVAL|MILLIS|_MS\b|DELAY|CACHE|BUFFER|CHUNK|STACK")
LOGGED = re.compile(r"(^|\.)(log|_log|debug|logger|logging)(\.|$)|(^|\.)(debug|event)$")
BUILT_IN = set(dir(__builtins__)) | {"partial", "cast", "field", "replace", "namedtuple"}
BASE = "eac7a81"


class Drawn:
    def __init__(self, name: str, data: bytes):
        self.name, self.data = name, data
        self.tree = ast.parse(data)
        self.starts = [0]
        for line in data.split(b"\n"):
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.parent: dict[ast.AST, ast.AST] = {}
        for node in ast.walk(self.tree):
            for child in ast.iter_child_nodes(node):
                self.parent[child] = node
        self.found: list[dict] = []
        self.marks: set[str] = set()
        self.by: dict[ast.AST, list[str]] = collections.defaultdict(list)
        self.own = {node.name for node in ast.walk(self.tree) if isinstance(node, FUNCTIONS)}

    def span(self, node: ast.AST) -> tuple[int, int]:
        return self.starts[node.lineno - 1] + node.col_offset, self.starts[node.end_lineno - 1] + node.end_col_offset

    def text(self, node: ast.AST) -> str:
        start, end = self.span(node)
        return self.data[start:end].decode("utf-8")

    def statement(self, node: ast.AST) -> ast.stmt:
        while not isinstance(node, (ast.stmt, ast.ExceptHandler)):
            node = self.parent[node]
        return node

    def outer(self, node: ast.AST):
        """The outermost function whose body holds `node`, and the qualified name of the innermost."""
        chain, child, names = [], node, []
        while child in self.parent:
            up = self.parent[child]
            if isinstance(up, FUNCTIONS) and child in up.body:
                chain.append(up)
            if isinstance(up, (*FUNCTIONS, ast.ClassDef)):
                names.append(up.name)
            child = up
        if not chain:
            return None, ""
        top = chain[-1]
        name, up = [top.name], self.parent[top]
        while up in self.parent:
            if isinstance(up, ast.ClassDef):
                name.append(up.name)
            up = self.parent[up]
        first = min([top.lineno, *(mark.lineno for mark in top.decorator_list)])
        return [".".join(reversed(name)), first], ".".join(reversed(names))

    def quiet(self, node: ast.AST) -> bool:
        child = node
        while child in self.parent:
            up = self.parent[child]
            if isinstance(up, (ast.JoinedStr, ast.Assert)):
                return True
            if isinstance(up, ast.Raise) and child is not node or isinstance(up, ast.Raise):
                return True
            if isinstance(up, ast.AnnAssign) and child is up.annotation or isinstance(up, ast.arg):
                return True
            if isinstance(up, FUNCTIONS) and child is up.returns:
                return True
            if isinstance(up, ast.keyword) and up.arg in QUIET_WORDS:
                return True
            if isinstance(up, ast.If) and "TYPE_CHECKING" in ast.dump(up.test):
                return True
            if isinstance(up, ast.Call) and LOGGED.search(ast.unparse(up.func)):
                return True
            child = up
        return False

    def add(self, kind: str, node: ast.AST, new: str, span: tuple[int, int] | None = None, after=()) -> str | None:
        if self.quiet(node):
            return None
        start, end = span or self.span(node)
        row = self.described(kind, node, new, start, end, after)
        if row is None or row["id"] in self.marks:
            return None
        self.marks.add(row["id"])
        self.found.append(row)
        self.by[self.statement(node)].append(row["id"])
        return row["id"]

    def described(self, kind: str, node: ast.AST, new: str, start: int, end: int, after=()) -> dict | None:
        """The row of one mutant, its replacement given the lines of what it replaces; None when it does not compile."""
        old = self.data[start:end].decode("utf-8")
        lost = old.count("\n") - new.count("\n")
        if lost < 0:
            return None
        if lost:
            new = f"{new[:-1]}{chr(10) * lost})" if new.endswith(")") and new.startswith("(") else new + "\n" * lost
        if not self.compiles(node, start, end, new.encode("utf-8")):
            return None
        outer, function = self.outer(node)
        statement = self.statement(node)
        head = statement
        last = head.end_lineno
        body = getattr(head, "body", None)
        if isinstance(body, list) and body:
            last = max(head.lineno, body[0].lineno - 1)
        first = min([head.lineno, *(mark.lineno for mark in getattr(head, "decorator_list", ()))])
        mark = hashlib.sha1(f"{self.name}\0{start}\0{end}\0{new}".encode()).hexdigest()[:10]
        return {"id": mark, "file": self.name, "line": node.lineno,
                "last": node.end_lineno if kind != "handler" else node.lineno, "stmt": [first, last],
                "function": function, "kind": kind, "start": start, "end": end, "old": old, "new": new, "outer": outer,
                "tier": TIERS.index(self.name.split("/")[0]) if "/" in self.name else 4, "after": list(after)}

    def compiles(self, node: ast.AST, start: int, end: int, new: bytes) -> bool:
        """Whether the statement of the module or the class that holds the edit still compiles, alone: a whole file of
        10,000 lines takes a second."""
        top = self.statement(node)
        up = top
        while up in self.parent:
            if isinstance(self.parent[up], (ast.Module, ast.ClassDef)) and isinstance(up, ast.stmt):
                top = up
                break
            up = self.parent[up]
        first = self.starts[min([top.lineno, *(mark.lineno for mark in getattr(top, "decorator_list", ()))]) - 1]
        text = self.data[first:start] + new + self.data[end:self.starts[top.end_lineno]]
        try:
            compile(b"if 1:\n" + text if text[:1] == b" " else text, self.name, "exec", dont_inherit=True)
        except (SyntaxError, ValueError):
            return False
        return True

    # ------------------------------------------------------------------------------------------------ the operators

    def expression(self, node: ast.AST) -> list[str]:
        """The telling mutants of the decision `node` is: its operands, bounds and elements."""
        marks = []
        if isinstance(node, ast.BoolOp):
            word = " and " if isinstance(node.op, ast.And) else " or "
            neutral = "or True" if isinstance(node.op, ast.And) else "and False"
            for at, value in enumerate(node.values):
                if any(isinstance(inner, ast.NamedExpr) for inner in ast.walk(value)):
                    parts = [f"(({self.text(value)}) {neutral})" if other == at else f"({self.text(each)})"
                             for other, each in enumerate(node.values)]
                else:
                    parts = [f"({self.text(each)})" for other, each in enumerate(node.values) if other != at]
                marks.append(self.add("operand", node, "(" + word.join(parts) + ")"))
            for value in node.values:
                marks += self.expression(value)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            marks += self.expression(node.operand)
        elif isinstance(node, ast.Compare):
            left = node.left
            for operator, right in zip(node.ops, node.comparators):
                if type(operator) in BOUNDS:
                    old, new = BOUNDS[type(operator)]
                    between = self.span(left)[1], self.span(right)[0]
                    gap = self.data[slice(*between)].decode("utf-8")
                    if gap.count(old) == 1:
                        marks.append(self.add("bound", node, gap.replace(old, new), between))
                elif isinstance(operator, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.Set, ast.List)):
                    if 2 <= len(right.elts) and not any(isinstance(each, ast.Starred) for each in right.elts):
                        for each in right.elts[:8]:
                            kept = ", ".join(self.text(one) for one in right.elts if one is not each)
                            marks.append(self.add("element", right, f"({kept},)"))
                left = right
        return [mark for mark in marks if mark]

    def removed(self, node: ast.stmt) -> str | None:
        """An exit removed, where the function goes on after it."""
        kind = type(node).__name__.lower()
        up = self.parent[node]
        block = next(value for _, value in ast.iter_fields(up) if isinstance(value, list) and node in value)
        if isinstance(node, ast.Return):
            if isinstance(up, FUNCTIONS) and node is up.body[-1]:
                return None
            if isinstance(node.value, ast.Constant) and type(node.value.value) is bool and self.falls_to_end(node):
                return None  # the flipped constant says more
        if isinstance(node, ast.Continue) and (isinstance(up, (ast.For, ast.While)) and node is up.body[-1]):
            return None
        if not block:
            return None
        return self.add(kind, node, "pass")

    def falls_to_end(self, node: ast.stmt) -> bool:
        while not isinstance(node, FUNCTIONS):
            up = self.parent[node]
            body = up.body if hasattr(up, "body") and isinstance(up.body, list) and node in up.body else None
            if body is None or node is not body[-1]:
                return False
            node = up
        return True

    def draw(self) -> list[dict]:
        conditions, done = [], set()
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.Raise, ast.Return, ast.Continue, ast.Break)):
                self.removed(node)
            elif isinstance(node, ast.Expr) and isinstance(node.value, (ast.Call, ast.Await)):
                if not LOGGED.search(ast.unparse(getattr(node.value, "func", node.value))):
                    self.add("call", node, "pass")
            elif isinstance(node, ast.AugAssign):
                self.add("add", node, "pass")
            elif isinstance(node, ast.Assign) and all(isinstance(t, (ast.Attribute, ast.Subscript)) for t in node.targets):
                outer, function = self.outer(node)
                if outer and not function.endswith(("__init__", "__post_init__")):
                    self.add("store", node, "pass")
            elif isinstance(node, ast.ExceptHandler):
                first, last = node.body[0], node.body[-1]
                if isinstance(first, ast.Pass) and first is last:
                    self.add("handler", node, "raise", self.span(first))
                elif first is not last:
                    self.add("handler", node, "pass", (self.span(first)[0], self.span(last)[1]))
            if isinstance(node, CONDITIONS):
                conditions.append((node, node.test))
            elif isinstance(node, ast.comprehension):
                conditions += [(node, test) for test in node.ifs]
        for _, test in conditions:
            for inner in ast.walk(test):
                done.add(inner)
        for owner, test in conditions:
            if isinstance(test, ast.Constant):
                continue
            weaker = self.expression(test)
            alone = isinstance(owner, ast.If) and not owner.orelse and len(owner.body) == 1
            if alone and isinstance(owner.body[0], (ast.Raise, ast.Return, ast.Continue, ast.Break)):
                removed = [row["id"] for row in self.found if row["start"] == self.span(owner.body[0])[0]
                           and row["new"].strip() == "pass"]
                weaker += removed
            self.add("negate", test, f"(not ({self.text(test)}))", after=weaker)
        for node in ast.walk(self.tree):  # decisions that no branch reads at once: returned, stored, passed
            if isinstance(node, (ast.BoolOp, ast.Compare)) and not self.inside_decision(node, done):
                weaker = self.expression(node)
                if isinstance(node, ast.Compare):
                    self.add("negate", node, f"(not ({self.text(node)}))", after=weaker)
            elif isinstance(node, ast.Constant) and type(node.value) in (int, bool):
                self.constant(node)
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Assign) and isinstance(self.parent[node], ast.Module):
                table = node.value
                if isinstance(table, ast.Call) and len(table.args) == 1 and not table.keywords:
                    table = table.args[0]
                if isinstance(table, (ast.Tuple, ast.Set)) and len(table.elts) >= 2 and not self.by[node]:
                    if not any(isinstance(each, ast.Starred) for each in table.elts):
                        kept = ", ".join(self.text(one) for one in table.elts[:-1])
                        shape = f"({kept},)" if isinstance(table, ast.Tuple) else f"{{{kept}}}"
                        self.add("element", table, shape)
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and len(node.args) >= 2 and not self.by[self.statement(node)]:
                one, two = node.args[:2]
                called = getattr(node.func, "id", getattr(node.func, "attr", ""))
                if (all(isinstance(each, (ast.Name, ast.Attribute)) for each in (one, two)) and called not in BUILT_IN
                        and self.text(one) != self.text(two) and called[:1].islower()):
                    gap = self.data[self.span(one)[1]:self.span(two)[0]].decode("utf-8")
                    self.add("swap", node, self.text(two) + gap + self.text(one),
                             (self.span(one)[0], self.span(two)[1]))
        has = {row["function"] for row in self.found}
        for node in ast.walk(self.tree):
            if isinstance(node, FUNCTIONS):
                last = node.body[-1]
                _, function = self.outer(last)
                if isinstance(last, ast.Return) and last.value is not None and function not in has:
                    self.add("nothing", last, "return None")
        return self.found

    def inside_decision(self, node: ast.AST, done: set) -> bool:
        if node in done:
            return True
        up = self.parent[node]
        while isinstance(up, (ast.BoolOp, ast.UnaryOp)):
            if isinstance(up, ast.BoolOp):
                return True
            up = self.parent[up]
        return False

    def constant(self, node: ast.Constant) -> None:
        up = self.parent[node]
        if isinstance(up, (ast.Compare, ast.Expr, ast.JoinedStr, ast.FormattedValue)):
            return
        if isinstance(up, ast.UnaryOp):
            node, up = up, self.parent[up]
        value = getattr(node, "value", None)
        if isinstance(up, ast.Subscript) or isinstance(up, ast.Compare):
            return
        if isinstance(up, (ast.Tuple, ast.List, ast.Set, ast.Dict)):
            pool = [each for each in (up.values if isinstance(up, ast.Dict) else up.elts)
                    if isinstance(each, ast.Constant) and type(each.value) in (int, bool)]
            if pool and pool[0] is not node:
                return
        if type(value) is bool:
            self.add("constant", node, str(not value))
            return
        statement = self.statement(node)
        if DURATION.search(self.text(statement)[:200]) and self.outer(node)[0] is None:
            return
        if any(isinstance(target, ast.Name) and DURATION.search(target.id)
               for target in getattr(statement, "targets", ())):
            return
        self.add("constant", node, f"({self.text(node)} + 1)")


def drawn(tree: Path, only: list[str]) -> list[dict]:
    root, found = tree / "src/tessr", []
    names = sorted((str(path.relative_to(root)) for path in root.rglob("*.py")),
                   key=lambda name: (TIERS.index(name.split("/")[0]) if "/" in name else 4, name))
    for name in names:
        if name in LEFT_OUT or only and name not in only:
            continue
        rows = Drawn(name, (root / name).read_bytes()).draw()
        found += sorted(rows, key=lambda row: (row["stmt"][0], bool(row["after"]), row["start"], row["end"]))
    return found


# --------------------------------------------------------------------------------------- what the earlier campaigns settled

ALIKE = {"constant": "constant", "bound": "bound", "negate": "negate", "drop-raise": "raise", "raise-removed": "raise",
         "drop-call": "call", "call-removed": "call", "swap-args": "swap", "swap": "swap", "and-or": "and-or",
         "bool": "and-or", "return-none": "nothing"}


def shown(repository: Path, place: str) -> str:
    return subprocess.run(["git", "-C", str(repository), "show", place], check=True, capture_output=True,
                          text=True).stdout


def settled(args) -> int:
    """Each mutant of the three campaigns, with its verdict where one is known: `killed`, `survived`, `equivalent`."""
    rows = []
    with tempfile.TemporaryDirectory(prefix="whole-draw-") as scratch:
        old = Path(scratch) / "old"
        subprocess.run(["git", "-C", str(args.repository), "archive", BASE, "-o", f"{scratch}/old.tar", "src"], check=True)
        old.mkdir()
        subprocess.run(["tar", "-xf", f"{scratch}/old.tar", "-C", str(old)], check=True)
        branch = "origin/claude/tessera-mutation-campaign-ema6xk"
        for row in json.loads(shown(args.repository, f"{branch}:tools/mutation/verdicts-20261223.json")):
            verdict = row["verdict"]
            told = ("killed" if verdict.startswith("killed") else "equivalent" if verdict == "equivalent" else
                    "survived" if verdict.startswith("hole") else "open")
            rows.append({"from": "ema6xk", "number": row["id"], "file": row["file"], "line": row["line"],
                         "kind": row["kind"], "old": row["old"], "new": row["new"], "verdict": told, "said": verdict})
        spans = {row["id"]: row for row in json.loads(shown(args.repository, f"{branch}:tools/mutation/mutants-20261223.json"))}
        for row in rows:
            span = spans[row["number"]]
            row |= {"start": span["start"], "end": span["end"], "old": span["old"], "new": span["new"]}

        branch = "origin/claude/task-05um7d"
        tool = Path(scratch) / "mutants.py"
        tool.write_text(shown(args.repository, f"{branch}:tools/mutation/mutants.py"), "utf-8")
        again = subprocess.run([sys.executable, str(tool), "--root", str(old), "--seed", "20261223", "--per-file", "22",
                                "src/tessr/registries", "src/tessr/recovery", "src/tessr/migrations"], check=True,
                               capture_output=True, text=True).stdout
        by = {row["id"]: row for row in json.loads(again)}
        said = {}
        for line in shown(args.repository, f"{branch}:REPORT.md").splitlines():
            cell = re.match(r"\| (\d+) \| `([^`:]+):(\d+)` \| .*? \| ([^|]+) \| ([^|]+) \|$", line)
            if cell:
                said[int(cell[1])] = cell[2], int(cell[3]), cell[4].strip(), cell[5].strip()
        mismatched = 0
        for number, (name, line, verdict, note) in said.items():
            row = by.get(number)
            if row is None or not row["file"].endswith(name) or row["line"] != line:
                mismatched += 1
                continue
            told = ("killed" if verdict.startswith("killed") else "equivalent" if verdict == "equivalent" else
                    "survived" if verdict.startswith(("hole", "question")) else "open")
            rows.append({"from": "05um7d", "number": number, "file": name, "line": line, "kind": row["kind"],
                         "start": row["start"], "end": row["end"], "old": row["old"], "new": row["new"],
                         "verdict": told, "said": f"{verdict}; {note}"[:200]})
        print(f"05um7d: {len(said)} verdicts in the report, {mismatched} that the repeated draw does not hold")

        branch = "origin/claude/citations-mutation-campaign-1bchle"
        tool = Path(scratch) / "mutate.py"
        tool.write_text(shown(args.repository, f"{branch}:mutate.py"), "utf-8")
        again = subprocess.run([sys.executable, str(tool), "draw", "--tree", str(old), "--coverage", scratch, "--seed",
                                "20261223", "--each", "17"], check=True, capture_output=True, text=True).stdout
        by = {row["id"]: row for row in json.loads(again)}
        report = shown(args.repository, f"{branch}:REPORT.md")
        told = {}
        for number, name, line in re.findall(r"^- (\d+), `(\w+\.py):(\d+)`", report, re.M):
            told[int(number)] = name, int(line), "equivalent"
        for number, name, line in re.findall(r"^\| \d+ \| (\d+), `(\w+\.py):(\d+)`", report, re.M):
            told[int(number)] = name, int(line), "survived"
        for name, places in re.findall(r"^- `(\w+\.py)`: (.*)$", report, re.M):
            for line, number in re.findall(r"(\d+) \((\d+)\)", places):
                told.setdefault(int(number), (name, int(line), "open"))
        mismatched = sum(1 for number, (name, line, _) in told.items()
                         if number not in by or (by[number]["file"], by[number]["line"]) != (name, line))
        print(f"1bchle: {len(by)} drawn again, {len(told)} named in the report, {mismatched} of them not the same")
        if not mismatched:
            for number, row in by.items():
                verdict = told[number][2] if number in told else "killed"
                rows.append({"from": "1bchle", "number": number, "file": f"citations/{row['file']}", "line": row["line"],
                             "kind": {"removed": "raise-removed" if row["old"].startswith("raise") else "call-removed"}
                             .get(row["kind"], row["kind"]), "start": row["start"], "end": row["end"], "old": row["old"],
                             "new": row["new"], "verdict": verdict, "said": ""})
        for row in rows:
            now = (args.tree / "src/tessr" / row["file"]).read_bytes().split(b"\n")
            then = (old / "src/tessr" / row["file"]).read_bytes().split(b"\n")
            row["same_file"], row["same_line"] = now == then, now[row["line"] - 1:row["line"]] == then[
                row["line"] - 1:row["line"]]
    with args.out.open("w", encoding="utf-8") as out:
        out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    print(dict(collections.Counter((row["from"], row["verdict"]) for row in rows)))
    return 0


def replay(args) -> int:
    """`--count` settled mutants as mutants to run, half of them killed before, each with what was `known` of it."""
    rng = random.Random(args.seed)
    pools = collections.defaultdict(list)
    for row in map(json.loads, args.settled.read_text("utf-8").splitlines()):
        if row["verdict"] != "open" and row["same_file"]:
            pools[row["verdict"]].append(row)
    rows, files = [], {}
    for verdict, share in (("killed", 0.5), ("survived", 0.3), ("equivalent", 0.2)):
        rng.shuffle(pools[verdict])
        taken = 0
        for row in pools[verdict]:
            if taken >= args.count * share:
                break
            path = args.tree / "src/tessr" / row["file"]
            source = files.setdefault(row["file"], Drawn(row["file"], path.read_bytes()))
            holding = [node for node in ast.walk(source.tree) if hasattr(node, "lineno")
                       and source.span(node)[0] <= row["start"] and row["end"] <= source.span(node)[1]]
            node = min(holding, key=lambda node: source.span(node)[1] - source.span(node)[0])
            made = source.described(row["kind"], node, row["new"], row["start"], row["end"])
            if made:
                rows.append(made | {"known": verdict, "from": f"{row['from']} {row['number']}", "said": row["said"]})
                taken += 1
    with args.out.open("w", encoding="utf-8") as out:
        out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    print(dict(collections.Counter(row["known"] for row in rows)))
    return 0


def less_settled(rows: list[dict], path: Path) -> list[dict]:
    known = {}
    for row in map(json.loads, path.read_text("utf-8").splitlines()):
        if row["verdict"] != "open" and row["same_line"]:
            known[row["file"], row["line"], ALIKE.get(row["kind"], row["kind"]), row["old"]] = row["verdict"]
    kept, gone = [], {}
    for row in rows:
        verdict = known.get((row["file"], row["line"], row["kind"], row["old"]))
        if verdict is None:
            kept.append(row)
        else:
            gone[row["id"]] = verdict
    for row in kept:  # a fallback waits only for mutants that this campaign runs, and none for one that was killed
        if any(gone.get(mark) == "killed" for mark in row["after"]):
            row["after"] = ["settled"]
        else:
            row["after"] = [mark for mark in row["after"] if mark not in gone]
    kept = [row for row in kept if row["after"] != ["settled"]]
    print(f"{len(gone)} left out, settled before: {dict(collections.Counter(gone.values()))}")
    return kept


TELLING = ("raise", "return", "bound", "operand", "negate", "handler", "call", "continue", "break", "element", "store",
           "constant", "add", "nothing", "swap")


def leaner(rows: list[dict], domains: tuple[str, ...], most: int) -> list[dict]:
    """At most `most` mutants a statement in these domains, the most telling kinds first and no two of a kind while
    another stands; a fallback stays when one of those it waits for does, or when it waited for none."""
    by = collections.defaultdict(list)
    for row in rows:
        if row["file"].startswith(domains) and not row["after"]:
            by[row["file"], tuple(row["stmt"])].append(row)
    gone = set()
    for group in by.values():
        seen: collections.Counter = collections.Counter()
        ranked = []
        for row in sorted(group, key=lambda row: TELLING.index(row["kind"])):
            ranked.append((seen[row["kind"]], TELLING.index(row["kind"]), row["id"]))
            seen[row["kind"]] += 1
        gone |= {mark for _, _, mark in sorted(ranked)[most:]}
    kept = []
    for row in rows:
        after = [mark for mark in row["after"] if mark not in gone]
        if row["id"] not in gone and (after or not row["after"]):
            kept.append(row | {"after": after})
    print(f"{len(rows) - len(kept)} left out of {', '.join(domains)}: at most {most} a statement")
    return kept


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    if sys.argv[1:2] == ["settled"]:
        parser.add_argument("--repository", type=Path, required=True)
        return settled(parser.parse_args(sys.argv[2:]))
    parser.add_argument("--settled", type=Path)
    if sys.argv[1:2] == ["replay"]:
        parser.add_argument("--count", type=int, default=60)
        parser.add_argument("--seed", type=int, default=20261223)
        return replay(parser.parse_args(sys.argv[2:]))
    parser.add_argument("--lean", default="", help="domains with fewer mutants, with commas, such as doors/,config/")
    parser.add_argument("--most", type=int, default=1, help="how many mutants a statement has in those")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()
    rows = drawn(args.tree, args.files)
    if args.settled:
        rows = less_settled(rows, args.settled)
    if args.lean:
        rows = leaner(rows, tuple(args.lean.split(",")), args.most)
    with args.out.open("w", encoding="utf-8") as out:
        out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    first = [row for row in rows if not row["after"]]
    print(f"{len(rows)} mutants, {len(rows) - len(first)} of them fallbacks; "
          f"{sum(row['outer'] is None for row in rows)} outside any function")
    print("  by kind:", dict(collections.Counter(row["kind"] for row in first).most_common()))
    print("  by domain:", dict(collections.Counter(row["file"].split("/")[0] for row in first).most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
