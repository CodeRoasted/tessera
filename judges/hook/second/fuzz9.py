"""fuzz9.py <seed> <commits> [world] : generated commits, most from a green HEAD; hook against orc.judge; every 3rd also against be154a71 for the full check, the worktree, the editor and HEAD --changed."""
import random, sys, time, collections, traceback
from orc import *
seed, count = int(sys.argv[1]), int(sys.argv[2]); g = random.Random(seed); world = sys.argv[3] if len(sys.argv) > 3 else g.choice(["main", "branch", "draft", "remote"])
MAIN = os.environ.get("MAIN", "/home/user/lab/trials/verdict9/src-main/src"); END = time.time() + float(os.environ.get("SECS", 320))
NH = "# Names\n\n| Name | Meaning |\n|---|---|\n"; NAMES = ["Engine", "Valve", "Rotor", "Piston Rod"]; TITLES = ["Notes", "Scope", "Decision", "Other", "Why", "Plan"]; BODY = ["Alpha body.", "Beta body.", "Gamma text here.", "Delta words.", "Same body."]
C = dict(title="D", field="", maxl=0, maxs=0, temp=True, cap=0, cf="", excl=[], plans=True, links=True, debt=[], history=[], exclude=[], ppath="docs/plans", untracked=[], enforce=False, pref="REC", fn="")
C["temp"] = g.random() < .5
q = lambda xs: "[" + ", ".join(json.dumps(x) for x in xs) + "]"
def conf(c):
    rem = world == "remote"; o = ["schema = 15", "[project]", 'name = "x"'] + ([] if rem else ['default_branch = "main"']) + ["[allocator]", f'remote = "{"origin" if rem else ""}"']
    o += ["[registries.adr]", f'prefix = "{c["pref"]}"', f'title = "{c["title"]}"', "counter_start = 1"] + ([] if c["links"] else ["check_links = false"])
    o += ["[registries.adr.storage]", 'kind = "directory"', 'path = "docs/adr"'] + ([f"exclude = {q(c['excl'])}"] if c["excl"] else [])
    o += ["[registries.adr.document]", 'kind = "markdown"', "[[registries.adr.document.labels]]", 'on = "heading"', 'shape = "number"', 'syntax = "{label}. "']
    sh = ([f'max_lines = {c["maxl"]}'] if c["maxl"] else []) + ([f'max_sections = {c["maxs"]}'] if c["maxs"] else []) + ([f'cited_from = ["{c["cf"]}"]'] if c["cf"] else []) + (['enforce = "new"'] if c["enforce"] else [])
    if sh or c["field"]: o += ["[registries.adr.shape]"] + sh + (["[[registries.adr.shape.fields]]", f'name = "{c["field"]}"'] if c["field"] else [])
    o += ["[registries.rules]", 'prefix = "RUL"', 'title = "R"', "counter_start = 1", "[registries.rules.storage]", 'kind = "file"', 'path = "docs/rules.md"', "[registries.rules.rows]", 'on = "heading"', "level = 2", 'syntax = "{id} — {title}"', "[registries.rules.document]", 'kind = "markdown"', "[[registries.rules.document.labels]]", 'on = "heading"', 'shape = "number"', 'syntax = "{label}. "']
    if c["plans"]: o += ["[registries.plans]", 'prefix = "PLAN"', 'title = "P"', "counter_start = 1"] + (['lifetime = "temporary"'] if c["temp"] else []) + ["[registries.plans.storage]", 'kind = "directory"', f'path = "{c["ppath"]}"'] + ([f'file_name = "{c["fn"]}"'] if c["fn"] else []) + ["[registries.plans.document]", 'kind = "markdown"', "[[registries.plans.document.labels]]", 'on = "heading"', 'shape = "number"', 'syntax = "{label}. "'] + (["[registries.plans.shape]", f'max_entries = {c["cap"]}'] if c["cap"] and c["temp"] else [])
    o += ["[global]", 'files = ["docs/n1.md", "docs/n2.md"]', 'prefix = "TERM"', 'title = "Names"', "[global.rows]", 'on = "table"', 'column = "Name"']
    if c["untracked"]: o += ["[links]", f"untracked = {q(c['untracked'])}"]
    ls = [f"{k} = {q(c[k])}" for k in ("exclude", "history", "debt") if c[k]]
    if ls: o += ["[citations]"] + ls
    return "\n".join(o) + "\n"
