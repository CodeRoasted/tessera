"""A small mutation tool for one package of this repository: it draws mutants evenly over the package's files, the
lines that decide a verdict, a number, a refusal or an exit code first, applies one at a time in a private copy of the
tree, and runs only the tests a coverage pass saw reach the mutated lines.

    mutate.py draw  --tree T --package src/tessr/citations --coverage COV --seed N --each K > mutants.json
    mutate.py run   --tree T --coverage COV --durations D.tsv --workers W --budget S --scratch DIR mutants.json out.jsonl

COV holds one file per test: a first line `#<node id>`, then `<file>:<line>` for each line the test reached."""
import argparse, ast, collections, json, os, random, re, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

CMP = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">"), ast.Eq: ("==", "!="),
       ast.NotEq: ("!=", "=="), ast.In: ("in", "not in"), ast.NotIn: ("not in", "in"), ast.Is: ("is", "is not"),
       ast.IsNot: ("is not", "is")}
DECIDES = re.compile(r"\b[EWI]-[A-Z]+-[A-Z]+|Refus|Finding|finding|raise |refus|verdict|exit|count|len\(|number|\bcode\b")


def offsets(data):
    starts, at = [0], 0
    for line in data.splitlines(keepends=True):
        at += len(line)
        starts.append(at)
    return starts


def candidates(path):
    data = path.read_bytes()
    starts, tree = offsets(data), ast.parse(data)
    found = []
    span = lambda n: (starts[n.lineno - 1] + n.col_offset, starts[n.end_lineno - 1] + n.end_col_offset)
    text = lambda n: data[slice(*span(n))].decode()

    def add(kind, node, new, stmt, func, where=None):
        a, b = where or span(node)
        old = data[a:b].decode()
        if old == new:
            return
        head = stmt.test if isinstance(stmt, (ast.If, ast.While)) else stmt
        context = text(stmt) if not isinstance(stmt, (ast.For, ast.With, ast.Try, ast.While)) else text(head)
        found.append(dict(file=path.name, kind=kind, start=a, end=b, old=old, new=new, line=node.lineno,
                          last=node.end_lineno, stmt=stmt.lineno, func=func,
                          decides=len(context) < 1500 and bool(DECIDES.search(context)),
                          name=stmt.targets[0].id if not func and isinstance(stmt, ast.Assign)
                          and isinstance(stmt.targets[0], ast.Name) else None))

    def visit(node, stmt, func):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            func = node.name if isinstance(node, ast.FunctionDef) else func
        if isinstance(node, ast.stmt):
            stmt = node
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                return
        tests = [node.test] if isinstance(node, (ast.If, ast.While, ast.IfExp)) else (
            node.ifs if isinstance(node, ast.comprehension) else [])
        for test in tests:
            if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
                add("negate", test, f"(not ({text(test)}))", stmt, func)
        if isinstance(node, ast.Compare):
            left = node.left
            for op, right in zip(node.ops, node.comparators):
                a, b = span(left)[1], span(right)[0]
                was, now = CMP[type(op)]
                gap = data[a:b].decode()
                if gap.count(was) == 1:
                    add("bound" if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) else "negate", node,
                        gap.replace(was, now), stmt, func, (a, b))
                left = right
        if isinstance(node, ast.BoolOp):
            a, b = span(node.values[0])[1], span(node.values[1])[0]
            gap, (was, now) = data[a:b].decode(), (("and", "or") if isinstance(node.op, ast.And) else ("or", "and"))
            if gap.count(was) == 1 and len(node.values) == 2:
                add("negate", node, f"({text(node.values[0])}{gap.replace(was, now)}{text(node.values[1])})", stmt, func)
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, bool):
                add("constant", node, str(not v), stmt, func)
            elif isinstance(v, int):
                add("constant", node, str(v + 1), stmt, func)
            elif isinstance(v, str) and re.fullmatch(r"[EWI]-[A-Z-]+", v):
                add("constant", node, repr(v + "X"), stmt, func)
        if isinstance(node, ast.Raise) or (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)):
            add("removed", node, "pass", stmt, func)
        if isinstance(node, ast.Call) and len(node.args) >= 2 and not any(
                isinstance(x, ast.Starred) for x in node.args[:2]) and not (
                isinstance(node.func, ast.Name) and node.func.id in ("isinstance",)):
            x, y = node.args[:2]
            between = data[span(x)[1]:span(y)[0]].decode()
            add("swap", node, text(y) + between + text(x), stmt, func, (span(x)[0], span(y)[1]))
        for name, value in ast.iter_fields(node):
            if name in ("annotation", "returns", "format_spec"):
                continue
            for child in value if isinstance(value, list) else [value]:
                if isinstance(child, ast.AST):
                    visit(child, stmt, func)

    visit(tree, tree.body[0], None)
    return found


