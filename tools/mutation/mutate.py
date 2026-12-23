"""A mutation campaign: one mutation at a time, in a private copy, judged by the tests that reach its line.

usage: python3 tools/mutation/mutate.py draw --src COPY --cov DIR --seed N --count N --out mutants.json
       python3 tools/mutation/mutate.py run --copies DIR --cov DIR --mutants mutants.json --out results.jsonl
              --scratch DIR --python VENV/bin/python [--jobs N] [--limit S] [--budget S] [--until HH:MM] [--once]

The coverage comes first, once: put `mutcov.py` and `mutcov_plugin.py` in the site-packages of a virtual environment
that holds the test requirements, with a `mutcov.pth` of one line, `import os; os.environ.get('MUTCOV_OUT') and
__import__('mutcov')`, then run pytest there with `-p mutcov_plugin`, `MUTCOV_OUT` a directory and `MUTCOV_SRC` the
copy's `src/tessr/`. Every process of a test, the engine and the command line included, writes the lines it runs.

`draw` prints its seed and deals each file's candidates kind by kind, the lines that raise, return, exit or name a
number first; a file's share grows as the square root of its candidates, never under 4. `run` writes each mutant in
one of the private copies under `--copies`, runs with `-x` the tests that reach the line, the module's own first, up
to `--budget` seconds of them a pass, and restores the file. A mutant that survives a pass is run again with the
reaching tests it has not met. A run past `--limit` is `timeout`, reported apart. It writes to no copy it was not given.
"""
import argparse, ast, json, os, random, re, shutil, signal, subprocess, threading, time
from collections import defaultdict
from pathlib import Path

PACKAGES = ("engine", "foundation", "doors", "config")
SKIP = {"foundation/unicode15.py"}  # a generated table
NEGATED = {ast.Eq: "!=", ast.NotEq: "==", ast.Is: "is not", ast.IsNot: "is", ast.In: "not in", ast.NotIn: "in"}
BOUND = {ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">"}


def candidates(path, name):
    text = path.read_text("utf-8")
    tree = ast.parse(text)
    data = text.encode()
    starts = [0]
    for part in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(part))
    def span(n):
        return starts[n.lineno - 1] + n.col_offset, starts[n.end_lineno - 1] + n.end_col_offset
    def src(n):
        a, b = span(n)
        return data[a:b].decode()
    found, parents = [], {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    def quiet(node):
        while node in parents:
            node = parents[node]
            if isinstance(node, ast.If) and "TYPE_CHECKING" in src(node.test):
                return True
            if isinstance(node, ast.JoinedStr):
                return True
        return False
    def where(node):
        names, stmt = [], node
        while node in parents:
            if isinstance(node, ast.stmt) and not isinstance(stmt, ast.stmt):
                stmt = node
            node = parents[node]
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                names.append(node.name)
        return ".".join(reversed(names)), stmt.lineno if isinstance(stmt, ast.stmt) else None
    def decides(node):
        """Whether the statement raises, returns, exits, or is an `if` or a loop whose body does so at once."""
        while node in parents and not isinstance(node, ast.stmt):
            node = parents[node]
        if isinstance(node, (ast.Return, ast.Raise)):
            return True
        if isinstance(node, (ast.If, ast.While)):
            return any(isinstance(n, (ast.Return, ast.Raise, ast.Continue, ast.Break)) for n in node.body + node.orelse)
        return isinstance(node, ast.stmt) and re.search(r"exit|code|count|number|next|error|refus|verdict", src(node)[:400], re.I) is not None and not isinstance(node, (ast.FunctionDef, ast.ClassDef))
    def add(kind, node, new, weight):
        if quiet(node):
            return
        a, b = span(node)
        inside, stmt = where(node)
        found.append(dict(file=name, line=node.lineno, stmt=stmt or node.lineno, inside=inside, kind=kind, start=a,
                          end=b, old=data[a:b].decode(), new=new, decides=decides(node)))
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.IfExp, ast.While)):
            if not (isinstance(node.test, ast.Constant)):
                add("negate", node.test, f"(not ({src(node.test)}))", 3)
        if isinstance(node, ast.BoolOp):
            word = " and " if isinstance(node.op, ast.Or) else " or "
            add("bool", node, "(" + word.join(f"({src(v)})" for v in node.values) + ")", 3)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op = type(node.ops[0])
            left, right = src(node.left), src(node.comparators[0])
            if op in BOUND:
                add("bound", node, f"({left} {BOUND[op]} {right})", 4)
            elif op in NEGATED and not isinstance(parents.get(node), (ast.If, ast.IfExp, ast.While)):
                add("negate", node, f"({left} {NEGATED[op]} {right})", 3)
        if isinstance(node, ast.Constant) and not isinstance(parents.get(node), (ast.Expr, ast.JoinedStr)):
            if type(node.value) is bool:
                add("constant", node, repr(not node.value), 2)
            elif type(node.value) is int:
                add("constant", node, repr(node.value + 1), 4)
        if isinstance(node, ast.Raise) and node.exc is not None:
            add("raise-removed", node, "pass", 5)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            add("call-removed", node, "pass", 3)
        if isinstance(node, ast.Return) and isinstance(node.value, (ast.Name, ast.Call, ast.BinOp)):
            add("return-none", node, "return None", 2)
        if isinstance(node, ast.Call) and len(node.args) >= 2 and not any(isinstance(a, ast.Starred) for a in node.args[:2]):
            one, two = node.args[:2]
            if src(one) != src(two):
                a, b = span(one)[0], span(two)[1]
                gap = data[span(one)[1]:span(two)[0]].decode()
                inside, stmt = where(node)
                if not quiet(node):
                    found.append(dict(file=name, line=one.lineno, stmt=stmt or node.lineno, inside=inside, kind="swap",
                                      start=a, end=b, old=data[a:b].decode(), new=src(two) + gap + src(one), decides=decides(node)))
    return found