def cur():
    """the configuration of the working tree, as my dictionary, kept in a side table by its text"""
    return json.loads(json.dumps(KNOWN[r.read(REG)]))
KNOWN = {}
def put(c): t = conf(c); KNOWN[t] = c; r.write({REG: t})
def sec(label, t, b, lv="##"): return f"\n{lv} {label}. {t}\n\n{b}\n"
def rnd_sections():
    out = ""; n = g.randint(1, 4)
    for i in range(1, n + 1):
        out += sec(i, g.choice(TITLES), g.choice(BODY))
        if g.random() < .3: out += "".join(sec(f"{i}.{j}", g.choice(TITLES), g.choice(BODY), "###") for j in range(1, g.randint(2, 3)))
    return out
def doc(h): return f"# {h}\n" + ("\n**Status:** open\n" if g.random() < .7 else "") + rnd_sections()
def ids():
    """ids a citation may name: every id the tree states"""
    out = []
    for f in r.git("ls-files", "docs/adr", "docs/plans", "--cached", "--others", "--exclude-standard").split("\n"):
        m = re.search(r"/([A-Z]+(?:-draft-[0-9a-f]+)?-\d+)\.md$", f); out += [m[1]] if m else []
    out += re.findall(r"^## (RUL-(?:draft-[0-9a-f]+-)?\d+)", r.read("docs/rules.md") or "", re.M); return out or ["REC-1"]
def cite():
    i = g.choice(ids() + ["REC-1", "REC-2"]) if g.random() < .93 else g.choice(["REC-90", "RUL-80", "PLAN-7", "REC-002", "TERM-1", "TERM-2"]); k = g.random()
    return f"{i}.{g.randint(1, 4)}" + (f".{g.randint(1, 2)}" if g.random() < .2 else "") if k < .65 else i
def prose_line():
    k = g.random()
    if k < .5: s = f"See {cite()} here."
    elif k < .75: s = f"A [l]({g.choice(['t.md', 't.md#part', 't.md#goal', 'u/v.md', 'gone.md', 'docs/adr/REC-1.md', 'docs/adr/REC-2.md', 'u', 'ln.md', '.gitignore'])}) x."
    elif k < .92: s = f"The {g.choice(NAMES)} runs."
    else: s = f"See {cite()} and {cite()}, the {g.choice(NAMES)}."
    if g.random() < .15: s += " <!-- tessr:ignore" + g.choice([" a quotation", ""]) + " -->"
    return s
PROSE = [f"p{i}.md" for i in range(5)] + ["README.md"]
def op_prose():
    p = g.choice(PROSE); ls = (r.read(p) or "x\n").split("\n\n"); k = g.random()
    if k < .5 or len(ls) < 2: ls.insert(g.randint(0, len(ls)), prose_line())
    elif k < .8: ls.pop(g.randrange(len(ls)))
    else: ls[g.randrange(len(ls))] = prose_line()
    r.write({p: "\n\n".join(ls).rstrip("\n") + "\n"})