def compiles(path, m):
    data = path.read_bytes()
    try:
        compile(data[:m["start"]] + m["new"].encode() + data[m["end"]:], path.name, "exec")
        return True
    except SyntaxError:
        return False


def coverage(folder):
    reach = collections.defaultdict(set)
    for f in Path(folder).iterdir():
        lines = f.read_text().splitlines()
        test = next(x for x in lines if x[0] == "#")[1:]
        for x in lines:
            if x[0] != "#":
                name, n = x.rsplit(":", 1)
                reach[name, int(n)].add(test)
    return reach


def draw(a):
    rng = random.Random(a.seed)
    print(f"seed {a.seed}", file=sys.stderr)
    chosen, spare = [], []
    for path in sorted((Path(a.tree) / a.package).glob("*.py")):
        every = candidates(path) if path.stat().st_size and path.name != "__init__.py" else []
        rng.shuffle(every)
        kinds, lines, picked = collections.Counter(), collections.Counter(), []
        pool = {True: [m for m in every if m["decides"]], False: [m for m in every if not m["decides"]]}
        while len(picked) < a.each and (pool[True] or pool[False]):
            side = bool(pool[True]) and (len(picked) % 4 != 3 or not pool[False])
            m = min(pool[side], key=lambda m: (lines[m["line"]], kinds[m["kind"]]))  # one per line, kinds in turn
            pool[side].remove(m)
            if not compiles(path, m):
                continue
            kinds[m["kind"]] += 1
            lines[m["line"]] += 1
            picked.append(m)
        print(f"{path.name}: {len(every)} candidates, {len(picked)} drawn", file=sys.stderr)
        chosen += picked
    for i, m in enumerate(chosen):
        m["id"] = i
    json.dump(chosen, sys.stdout, indent=0)


def tests_for(m, reach, tree, package, durations, budget, sources):
    lines = list(range(m["line"], m["last"] + 1))
    hit = set().union(*(reach.get((m["file"], n), ()) for n in lines)) or reach.get((m["file"], m["stmt"]), set())
    if m["name"]:  # a module-level constant: the tests that reach a line naming it
        hit = set()
        for path in (Path(tree) / package).glob("*.py"):
            for n, line in enumerate(path.read_text().splitlines(), 1):
                if re.search(rf"\b{m['name']}\b", line) and (path.name, n) != (m["file"], m["line"]):
                    got = reach.get((path.name, n), set())
                    hit |= got if len(got) < 0.97 * a_total(reach) else set()
    hit = {t for t in hit if durations.get(t, ("",))[0] == "passed"}
    module = m["file"][:-3]
    near = m["codes"]
    func = m["funclines"]

    def worth(t):
        source = sources.setdefault(t.split("::")[0], None) or ""
        if not source:
            source = sources[t.split("::")[0]] = (Path(tree) / t.split("::")[0]).read_text()
        w = 1.0 + sum(t in reach.get((m["file"], n), ()) for n in func) / max(1, len(func)) * 2
        w += 3 * (f"/test_{module}" in t) + 4 * any(c in source for c in near)
        w += 6 * bool(m["func"] and re.search(rf"\b{m['func']}\b", source))
        return w / (durations[t][1] + 0.4)
    ranked, chosen, spent, files = sorted(hit, key=lambda t: (-worth(t), t)), [], 0.0, collections.Counter()  # noqa: F841
    for t in ranked:
        cost = durations[t][1] + 0.15
        if spent + cost <= budget or not chosen:
            chosen.append(t)
            spent += cost
    return chosen, len(hit), spent


_total = []
def a_total(reach):
    if not _total:
        _total.append(len(set().union(*reach.values())))
    return _total[0]


def end_processes(mark):
    for p in Path("/proc").iterdir():
        if p.name.isdigit() and int(p.name) != os.getpid():
            try:
                if mark.encode() in (p / "environ").read_bytes():
                    os.kill(int(p.name), signal.SIGKILL)
            except (OSError, ValueError):
                pass