def parses(path, c):
    data = path.read_bytes()
    try:
        ast.parse(data[:c["start"]] + c["new"].encode() + data[c["end"]:])
        return True
    except SyntaxError:
        return False


CYCLE = ("raise-removed", "negate", "bound", "constant", "call-removed", "negate", "bool", "raise-removed", "constant",
         "bound", "return-none", "swap")


def dealt(pool):
    """The shuffled `pool` dealt kind by kind in `CYCLE`'s turn, each kind's decisive lines before its others."""
    queues = defaultdict(list)
    for c in sorted(pool, key=lambda c: not c["decides"]):
        queues[c["kind"]].append(c)
    out = []
    while any(queues.values()):
        for kind in CYCLE:
            if queues[kind]:
                out.append(queues[kind].pop(0))
    return out


def load(cov):
    """(file, line) -> set of tests; and test -> seconds."""
    reach = defaultdict(set)
    for path in Path(cov).iterdir():
        if not path.name.isdigit():
            continue
        test = ""
        for row in path.read_text("utf-8", "replace").splitlines():
            if row.startswith("T "):
                test = row[2:]
            elif test and ":" in row:
                reach[row].add(test)
    seconds = {}
    for row in (Path(cov) / "times").read_text().splitlines():
        test, took = json.loads(row)
        seconds[test] = took
    failed = Path(cov) / "failed"
    bad = set(failed.read_text().splitlines()) if failed.exists() else set()
    return reach, seconds, bad


def draw(args):
    rng = random.Random(args.seed)
    root = Path(args.src) / "src/tessr"
    reach, _, _ = load(args.cov)
    pools = {}
    for package in PACKAGES:
        for path in sorted((root / package).glob("*.py")):
            name = f"{package}/{path.name}"
            if name in SKIP:
                continue
            pool = candidates(path, name)
            rng.shuffle(pool)
            pool = dealt(pool)
            if pool:
                pools[name] = pool
    # evenly over files with a square-root share for size, at least 4 each
    sizes = {n: max(1, len(p)) ** 0.5 for n, p in pools.items()}
    total = sum(sizes.values())
    chosen = []
    for name, pool in pools.items():
        quota = max(4, round(args.count * sizes[name] / total))
        seen_lines = set()
        for c in pool:
            if quota == 0:
                break
            if (c["line"], c["kind"]) in seen_lines or not parses(root / name, c):
                continue
            seen_lines.add((c["line"], c["kind"]))
            c["reached"] = len(reach.get(f"{name}:{c['stmt']}", set()) | reach.get(f"{name}:{c['line']}", set()))
            chosen.append(c)
            quota -= 1
    rng.shuffle(chosen)
    for i, c in enumerate(chosen):
        c["id"] = i
    Path(args.out).write_text(json.dumps(chosen, indent=1))
    print(f"seed {args.seed}: {len(chosen)} mutants over {len(pools)} files, "
          f"{sum(len(p) for p in pools.values())} candidates")


def tests_for(c, reach, seconds, bad, uses, limit):
    name = c["file"]
    tests = set(reach.get(f"{name}:{c['stmt']}", ())) | set(reach.get(f"{name}:{c['line']}", ()))
    if not c["inside"]:
        # a module-level statement runs at every import: the tests that reach a line naming what it binds
        named = uses(c)
        if named:
            narrower = set().union(*(reach.get(u, set()) for u in named))
            tests = narrower or tests
    tests = {t for t in tests if t in seconds and t not in bad}
    stem = Path(name).stem
    def rank(t):
        file = t.partition("::")[0].rsplit("/", 1)[1]
        return (0 if file.startswith(f"test_{stem}") else 1, seconds[t])
    order = sorted(tests, key=rank)
    # interleave: the module's own tests first, spread over test files, within a time budget
    by_file = defaultdict(list)
    for t in order:
        by_file[t.partition("::")[0]].append(t)
    out, spent, queues = [], 0.0, list(by_file.values())
    while queues and spent < limit:
        for q in list(queues):
            t = q.pop(0)
            out.append(t)
            spent += seconds[t]
            if not q:
                queues.remove(q)
            if spent >= limit:
                break
    return out, len(tests)