def files(d): return [x for x in r.git("ls-files", d).split("\n") if x and x.endswith(".md") and (r.p / x).is_file() and not (r.p / x).is_symlink()]
def op_entry():
    fs = files("docs/adr") + ["docs/rules.md"]; f = g.choice(fs); t = r.read(f); hs = list(re.finditer(r"^(#{2,4}) (\d+(?:\.\d+)*)\. (.*)$", t, re.M)); k = g.random()
    if not hs: r.write({f: t + sec(1, g.choice(TITLES), g.choice(BODY))}); return
    h = g.choice(hs)
    if k < .15: t = t[:h.start(3)] + g.choice(TITLES) + t[h.end(3):]
    elif k < .3: t = t.replace(g.choice(BODY), g.choice(BODY), 1)
    elif k < .6 and f != "docs/rules.md":     # rebuild the tops in another order, with labels in order
        head, tops = t[:hs[0].start()], re.split(r"(?=^## \d)", t[hs[0].start():], flags=re.M); tops = [x for x in tops if x.strip()]
        a = g.random()
        if a < .4: g.shuffle(tops)
        elif a < .7: tops.insert(g.randint(0, len(tops)), sec(9, g.choice(TITLES), g.choice(BODY)).lstrip("\n") + "\n")
        elif len(tops) > 1: tops.pop(g.randrange(len(tops)))
        out = []
        for i, x in enumerate(tops, 1): out.append(re.sub(r"^(#{2,4}) \d+((?:\.\d+)*)\. ", lambda m: f"{m[1]} {i}{m[2]}. ", x.rstrip("\n") + "\n", flags=re.M))
        t = head + "\n".join(out)
    elif k < .75: t = t[:h.start()] + t[h.end():]
    elif k < .85: t = t.replace("**Status:** open", "**Status:** " + g.choice(["done", "open", ""]), 1) if "**Status" in t else re.sub(r"\n", "\n\n**Status:** open\n", t, count=1)
    else: t = t + "\n" + "\n".join(["more"] * g.randint(1, 14)) + "\n"
    r.write({f: t})
def op_new(adopt=None):
    d, p = g.choice([("docs/adr", "REC"), ("docs/plans", "PLAN"), ("rules", "RUL")]); n = g.randint(1, 9); adopt = g.random() < .75 if adopt is None else adopt
    if d == "rules":
        t = r.read("docs/rules.md") or "# Rules\n"; f = f"docs/rules.md#RUL-{n}"
        if f"RUL-{n} " in t: return
        r.write({"docs/rules.md": t.rstrip("\n") + f"\n\n## RUL-{n} — {g.choice(TITLES)}\n\ntext\n" + (sec(1, g.choice(TITLES), g.choice(BODY), "###") if g.random() < .6 else "")})
    else:
        nm = g.choice([f"{p}-{n}", f"{p}-{n}", f"note{g.randint(1, 4)}", f"Note{g.randint(1, 2)}"]); f = f"{d}/{nm}.md"
        if (r.p / f).exists(): return
        src = g.choice(files(d) or [None]); r.write({f: r.read(src) if src and g.random() < .15 else doc(f"{nm}")})
    if adopt: r.git("add", "-A"); r.t("adopt", f)
def op_mint(): 
    r.git("add", "-A"); r.t("mint", g.choice(["adr", "plans", "rules"]), g.choice(TITLES))
def op_move():
    fs = files("docs/adr") + files("docs/plans"); 
    if not fs: return
    f = g.choice(fs); to = str(Path(f).parent / g.choice(["x1.md", "x2.md", "X1.md", "sub/x3.md", Path(f).name.lower(), Path(g.choice(fs)).name])); k = g.random()
    if (r.p / to).exists() and k < .7:
        a, b = r.read(f), r.read(to)
        if a != b: r.write({f: b, to: a}); return
        return
    (r.p / to).parent.mkdir(exist_ok=True); shutil.move(r.p / f, r.p / to)
    if k > .75: r.write({to: r.read(to) + "\nedited too\n"}); m = re.search(r"([A-Z]+-\d+)", f); r.git("add", "-A"); m and r.t("relink", m[1], to)
def op_delete():
    fs = files("docs") + files("t.md") + files("u") + files("p1.md"); r.write({g.choice(fs): None}) if fs else None
