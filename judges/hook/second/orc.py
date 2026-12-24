"""My oracle, from AC-74 and ADR-8.2 alone: HEAD is judged as a second staged tree (an index of its own), never by the code under test's reading of a base."""
import os, re, json, subprocess, sys, tomllib, shutil, tempfile
from pathlib import Path
SRC = os.environ.get("SRC", "/home/user/lab/trials/verdict9/src-new/src"); sys.path.insert(0, SRC)
from tessr.engine.service import Service
from tessr.config import wildmatch
from tessr.foundation.errors import CATALOG
T = os.environ.get("TD", "/home/user/lab/trials/verdict9/fz")
REG, IGN, MOV = ".tessera/registries.toml", ".tessera/ignore.toml", ".tessera/moves"
CITE, LINK = "E-CITE-", "E-LINK-"
STOP = ("E-CONFIG", "E-CHECK-LEDGER", "E-CHECK-DECLARE", "E-CHECK-FORM", "E-CHECK-RELOCATE", "E-CHECK-BUMP", "E-CHECK-START", "E-CHECK-BASELINE", "E-CHECK-SHALLOW")
class R:
    def __init__(s, files, remote=False, name="z"):
        s.root = Path(tempfile.mkdtemp(prefix=name + "-", dir=T)); s.p = s.root / "r"; s.p.mkdir(); s.n = 0
        s.env = {**os.environ, "HOME": str(s.root), "XDG_RUNTIME_DIR": str(s.root), "PYTHONPATH": SRC,
                 **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "a"), ("EMAIL", "a@b"))}}
        os.environ.update(s.env); s.remote = remote
        s.git("init", "-q", "-b", "main")
        if remote: subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(s.root / "o.git")], check=True); s.git("remote", "add", "origin", str(s.root / "o.git"))
        s.write(files); s.commit("0"); s.push()
        q = s.t("setup", "converge"); assert q.returncode == 0, q.stdout + q.stderr
        s.commit("1"); s.push(); s.t("system", "engine", "stop")
    def push(s):
        if s.remote: s.git("push", "-q", "-u", "origin", "HEAD:main"); s.git("fetch", "-q", "origin"); s.git("remote", "set-head", "origin", "main")
    def git(s, *a, ok=True, env=None, inp=None):
        s.n += 1; d = f"2026-01-01T00:{s.n//60%60:02}:{s.n%60:02}Z"
        r = subprocess.run(["git", *a], cwd=s.p, env={**s.env, "GIT_AUTHOR_DATE": d, "GIT_COMMITTER_DATE": d, **(env or {})}, capture_output=True, text=True, input=inp)
        if ok and r.returncode: raise RuntimeError(f"{a}: {r.stdout}{r.stderr}")
        return r.stdout.strip() if ok else r
    def t(s, *a): return subprocess.run([sys.executable, "-m", "tessr", *a], cwd=s.p, env=s.env, capture_output=True, text=True)
    def write(s, files):
        for p, t in files.items():
            f = s.p / p
            if t is None:
                if f.exists(): f.unlink()
            else: f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
    def read(s, p): f = s.p / p; return f.read_text() if f.is_file() else None
    def commit(s, m): s.git("add", "-A"); s.git("commit", "-q", "--no-verify", "--allow-empty", "-m", m)
    @property
    def svc(s):
        if not hasattr(s, "_svc"): s._svc = Service(s.p)
        return s._svc
    def check(s, tree="staged", changed=False, index=None, **k):
        s.svc.begin_operation(); return s.svc.check(tree, changed, index, **k)
    def show(s, rev, p): r = s.git("show", f"{rev}:{p}", ok=False); return r.stdout if r.returncode == 0 else None
    def close(s): s.t("system", "engine", "stop"); shutil.rmtree(s.root, ignore_errors=True)
    # ---- the base, as a staged tree of its own on this branch
    def base(s, neutral, swap={}, history=True):
        idx = str(s.root / "idx"); Path(idx).unlink(missing_ok=True); e = {"GIT_INDEX_FILE": idx}
        s.git("read-tree", "HEAD", env=e)
        for p, t in ({"zz-neutral.bin": "n\n"} if neutral else {}).items() | swap.items():
            if t is None: s.git("rm", "-q", "--cached", "--ignore-unmatch", p, env=e); continue
            o = s.git("hash-object", "-w", "--stdin", inp=t); s.git("update-index", "--add", "--cacheinfo", f"100644,{o},{p}", env=e)
        m = s.p / ".git/MERGE_HEAD"; h = m.read_bytes() if m.exists() else None
        if h: m.unlink()
        try: return s.check("staged", False, idx, history=history)
        finally:
            if h: m.write_bytes(h)
