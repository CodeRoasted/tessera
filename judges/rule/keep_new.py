"""SCRATCH."""
from __future__ import annotations
import re, shutil, tempfile, time, tomllib
from pathlib import Path
from ..config.config import REGISTRIES_FILE
from ..foundation.gitio import Git, scope_repository
from ..documents import address as grammar, rows
from ..registries import ledger
from . import identity
ZERO = "0" * 40
SECONDS = 60.0
QUIET = ("--quiet", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance", "--no-write-commit-graph")

class Unproven(Exception): ...

def _run(g, until, *argv, stdin=None):
    import subprocess, os, signal
    from ..foundation import gitio
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "GIT_DIR": str(g), "GIT_NO_LAZY_FETCH": "1"}
    env["PATH"] = gitio.Git(g)._env.get("PATH", env.get("PATH", ""))
    if "scope" in argv:
        at = argv.index("scope"); argv = (*argv[:at], "--end-of-options", "tessera-scope", *argv[at+1:])
    p = subprocess.Popen(["git", *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
    try:
        out, err = p.communicate(stdin, timeout=max(0.1, until - time.monotonic()))
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.communicate()
        raise Unproven("{s}'s history takes longer to read than fix waits (60 s)")
    if p.returncode:
        from .scopes import first_error
        raise Unproven("{s}'s history cannot be read whole (" + first_error(err) + ")")
    return out

def prove(clone: Git, view, url: str, wanted):
    """{address: None when proven, else why}"""
    home = clone.git_dir() / "tessera/histories"
    shutil.rmtree(home, ignore_errors=True); home.mkdir()
    root = Path(tempfile.mkdtemp(dir=home))
    until = time.monotonic() + SECONDS
    try:
        return _prove(root, until, view, url, wanted)
    except Unproven as why:
        return {a: str(why).replace("{s}", view.scope) for a in wanted}
    finally:
        shutil.rmtree(root)

def _toml(b):
    try: return tomllib.loads(b.decode())
    except ValueError: return {}

def _locators(git, head, number):
    commits = git.check("rev-list", head).text.split()
    found = git.read_paths([f"{c}:entries" for c in commits])
    return {row.locator for d in found.values() if d for row in ledger.parse_entries(d) or () if row.number == number and row.locator}

def OLD(root, until):
    return b"2.34" in _run(root, until, "version")

def _prove(root, until, view, url, wanted):
    _run(root, until, "init", "-q", "--bare", str(root))
    _run(root, until, "config", "remote.tessera-scope.url", url)
    _run(root, until, "fetch", *QUIET, "--update-shallow", *([] if OLD(root, until) else ["--filter=blob:none"]), "scope", f"+{view.tip}:refs/tessera/tip")
    if _run(root, until, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise Unproven("{s}'s history cannot be read whole (its remote is a shallow clone)")
    before = view.git.refs("refs/tessera/previous/tessera/tip").get("refs/tessera/previous/tessera/tip")
    commits = set(_run(root, until, "rev-list", "refs/tessera/tip").decode().split())
    if before is not None and before not in commits:
        raise Unproven("{s}'s history was rewritten after " + before[:12])
    plan = {}
    for a in wanted:
        parsed = grammar.parse(a); reg = view.registry_of(parsed.prefix)
        paths = set()
        entry = view.judgement(reg).entries[parsed.number]
        if entry.path: paths.add(entry.path)
        folders = {reg.path}
        confs = sorted({o[0] for _, _, o, n in _edges(root, until, [])} | {n[0] for _, _, o, n in _edges(root, until, [])} - {None}, key=str)
        confs = [c for c in confs if c]
        _bring(root, until, confs)
        head = view.judgement(reg).head
        prefixes = {parsed.prefix, *(ledger.former_of(reg.prefix, head.prefixes) if head else ())}
        keys = {entry.key}
        for c in _all(root, until, confs).values():
            for r in _toml(c).get("registries", {}).values():
                if r.get("prefix") in prefixes: folders.add(r["storage"]["path"])
        for loc in _locators(view.git, view.refs.get(reg.key), parsed.number):
            keys.add(loc.removeprefix(rows.LOCATOR_MARK) if loc else loc)
            paths |= {f"{folder}/{loc}" for folder in folders}
        if reg.is_file: paths = folders
        while True:
            edges = _edges(root, until, sorted(paths)); more = set()
            for parent, commit, o, n in edges:
                if any(o[1:]) != any(n[1:]) and parent:
                    gone, came = (o, None) if any(o[1:]) else (None, n)
                    raw = _run(root, until, "diff-tree", "-r", "-M100%", "--raw", "--no-abbrev", "-z", parent, commit).decode().split("\0")
                    for k, f in enumerate(raw):
                        if re.match(r":.* R100$", f):
                            if raw[k+1] in paths and gone: more.add(raw[k+2])
                            if raw[k+2] in paths and came: more.add(raw[k+1])
            if more <= paths: break
            paths |= more
        plan[a] = (parsed, reg, edges, prefixes, keys)
    blobs = {b for _, _, e, _, _ in plan.values() for _, _, o, n in e for b in (*o, *n) if b}
    _bring(root, until, blobs)
    cache = {}
    def read(b):
        return cache[b]
    for b, data in _all(root, until, blobs).items(): cache[b] = data
    spec = f"{view.tip}:{REGISTRIES_FILE}"
    now = tomllib.loads(view.git.read_paths([spec])[spec].decode())
    return {a: _one(view, a, parsed, reg, edges, read, now, prefixes, keys) for a, (parsed, reg, edges, prefixes, keys) in plan.items()}


def _all(root, until, blobs):
    out = _run(root, until, "cat-file", "--batch", stdin="".join(b + "\n" for b in sorted(blobs)).encode())
    got, at = {}, 0
    while at < len(out):
        end = out.index(b"\n", at); head = out[at:end].decode().split()
        if head[-1] == "missing": raise Unproven("{s}'s history cannot be read whole (an object of it is missing)")
        n = int(head[2]); got[head[0]] = out[end+1:end+1+n]; at = end + n + 2
    return got

def _bring(root, until, blobs):
    have = set(_run(root, until, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").decode().split())
    lacking = [b for b in blobs if b not in have]
    if lacking:
        _run(root, until, "-c", "fetch.negotiationAlgorithm=noop", "fetch", *QUIET, "--filter=blob:none", "--stdin",
             "scope", stdin="".join(b + "\n" for b in lacking).encode())


def _edges(root, until, paths):
    """(parent, commit, state of the parent, state of the commit); a state is the blob of the configuration, then of each path"""
    lines = [l.split() for l in _run(root, until, "log", "--full-history", "--format=tformat:%H %P", "refs/tessera/tip", "--",
                                     REGISTRIES_FILE, *paths).decode().splitlines()]
    commits = sorted({c for l in lines for c in l})
    w = len(paths) + 1
    state = {}
    names = (REGISTRIES_FILE, *paths)
    raw = _run(root, until, "log", "-m", "--root", "--raw", "--no-abbrev", "--no-renames", "--full-history", "--topo-order", "--reverse", "--format=C%H", "refs/tessera/tip", "--", *names).decode()
    now = {}; cur = None
    for l in raw.splitlines():
        if l.startswith("C"): cur = l[1:].split()[0]
        elif l.startswith(":"):
            f = l.split("\t"); p = f[0].split()
            now.setdefault(cur, {})[f[1]] = (None if set(p[2]) == {"0"} else p[2], None if set(p[3]) == {"0"} else p[3])
    order = _run(root, until, "rev-list", "--topo-order", "--reverse", "--parents", "refs/tessera/tip").decode().splitlines()
    full = {}
    for l in order:
        c, *ps = l.split(); base = dict(full[ps[0]]) if ps else dict.fromkeys(names)
        for q, (o, n) in now.get(c, {}).items(): base[q] = n
        full[c] = base
    for c in commits: state[c] = tuple(full[c][q] for q in names)
    none = (None,) * w
    return [(p, l[0], state[p] if p else none, state[l[0]]) for l in lines for p in (l[1:] or [None])]


def _one(view, a, parsed, reg, edges, read, now, prefixes, keys):
    def facts(c):
        return [(c.get("project", {}).get("slugs"), {k: (r.get("storage") or {}).get(k) for k in ("kind", "path", "file_name")}, r.get("document"), r.get("rows"))
                for r in c.get("registries", {}).values() if r.get("prefix") in prefixes]
    def held(b):
        return facts(_toml(read(b))) if b else []
    today = facts(now)
    declared = {}
    nodes = {}; twice = []; extra = set()
    def versions(state):
        c = state[0]
        if c not in declared: declared[c] = held(c)
        if not declared[c]: return []
        out = [b for b in state[1:] if b]
        if out and declared[c] != today: raise Unproven(f"{parsed.entry_id} stood under another storage or form")
        for b in out:
            if b not in nodes:
                datas = [read(b)]
                if reg.is_file:
                    table = rows.read_rows(datas[0], reg.rows, reg.prefix, list(reg.peers), reg.slugs, tuple(prefixes))
                    datas = [datas[0][r.start:r.end] for r in (*table.rows, *table.duplicates) if r.key in keys]
                found = []
                for data in datas:
                    many = [n for n in identity.node_table(data, parsed.entry_id, reg.form, reg.slugs, row=reg.is_file).nodes if n.address == a]
                    if len(many) > 1: found += many; continue
                    found += [n for n in identity.node_facts(view.git, data, parsed.entry_id, reg) or [] if n.address == a]
                nodes[b] = found[0] if len(found) == 1 else None
                if len(found) > 1: twice.append(b); extra.update(n.title for n in found)
        return [b for b in out if nodes[b]]
    try:
        pairs = [(o, n) for _, _, p, c in edges for os, ns in ((versions(p), versions(c)),) for o in os for n in ns]
    except Unproven as why:
        return str(why)
    live = {b: n for b, n in nodes.items() if n}
    if not live and not twice:
        return f"its history holds no section at {a}"
    steps = view.trail().steps
    left = {(s.source_title, s.body) for s in steps if s.source == a and s.target != a}
    conf = {(s.source_title, s.target_title, s.body) for s in steps if s.source == a and s.target == a}
    par = {b: b for b in live}
    def root(x):
        while par[x] != x: x = par[x]
        return x
    for o, n in pairs:
        x, y = live[o], live[n]
        if (x.title, x.rooted_body) != (y.title, y.rooted_body) and (x.title, x.body) in left: continue
        if x.title == y.title or (x.rooted_body == y.rooted_body and not x.empty) or (x.title, y.title, x.body) in conf:
            par[root(o)] = root(n)
    if twice or len({root(b) for b in live}) > 1:
        return f"more than one section stood at {a} (" + ", ".join(f'"{t}"' for t in sorted({n.title for n in live.values()} | extra)) + ")"
    for s in steps:
        if s.source == a != s.target and s.body is None and len({n.body for n in live.values() if n.title == s.source_title}) > 1:
            return f'its line does not say which "{s.source_title}" left {a}'
    had = {n.title for n in live.values()}
    while (more := {t2 for t1, t2, _ in conf if t1 in had}) - had: had |= more
    if not {t for t, _ in left} & had:
        return f"no line of it names the section that stood at {a}"
    return None