def op_target(): r.write({g.choice(["t.md", "t.md", "u/v.md", "gone.md"]): g.choice(["# T\n\n## Part\n", "# T\n\n## Goal\n\n## Part\n", "# T\n", "# T\n\n## Goal\n", None])})
def op_names():
    f = g.choice(["docs/n1.md", "docs/n2.md"]); rows = [l for l in (r.read(f) or NH)[len(NH):].split("\n") if l]; k = g.random()
    if k < .55 or not rows: rows.insert(g.randint(0, len(rows)), f"| {g.choice(NAMES)} | {g.choice('xyz')} |")
    else: rows.pop(g.randrange(len(rows)))
    r.write({f: NH + "".join(l + "\n" for l in rows)})
    if g.random() < .6: r.git("add", "-A"); [r.t("adopt", f"{f}#{l.split('|')[1].strip()}") for l in rows[-1:]]
def op_restore():
    revs = r.git("rev-list", "-n", "15", "HEAD").split("\n"); v = g.choice(revs); fs = [x for x in r.git("ls-tree", "-r", "--name-only", v).split("\n") if x.endswith(".md") or x == MOV]
    r.git("checkout", v, "--", g.choice(fs))
def op_moves():
    t = r.read(MOV)
    if t:
        ls = t.splitlines(True); ls.pop(g.randrange(len(ls))) if g.random() < .8 else ls.insert(0, g.choice(["relink\tREC-1\tdocs/adr/x1.md\n", "bad\n"])); r.write({MOV: "".join(ls)})
def op_tool(): r.git("add", "-A"); r.t(*g.choice([("fix",), ("sync",), ("fix",), ("fix", "confirm", "--all"), ("fix", "renumber", "--all")]))
def op_confirm():
    es = [e for e in r.check("worktree")["errors"] if e["code"] == "E-CITE-IDENTITY"]
    for e in es[:1]:
        m = re.search(r"tessr (fix confirm[^;,`]*)", e.get("next") or ""); 
        if m: r.t(*m[1].split())
def op_conf():
    c = cur(); k = g.choice(["title", "field", "maxl", "maxs", "cap", "cf", "links", "untracked", "enforce", "excl", "title", "pref", "ppath"])
    c[k] = {"title": g.choice("DEFG"), "field": g.choice(["", "Status", "Owner"]), "maxl": g.choice([0, 9, 14, 20]), "maxs": g.choice([0, 2, 3]), "cap": g.choice([0, 1, 2, 3]), "cf": g.choice(["", "rules", "plans"]), "links": g.random() < .5, "untracked": g.choice([[], ["gone.md"], ["u/**"]]),
            "enforce": g.random() < .5, "excl": g.choice([[], ["note1.md"], ["x1.md"], ["note*.md"]]), "pref": g.choice(["REC", "REC", "DEC"]), "ppath": g.choice(["docs/plans", "docs/plans", "docs/pl2"])}[k]; put(c)
def op_accept(over=None):
    """a list takes a finding that stands, or one that does not, or gives one back"""
    es = [e for e in (over or r.check("staged"))["errors"] if e["code"].startswith((CITE, LINK))]; c = cur(); k = g.random(); it = items_of(r.read(IGN))
    if k < .45 and es:
        e = g.choice(es); p = e["location"].split(":")[0]; ln, col = map(int, e["location"].split(":")[1:3]); tok = re.match(r"[A-Z]+-[\w.-]*\w", (r.read(p) or "").split("\n")[ln - 1][col - 1:]); a = tok[0] if tok and e["code"].startswith(CITE) else None
        it[(e["code"], p, a)] = sum(1 for x in es if x["code"] == e["code"] and x["location"].split(":")[0] == p and (a is None or x["location"] == e["location"])) if g.random() < .9 else 2
    elif k < .8:
        n = g.choice(["debt", "debt", "history", "exclude"]); p = g.choice([e["location"].split(":")[0] for e in es] or PROSE) if g.random() < .9 else g.choice(PROSE)
        if p in c[n]: c[n].remove(p)
        else: c[n].append(p)
        put(c); return
    elif it: x = g.choice(sorted(it, key=str)); it[x] -= 1; it = {a: b for a, b in it.items() if b}
    elif c["debt"]: c["debt"].pop(); put(c); return
    r.write({IGN: "schema = 1\n" + "".join(f'\n[[ignore]]\ncode = "{a}"\npath = "{b}"\n' + (f'address = "{d}"\n' if d else "") + f'count = {n}\nreason = "q"\n' for (a, b, d), n in it.items()) if it else None})