def path_of(e, tracked):
    """the file a finding stands in, None for a ref"""
    loc = e["location"].split("#")[0] if e["location"].split("#")[0] in tracked else e["location"]
    for cut in range(3):
        if loc in tracked: return loc
        loc = loc.rpartition(":")[0]
    return e["location"]
def lists_of(text):
    try: c = tomllib.loads(text or "").get("citations", {})
    except tomllib.TOMLDecodeError: return {"exclude": [], "history": [], "debt": []}
    return {k: c.get(k, []) for k in ("exclude", "history", "debt")}
def items_of(text):
    try: return {(i.get("code"), i.get("path"), i.get("address")): i.get("count", 1) for i in tomllib.loads(text or "").get("ignore", [])}
    except tomllib.TOMLDecodeError: return {}
def less_lists(text):
    try: d = tomllib.loads(text or "")
    except tomllib.TOMLDecodeError: return text
    for k in ("exclude", "history", "debt"): d.get("citations", {}).pop(k, None)
    if not d.get("citations", True): d.pop("citations")
    return d
def key(e): return e["code"], e["location"], e["message"], e.get("next")
def subject(e, prefixes):
    c, l, m = e["code"], e["location"], e["message"]
    if c.startswith(CITE): return "cite", l
    if c.startswith(LINK): return "link", l
    if c in ("E-IGNORE-UNUSED", "E-IGNORE-REASON"): return "directive", l
    if c == "E-ENTRY-UNBOUND":
        g = re.match(r"([A-Z]+)-(\d+) ", m); return c, prefixes.get(g[1], g[1]), g[2]
    if c == "E-SHAPE-COUNT": return c, re.match(r"registry (\S+) ", m)[1]
    if c.startswith("E-SHAPE-"):
        g = re.search(r"(?:field|section) ([A-Z]\w*)", m) or re.search(r"over its shape's (\w+)", m); return c, l, g[1] if g else ""
    return c, l
def prefixes(text):
    try: d = tomllib.loads(text or "")
    except tomllib.TOMLDecodeError: return {}
    return {r["prefix"]: k for k, r in d.get("registries", {}).items() if isinstance(r, dict) and "prefix" in r} | ({d["global"]["prefix"]: "global"} if "global" in d else {})
def number(e):
    if e["code"] == "E-SHAPE-COUNT": return int(re.search(r"holds (\d+) ", e["message"])[1])
    if e["code"] == "E-IGNORE-STALE": return -int(re.search(r"matches (\d+) of", e["message"])[1])
    return 0