def run_one(copy, package, m, tests, limit):
    target = copy / package / m["file"]
    original = target.read_bytes()
    base = Path("/dev/shm") / f"mut-{copy.name}"
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["MUT_COPY"] = f"copy-{copy.name}|"  # no path: the suite's read audit charges a test for one
    began = time.time()
    try:
        target.write_bytes(original[:m["start"]] + m["new"].encode() + original[m["end"]:])
        for stale in (target.parent / "__pycache__").glob(target.stem + ".*"):
            stale.unlink()
        log = open(f"{copy}.log", "w+")  # a file, never a pipe: a daemon a test left holds a pipe open for good
        proc = subprocess.Popen([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "--tb=line",
                                 "--basetemp", str(base), *tests], cwd=copy, env=env, start_new_session=True,
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            proc.wait(timeout=limit)
            out = Path(log.name).read_text(errors="replace")
            state = {0: "survived", 1: "killed"}.get(proc.returncode, "invalid")
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            state, out = "endless", Path(log.name).read_text(errors="replace")
        end_processes(f"mut-{copy.name}/")
        end_processes(f"MUT_COPY=copy-{copy.name}|")
        proc.wait()
    finally:
        target.write_bytes(original)
        for stale in (target.parent / "__pycache__").glob(target.stem + ".*"):
            stale.unlink()
        shutil.rmtree(base, ignore_errors=True)
    by = re.findall(r"^(?:FAILED|ERROR) (.*)", out, re.M)
    return dict(state=state, seconds=round(time.time() - began, 1), by=by[:1], code=proc.returncode,
                tail=out[-300:] if state != "survived" and not by else "")


def run(a):
    reach = coverage(a.coverage)
    durations = {}
    for row in Path(a.durations).read_text().splitlines():
        t, outcome, seconds = row.rsplit("\t", 2)
        if durations.get(t, ("passed",))[0] == "passed":
            slow = 25 if "test_scopes_names" in t else 6 if re.search("test_(scopes|scanpool)", t) else 0  # set-up, unmeasured
            durations[t] = (outcome, float(seconds) + slow)
    mutants = json.loads(Path(a.mutants).read_text())
    done = {json.loads(x)["id"] for x in Path(a.out).read_text().splitlines()} if Path(a.out).exists() else set()
    if a.only:
        mutants = [m for m in mutants if str(m["id"]) in a.only.split(",")]
    killers = {}
    if a.prior:
        for row in map(json.loads, Path(a.prior).read_text().splitlines()):
            if row["state"] == "killed" and row["by"]:
                killers[row["id"]] = row["by"][0].split(" - ")[0]
    random.Random(1).shuffle(mutants)
    queue, lock, sources = collections.deque(m for m in mutants if m["id"] not in done), threading.Lock(), {}
    trees = {}
    for m in mutants:
        source = trees.setdefault(m["file"], (Path(a.tree) / a.package / m["file"]).read_text())
        if (m["file"], "ast") not in trees:
            trees[m["file"], "ast"] = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)]
        inside = [n for n in trees[m["file"], "ast"] if n.lineno <= m["line"] <= n.end_lineno]
        body = max(inside, key=lambda n: n.lineno) if inside else None
        m["funclines"] = list(range(body.lineno, body.end_lineno + 1)) if body else []
        rows = source.splitlines()[max(0, m["line"] - 12):m["line"] + 12]
        m["codes"] = set(re.findall(r"E-[A-Z]+-[A-Z]+", "\n".join(rows)))

    def work(i):
        copy = Path(a.scratch) / f"w{a.tag}{i}"
        if not copy.exists():
            shutil.copytree(a.tree, copy, symlinks=True)
        while True:
            with lock:
                if not queue or time.time() > a.until:
                    return
                m = queue.popleft()
                tests, reached, spent = tests_for(m, reach, a.tree, a.package, durations, a.budget, sources)
            if killers.get(m["id"]):
                tests = [killers[m["id"]], *(t for t in tests if t != killers[m["id"]])]
            if tests:
                result = run_one(copy, a.package, m, tests, 45 + 4 * spent)
            else:
                result = dict(state="unreached", seconds=0, by=[])
            row = {**{k: m[k] for k in ("id", "file", "line", "func", "kind", "old", "new")}, "ran": len(tests),
                   "reached": reached, **result}
            with lock, open(a.out, "a") as f:
                f.write(json.dumps(row) + "\n")

    threads = [threading.Thread(target=work, args=(i,)) for i in range(a.workers)]
    [t.start() for t in threads]
    [t.join() for t in threads]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    for name, call in (("draw", draw), ("run", run)):
        s = sub.add_parser(name)
        s.set_defaults(call=call)
        s.add_argument("--tree", required=True)
        s.add_argument("--package", default="src/tessr/citations")
        s.add_argument("--coverage", required=True)
        if name == "draw":
            s.add_argument("--seed", type=int, required=True)
            s.add_argument("--each", type=int, default=16)
        else:
            s.add_argument("--durations", required=True)
            s.add_argument("--workers", type=int, default=4)
            s.add_argument("--budget", type=float, default=40, help="seconds of baseline test time per mutant")
            s.add_argument("--scratch", required=True)
            s.add_argument("--tag", default="")
            s.add_argument("--only")
            s.add_argument("--prior", help="an earlier out.jsonl: a mutant it killed runs that test first")
            s.add_argument("--until", type=float, default=float("inf"))
            s.add_argument("mutants")
            s.add_argument("out")
    a = p.parse_args()
    a.call(a)