def op_misc():
    k = g.random()
    if k < .3: r.write({".gitignore": g.choice(["gone.md\n", "u/\n", "*.tmp\n", None])})
    elif k < .5: f = g.choice(PROSE); (r.p / f).exists() and os.chmod(r.p / f, g.choice([0o644, 0o755]))
    elif k < .75:
        l = r.p / "ln.md"; l.is_symlink() and l.unlink(); os.symlink(g.choice(["t.md", "u/v.md", "gone.md"]), l)
    else: f = g.choice(PROSE); r.read(f) and r.write({f.replace("p", "docs/c"): r.read(f)})
def op_rename_prose():
    f = g.choice(PROSE); 
    if (r.p / f).exists(): shutil.move(r.p / f, r.p / ("q" + f)) if g.random() < .5 else None
def op_retire():
    i = g.choice(ids()); r.t("retire", i, "--force") if world in ("main", "branch") else r.t("retire", i, "--by", g.choice(ids()))
OPS = [(op_prose, 5), (op_entry, 8), (op_new, 4), (op_move, 4), (op_delete, 2), (op_target, 3), (op_names, 4), (op_restore, 4), (op_moves, 1), (op_tool, 2), (op_confirm, 1), (op_conf, 1.5), (op_misc, 2), (op_rename_prose, 1), (op_retire, .5), (op_mint, 1.5 if world == "draft" else .4), (op_accept, 1.5)]
def merge():
    """a side branch of one or two changes, merged by git, its conflicts settled one way or the other; MERGE_HEAD stands"""
    b = r.git("rev-parse", "HEAD"); r.git("checkout", "-q", "-b", "side", g.choice(r.git("rev-list", "--first-parent", "-n", "4", "HEAD").split("\n")))
    try:
        for _ in range(g.randint(1, 2)):
            one(); r.commit("s")
    finally: r.git("checkout", "-q", "-f", BR); r.git("clean", "-fdq")
    m = r.git("merge", "--no-commit", "--no-ff", *(["-s", "ours"] if g.random() < .15 else []), "side", ok=False); r.git("branch", "-D", "side")
    if m.returncode:
        for f in {x.split("\t")[1] for x in r.git("ls-files", "-u").split("\n") if x}:
            side = g.choice(["--ours", "--theirs"]); q_ = r.git("checkout", side, "--", f, ok=False)
            if q_.returncode: r.git("rm", "-qf", "--ignore-unmatch", f, ok=False)
        t = r.read(REG); 
    r.git("add", "-A")
    if r.read(REG) not in KNOWN: raise Skip("a configuration I do not know")
class Skip(Exception): pass
LAND = os.environ.get("LAND")
def land():
    """what the branch holds lands as it stands, so that a list alone is judged by itself, and applies once landed"""
    r.push() if r.remote else BR != "main" and r.git("branch", "-f", "main", "HEAD")
def one():
    f = g.choices([o for o, _ in OPS], [w for _, w in OPS])[0]; LOG.append(f.__name__)
    try: f()
    except (KeyError, IndexError, ValueError, FileNotFoundError, UnicodeDecodeError) as e: LOG.append(repr(e)[:60])