def module_uses(root):
    texts = {}
    for package in root.iterdir():
        if package.is_dir():
            for p in package.glob("*.py"):
                texts[f"{package.name}/{p.name}"] = p.read_text("utf-8").splitlines()
    def uses(c):
        lines = texts[c["file"]]
        found = re.match(r"\s*([A-Za-z_]\w*)\s*(?::[^=]+)?=", lines[c["stmt"] - 1])
        if not found:
            return []
        word = re.compile(rf"\b{found[1]}\b")
        return [f"{n}:{i}" for n, rows in texts.items() for i, row in enumerate(rows, 1)
                if word.search(row) and not (n == c["file"] and i == c["stmt"])]
    return uses


def run(args):
    """Passes over the mutants not yet killed, each with the reaching tests no earlier pass ran, until none is left or
    `--until`; the coverage is read again at each pass, so a run may start before the coverage has ended."""
    mutants = json.loads(Path(args.mutants).read_text())
    copies = sorted(p for p in Path(args.copies).iterdir() if p.is_dir())[args.first:args.first + args.jobs]
    uses = module_uses(copies[0] / "src/tessr")
    lock, stamp = threading.Lock(), [int(time.time()) - 10_000_000]
    over = lambda: args.until and time.strftime("%H:%M", time.gmtime()) >= args.until
    while not over():
        final, ran = set(), defaultdict(set)
        if Path(args.out).exists():
            for r in map(json.loads, Path(args.out).read_text().splitlines()):
                ran[r["id"]].update(r["ran"])
                if r["verdict"] != "survived":
                    final.add(r["id"])
        reach, seconds, bad = load(args.cov)
        todo = []
        for m in mutants:
            if m["id"] in final or (args.only and str(m["id"]) not in args.only.split(",")):
                continue
            tests, total = tests_for(m, reach, seconds, bad | ran[m["id"]], uses, args.budget)
            if tests:
                todo.append((m, tests, total + len(ran[m["id"]])))
        todo.sort(key=lambda t: len(ran[t[0]["id"]]))
        print(f"-- pass: {len(todo)} mutants to run, {len(final)} settled", flush=True)
        if not todo:
            if args.once:
                return
            time.sleep(15)
            continue
        begun_pass = time.time()

        def work(copy):
            while True:
                with lock:
                    if not todo or over() or (time.time() - begun_pass > args.renew):
                        return
                    m, tests, total = todo.pop(0)
                    stamp[0] += 2
                    mark = stamp[0]
                target = copy / "src/tessr" / m["file"]
                kept = target.read_bytes()
                assert kept[m["start"]:m["end"]].decode() == m["old"], m
                target.write_bytes(kept[:m["start"]] + m["new"].encode() + kept[m["end"]:])
                os.utime(target, (mark, mark))  # a time of its own, so no stale bytecode is ever read
                scratch = Path(args.scratch) / f"m{m['id']}"
                begun = time.time()
                env = {k: v for k, v in os.environ.items() if not k.startswith("MUTCOV")}
                proc = subprocess.Popen([args.python, "-m", "pytest", "-x", "-q", "--tb=line", "-p", "no:cacheprovider",
                                         "--basetemp", str(scratch), *(["-n", "3"] if len(tests) > 8 else []), *tests],
                                        cwd=copy, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        start_new_session=True)
                row = dict(id=m["id"], file=m["file"], line=m["line"], kind=m["kind"], old=m["old"][:200],
                           new=m["new"][:200], reaching=total, ran=tests)
                try:
                    said = proc.communicate(timeout=args.limit)[0].decode("utf-8", "replace")
                    row["exit"] = proc.returncode
                    row["verdict"] = "survived" if proc.returncode in (0, 5) else "killed"
                    row["said"] = [l[:300] for l in said.splitlines()
                                   if l.startswith(("FAILED", "ERROR", "E ")) or " passed" in l or "rror: " in l][:8]
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    row["verdict"] = "timeout"
                target.write_bytes(kept)
                os.utime(target, (mark + 1, mark + 1))
                row["seconds"] = round(time.time() - begun, 1)
                subprocess.run(["pkill", "-9", "-f", str(scratch) + "/"])
                shutil.rmtree(scratch, ignore_errors=True)
                with lock:
                    with open(args.out, "a") as out:
                        out.write(json.dumps(row) + "\n")
                    print(time.strftime("%H:%M:%S", time.gmtime()), row["verdict"], m["id"], f"{m['file']}:{m['line']}",
                          m["kind"], row["seconds"], f"{len(tests)}/{total}", flush=True)
        threads = [threading.Thread(target=work, args=(c,)) for c in copies]
        [t.start() for t in threads]
        [t.join() for t in threads]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("verb", choices=("draw", "run"))
    for flag in ("src", "cov", "out", "mutants", "copies", "scratch", "python", "until", "only"):
        p.add_argument(f"--{flag}")
    p.add_argument("--seed", type=int, default=20261223)
    p.add_argument("--count", type=int, default=340)
    p.add_argument("--first", type=int, default=0)
    p.add_argument("--renew", type=float, default=240)
    p.add_argument("--once", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--limit", type=float, default=90)
    p.add_argument("--budget", type=float, default=30)
    a = p.parse_args()
    {"draw": draw, "run": run}[a.verb](a)