def judge(r, history=True):
    """(full, hook, expected, base, why) of what is staged"""
    full, hook = r.check("staged", history=history), r.check("staged", True, history=history)
    touched = set(filter(None, r.git("diff", "--cached", "--name-only", "--no-renames", "-z", "HEAD").split("\0")))
    head = set(r.git("ls-tree", "-r", "--name-only", "-z", "HEAD").split("\0")); now = set(r.git("ls-files", "-z").split("\0"))
    D = "origin/main" if r.remote else "main"
    jr, ji, hr, hi = (r.git("show", f":{p}", ok=False).stdout if w == "j" else r.show("HEAD", p) for w, p in (("j", REG), ("j", IGN), ("h", REG), ("h", IGN)))
    dj = set(filter(None, r.git("diff", "--cached", "--name-only", "--no-renames", "-z", D).split("\0")))
    alone = bool(dj) and dj <= {REG, IGN} and len(dj) == 1 and (dj == {IGN} or less_lists(r.show(D, REG)) == less_lists(jr))
    own = r.base(False, history=history)                    # HEAD as it judged itself
    if alone:                                    # the judged tree's own lists judge: HEAD with them, and with what the change removes
        swap = {}
        if REG in touched:                       # its lists, HEAD's removed kept
            swap[REG] = jr if less_lists(hr) == less_lists(jr) else None
        if IGN in touched: swap[IGN] = ji or None
        base = r.base(False, {k: v for k, v in swap.items() if v is not None or k == IGN}, history) if swap else own
    else: base = r.base(True, history=history)
    P0, P1 = prefixes(hr), prefixes(jr)
    stops = lambda o: any(e["code"].startswith(STOP) or CATALOG[e["code"]].exit == 2 for e in o["errors"]) if hasattr(next(iter(CATALOG.values())), "exit") else any(e["code"].startswith(STOP) for e in o["errors"])
    if own["exit"] == 2 or base["exit"] == 2 or stops(own) or stops(base): return full, hook, full["errors"], base, "base not judged"
    if full["exit"] == 2 or stops(full): return full, hook, full["errors"], base, "stops"
    was, now_l, wi, ni = lists_of(hr), lists_of(jr), items_of(hi), items_of(ji)
    ownsub = {subject(e, P0) for e in own["errors"]}
    ignored = {(i["code"], i["location"]): i for i in own.get("ignored", [])}
    def dropped(e):
        """HEAD accepted this finding by an entry of its own that the change removes"""
        s = subject(e, P0)
        if s in ownsub: return False
        p = path_of(e, head)
        for i in own.get("ignored", []):
            f = {"code": i["code"], "location": i["location"], "message": i["message"]}
            if subject(f, P0) == s: 
                if any(x["location"].startswith(IGN + "#") or x["location"].startswith(IGN) and x["code"].startswith("E-CONFIG") for x in full["errors"]): return True
                k = [k for k in wi if k[0] == i["code"] and k[1] == p]; return any(ni.get(x, 0) < wi[x] for x in k)
        for i in own.get("debt", []):
            if subject(i, P0) == s: return p in was["debt"] and p not in now_l["debt"]
        for n in ("exclude", "history"):
            if any(wildmatch.matches(x, p) for x in was[n] if x not in now_l[n]): return True
        return False
    given = {}
    for e in base["errors"]:
        if not dropped(e): given[subject(e, P0)] = number(e)
    entries0 = {path_of(e, head) for e in base["errors"] if e["code"] == "E-FORM-PORTABLE"}
    exp = []
    for e in full["errors"]:
        p, c, s = path_of(e, now | head), e["code"], subject(e, P1)
        new = c != "E-SHAPE-COUNT" and p in touched or p not in now | head and c not in ("E-ENTRY-UNBOUND", "E-SHAPE-COUNT", "E-NAME-UNBOUND")
        if c in ("E-IGNORE-STALE", "E-DEBT-STALE") and touched & {REG, IGN}: new = True
        if not new:
            old = s in given and number(e) <= given[s]
            if not old and MOV not in touched:
                if c == "E-NAME-UNREGISTERED": old = ("E-NAME-DUPLICATE", e["location"]) in given
                if c == "E-ENTRY-UNREGISTERED": old = ("E-FORM-PORTABLE", e["location"]) in given and "?"
            new = not old
            if old == "?": e = {**e, "maybe": True}
        if new or e.get("maybe"): exp.append(e)
    return full, hook, exp, base, ""
def differ(hook, exp):
    h = {key(e) for e in hook["errors"]}; must = {key(e) for e in exp if not e.get("maybe")}; may = {key(e) for e in exp}
    return sorted(must - h), sorted(h - may)