def main():
    global r, BR, LOG
    put0 = conf(C); KNOWN[put0] = dict(C); LOG = []
    r = R({REG: put0, **{f"docs/adr/REC-{i}.md": f"# REC-{i} — D{i}\n\n**Status:** open\n" + sec(1, "Notes", "Alpha body.") + sec("1.1", "Why", "Delta words.", "###") + sec(2, "Scope", "Beta body.") + sec(3, "Decision", "Gamma text here.") for i in (1, 2, 3)}, "docs/plans/PLAN-1.md": "# PLAN-1 — P\n\n**Status:** open\n" + sec(1, "Plan", "Same body."), "docs/rules.md": "# Rules\n\n## RUL-1 — One\n\ntext\n\n### 1. Notes\n\nAlpha body.\n\n## RUL-2 — Two\n\ntext\n", "docs/n1.md": NH + "| Engine | x |\n", "docs/n2.md": NH + "| Valve | x |\n", "docs/adr/note9.md": "# Moved doc\n\n**Status:** open\n" + sec(1, "Notes", "Moved body."), 
           "t.md": "# T\n\n## Part\n", "u/v.md": "# V\n", "p0.md": "See REC-1.1.\n\nSee REC-2.\n\nSee RUL-1.1.\n", "p1.md": "The Engine runs.\n\nA [l](t.md#part) x.\n", "p2.md": "See REC-2.1 here.\n\nSee REC-1.2 and RUL-2.\n", "README.md": "x\n"}, world == "remote", f"f{seed}")
    BR = "main"
    q9 = r.t("adopt", "docs/adr/note9.md"); assert q9.returncode == 0, q9.stderr
    r.git("mv", "docs/adr/note9.md", "docs/adr/moved9.md"); r.write({"p4.md": "See REC-4.1 and REC-3.1.1.\n\nThe Valve runs.\n"}); r.commit("moved"); r.push()
    e0 = r.check("HEAD")["errors"]; assert not e0, e0
    if world in ("branch", "draft"):
        r.git("checkout", "-q", "-b", "topic"); BR = "topic"
        if world == "draft": r.t("draft", "start"); r.commit("draft")
    w = subprocess.Popen([sys.executable, "/home/user/lab/verdict9/worker.py"], env={**r.env, "SRC": MAIN}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def old(*calls): w.stdin.write(json.dumps({"p": str(r.p), "calls": calls}) + "\n"); w.stdin.flush(); return json.loads(w.stdout.readline())
    N = collections.Counter(); redrun = 0; green = r.git("rev-parse", "HEAD"); last = None; codes = collections.Counter(); allc = collections.Counter()
    for i in range(count):
        if time.time() > END: break
        LOG = []; tip = r.git("rev-parse", "HEAD"); hr = redrun > 0
        try:
            if last and last["errors"] and redrun and g.random() < .8: LOG.append("accept"); LAND and world != "draft" and land(); op_accept(last)
            elif g.random() < .13: LOG.append("merge"); merge()
            else:
                for _ in range(g.choice([1, 1, 2, 2, 3])): one()
        except Skip as e: LOG.append(str(e)); r.git("merge", "--abort", ok=False); r.git("reset", "-q", "--hard", tip); r.git("clean", "-fdq"); continue
        r.git("add", "-A")
        if r.read(REG) not in KNOWN and r.read(REG): KNOWN[r.read(REG)] = cur() if False else dict(C)
        ch = r.git("diff", "--cached", "--name-only", "HEAD").split("\n"); mg = (r.p / ".git/MERGE_HEAD").exists()
        if ch == [""] and not mg: N["empty"] += 1; continue
        try: full, hook, exp, base, why = judge(r)
        except Exception as e: print("!! judge", seed, i, LOG, repr(e)[:300]); traceback.print_exc(limit=-4, file=sys.stdout); r.git("reset", "-q", "--hard", tip); continue
        miss, extra = differ(hook, exp); N["commits"] += 1; N["head red" if base["errors"] else "head green"] += 1; N["tessera"] += any(c.startswith(".tessera/") for c in ch); N["merge"] += mg; N["full red"] += bool(full["errors"]); N["hook red"] += bool(hook["errors"]); N["unjudged base"] += bool(why); N["green head red full"] += bool(not base["errors"] and full["errors"]); N["accepted beneath"] += bool(base.get("ignored") or base.get("debt"))
        allc.update({e["code"] for e in full["errors"]}); codes.update(e["code"] for e in hook["errors"] if path_of(e, ch) not in ch)
        if miss or extra:
            N["DIFF"] += 1; print(f"== DIFF seed {seed} commit {i} {world} head {'red' if base['errors'] else 'green'} {LOG} {ch} merge {mg} {why}")
            for t, xs in (("MISSED by hook", miss), ("only the hook", extra)): [print("  ", t, x[0], x[1], x[2][:170]) for x in xs[:4]]
            print("   base:", [(e["code"], e["location"]) for e in base["errors"]][:8])
            keep = r.root.parent / f"keep-{seed}-{i}"; shutil.rmtree(keep, ignore_errors=True); shutil.copytree(r.p, keep, symlinks=True)
        if i % 3 == 0:
            lbl = [["staged", False, {}], ["staged", True, {}], ["worktree", False, {}], ["worktree", True, {"units": "utf-16"}], ["worktree", True, {"units": "utf-16", "overlay": {"p0.md": "See REC-1.2 and REC-77.\n", "t.md": "# T\n"}}]]; o = old(*lbl); N["compared"] += 1
            for (t, c, k), was in zip(lbl, o):
                now = r.check(t, c, **k); a, b = ([(e["code"], e["location"], e["message"]) for e in x["errors"]] for x in (was, now))
                if t == "staged" and c:
                    N["hook other than main"] += a != b; N["main hook misses"] += bool({x[:2] for x in b} - {x[:2] for x in a}); continue
                un = [len(x.get("unfinished", [])) for x in (was, now)]
                if k: a, b = ([x for x in y if path_of({"location": x[1], "code": x[0]}, set(ch) | set(k.get("overlay") or {})) in set(ch) | set(k.get("overlay") or {})] for y in (a, b)); un = [0, 0]
                if a != b or un[0] != un[1]: N["OLD-NEW"] += 1; print(f"== OLD-NEW seed {seed} commit {i} {t} changed={c} {list(k)} {LOG} {ch}\n   main only {[x for x in a if x not in b][:3]}\n   new only {[x for x in b if x not in a][:3]} {un}")
        if not full["errors"] or g.random() < .33:
            r.git("commit", "-q", "--no-verify", "--allow-empty", "-m", str(i))
            if world in ("main", "branch") and full["exit"] != 2 and not mg and not any(c.startswith(".tessera/") for c in ch):
                ci = r.check("HEAD", True); sj = r.git("show", f"HEAD:{REG}", ok=False).stdout; P = prefixes(sj); a, b = ({subject(e, P) for e in x["errors"]} for x in (hook, ci)); N["ci"] += 1
                if a != b and world == "main": N["CI-DIFF"] += 1; print(f"== CI seed {seed} commit {i} {LOG} {ch} hook only {sorted(a-b)[:4]} ci only {sorted(b-a)[:4]}")
            if world == "remote" and not full["errors"] and g.random() < .6: r.push()
            if world == "branch" and not full["errors"] and g.random() < .3: r.git("branch", "-f", "main", "HEAD")
            if LAND and world != "draft" and "accept" in LOG: land()
            last = r.check("staged") if full["errors"] or LAND else full
            if last["errors"]: redrun += 1
            else: redrun = 0; green = r.git("rev-parse", "HEAD")
            if redrun > 2 and not (LAND and r.remote): r.git("reset", "-q", "--hard", green); r.git("clean", "-fdq"); redrun = 0; last = None
        else: r.git("merge", "--abort", ok=False); r.git("reset", "-q", "--hard", tip); r.git("clean", "-fdq")
    print(f"seed {seed} {world}", dict(N)); print("   outside the change:", dict(codes)); print("   full gave:", dict(allc)); w.stdin.close(); r.close()
if __name__ == "__main__": main()
