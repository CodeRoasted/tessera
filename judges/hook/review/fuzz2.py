"""fuzz.py <seed> <seconds> [maxcommits]: random histories; the hook's judgement against an oracle written from ADR-8.2:
the staged tree's full findings less those that HEAD's tree, judged on the same branch, gives too.
Every commit is compared, .tessera/ ones included."""
import random, time, json, sys, re, os
from lib import *
def ident(e):
    c=e["code"]
    if c=="E-SHAPE-COUNT": return c, e["message"].split()[1]
    if c=="E-ENTRY-UNBOUND": return c, e["path"], e["message"].split()[0].rsplit("-",1)[-1]
    if c.startswith("E-SHAPE-"): return c, e["location"], e["message"]
    if c[:7] in ("E-CITE-","E-LINK-"): return c[:7], e["location"]
    return c, e["location"]
def far(e):
    if e["code"]=="E-SHAPE-COUNT": return int(e["found"].replace(",","").split()[0])
    return -int(e["found"]) if e["code"]=="E-IGNORE-STALE" else 0

def main():
    seed, limit = int(sys.argv[1]), float(sys.argv[2]); cap = int(sys.argv[3]) if len(sys.argv) > 3 else 10**9
    R = random.Random(seed); pick = R.choice
    keepgreen = seed >= 50
    P = dict(shape=R.random() < .5, new=R.random() < .4, topic=R.random() < .6, accept=R.choice([.6, 1]), temp=R.random() < .25, remote=R.random() < .3)
    N = "# Names\n\n| Name | Meaning |\n|---|---|\n"; NAMES = ["Engine", "Valve", "Piston", "Crank"]
    SUB = lambda: "".join(f"\n### @.{j+1}. {pick(['Notes','Notes','Why','Sub'])}\n\n{pick(['', 'Alpha one.', 'Beta two.'])}\n" for j in range(R.randrange(1, 4)))
    body = lambda: pick(["", "Alpha one.\n", "Beta two.\n", f"Body {R.randrange(99)}.\n", SUB(), SUB(), SUB()])
    title = lambda: pick(["Notes", "Notes", "Scope", "Why", f"T{R.randrange(20)}"])
    class Doc:
        def __init__(s, n): s.n, s.t, s.extra, s.secs = n, f"D{n}", "", [[title(), body()] for _ in range(R.randrange(1, 4))]
        def text(s, i=None): return f"# {i or 'REC-%s' % s.n} — {s.t}\n{s.extra}" + "".join(f"\n## {i + 1}. {t}\n\n{b.replace('@', str(i + 1))}" for i, (t, b) in enumerate(s.secs))
    S = dict(docs={f"docs/adr/REC-{n}.md": Doc(n) for n in range(1, 6)}, rules=[[1, "R1", "x"], [2, "R2", "y"]], names=[["Engine", "Valve"], ["Piston"]],
             cites={}, files={}, pre={}, conf=dict(debt=[], history=[], exclude=[], path="docs/adr", prefix="REC", candidates=None, cap=None, field=False, new=False, entries=None, xpat=[], decl=False, untracked=[]), items=[], moves=[])
    for n in range(1, 6):
        if R.random() < .5: S["docs"][f"docs/adr/REC-{n}.md"].n = n
    draft = 0
    def para():
        k = R.randrange(15)
        if k < 5: return f"See REC-{R.randrange(1, 7)}{pick(['', '.1', '.2', '.3', '.4', '.1.1', '.2.1', '.1.2', '.3.1'])}."
        if k == 5: return f"See RUL-{R.randrange(1, 5)}."
        if k == 6: return f"See PLAN-{R.randrange(1, 3)}."
        if k == 7: return f"See REC-draft-abc123-{R.randrange(1, 3)}{pick(['', '.1', '.2'])}."
        if k < 11: return f"A [link]({pick(['a.md', 'b.md', 'c.md#f', 'target.md', 'target.md#t', 'docs/adr/REC-1.md', 'docs/adr/REC-2.md#1-notes', 'docs/adr/REC-3.md#2-scope', 'dir', 'dir/x.txt#L3', 'docs/rules.md#rul-2--r2', 'docs/n1.md#names', 'gen/out.md'])})."
        if k < 13: return f"The {pick(NAMES)} runs."
        if k == 13: return f"The {pick(NAMES)}. <!-- tessr:ignore x -->"
        return pick([f"See REC-{R.randrange(1, 9)}. <!-- tessr:ignore x -->", f"The {pick(NAMES)}. <!-- tessr:ignore -->", f"The {pick(NAMES)} at REC-0{R.randrange(1, 9)}."])
    for p in ("a.md", "b.md", "c.md", "d.md", "docs/adr/zz-notes.txt.md", "old/h.md"): S["cites"][p] = [para() for _ in range(R.randrange(1, 4))]
    S["cites"].pop("docs/adr/zz-notes.txt.md")
    def config(c):
        sh = ""
        if c["cap"] or c["field"] or c["entries"] or c.get("from"):
            sh = "[registries.adr.shape]\n" + (f'cited_from = {json.dumps(c["from"])}\n' if c.get("from") else "") + ('enforce = "new"\n' if c["new"] else "") + (f'max_lines = {c["cap"]}\n' if c["cap"] else "") + (f'max_entries = {c["entries"]}\n' if c["entries"] else "") + ('[[registries.adr.shape.fields]]\nname = "Status"\n' if c["field"] else "")
        top = (f'candidates = "{c["candidates"]}"\n' if c["candidates"] else "") + (f'exclude = {json.dumps(c["xpat"])}\n' if c["xpat"] else "")
        extra = '[registries.rules]\nprefix = "RUL"\ntitle = "Rules"\ncounter_start = 1\n[registries.rules.storage]\nkind = "file"\npath = "docs/rules.md"\n[registries.rules.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n'
        if c["decl"]: extra += '[registries.plans]\nprefix = "PLAN"\ntitle = "P"\ncounter_start = 1\n[registries.plans.storage]\nkind = "directory"\npath = "docs/plans"\n'
        if c["untracked"]: extra += f'[links]\nuntracked = {json.dumps(c["untracked"])}\n'
        d = "".join(f'{k} = {json.dumps(sorted(c[k]))}\n' for k in ("debt", "history", "exclude") if c[k])
        return conf(remote='origin' if P['remote'] else '', debt=d, extra=extra, path=c["path"], prefix=c["prefix"], shape=sh, top=top).replace('title = "D"\n', 'title = "D"\nlifetime = "temporary"\n' if P["temp"] else 'title = "D"\n')
    def world():
        w = {p: d.text(getattr(d, "id", None)) for p, d in S["docs"].items()}
        w["docs/rules.md"] = "# Rules\n" + "".join(f"\n## RUL-{n} — {t}\n\n{b}\n" for n, t, b in S["rules"])
        for i in (0, 1): w[f"docs/n{i+1}.md"] = S["pre"].get(i, "") + N + "".join(f"| {n} | x |\n" for n in S["names"][i])
        w.update({p: "# F\n\n" + "\n\n".join(x) + "\n" for p, x in S["cites"].items()}); w.update(S["files"])
        w[".tessera/registries.toml"] = config(S["conf"])
        if S["items"]: w[".tessera/ignore.toml"] = "schema = 1\n" + "".join(f'\n[[ignore]]\ncode = "{c}"\npath = "{p}"\n' + (f'address = "{a}"\n' if a else "") + f'count = {n}\nreason = "q {c} {p} {a}"\n' for c, p, a, n in S["items"])
        if S["moves"]: w[".tessera/moves"] = "".join(l + "\n" for l in S["moves"])
        return w
    import copy
    r = Repo(f"fz{seed}", world(), remote=P["remote"]); seen = {}
    if R.random() < .5: S["conf"]["from"] = pick([["adr"], ["adr", "rules"], ["rules"]])
    if P["shape"]:
        S["conf"].update(cap=pick([None, 8, 12]), field=R.random() < .5, new=P["new"], entries=pick([None, 5]) if P['temp'] else None)
    def flush():
        w = world(); have = set(r.git("ls-files", "-co", "--exclude-standard").split("\n")) - {".gitattributes", ".tessera/.gitattributes", ""}
        r.write({p: None for p in have if p not in w and (r.p / p).exists()}); r.write({p: t for p, t in w.items()}); r.git("add", "-A")
    flush(); r.commit("shape"); last = {}
    if P["remote"]: r.git("push", "-q", "origin", "main")
    def lists():
        what = R.randrange(4); c = S["conf"]
        if what == 0:
            items = {}
            for e in last.get("raw", []):
                if e["code"] in ("E-CITE-UNKNOWN", "E-CITE-SECTION", "E-CITE-STALE", "E-CITE-IDENTITY", "E-ENTRY-UNREGISTERED", "E-ENTRY-UNBOUND", "E-CITE-PROVISIONAL"):
                    a = None
                    if e["code"].startswith("E-CITE"):
                        m = re.search(r"REC-(draft-\w+-)?\d+(\.\d+)*|RUL-\d+|PLAN-\d+", e["message"]); a = m and m[0]
                        if not a: continue
                    k = (e["code"], e["path"], a); items[k] = items.get(k, 0) + 1
            S["items"] = [(*k, n) for k, n in items.items() if R.random() < P['accept']]; return "items " + str(len(S["items"]))
        if what == 1 and S["items"]:
            i = R.randrange(len(S["items"])); it = S["items"].pop(i)
            if it[3] > 1 and R.random() < .6: S["items"].insert(i, (*it[:3], it[3] - 1))
            return "item less"
        if what == 2: c["debt"] = [p for p in S["cites"] if R.random() < .4]; return "debt"
        k = pick(["debt", "history", "exclude"]); p = pick([*S["cites"], *S["cites"], "docs/n1.md", "docs/n2.md", "docs/rules.md", "docs/adr/REC-1.md", "docs/adr/**"])
        c[k].remove(p) if p in c[k] else c[k].append(p); return f"{k} {p}"
    def heal():
        """what refuses HEAD taken away or accepted, so that the next commits start from a green tree"""
        c = S["conf"]; bad_ = [e for e in last.get("raw", [])]; items = {}
        debt = R.random() < .5
        for e in bad_:
            p, code = e["path"], e["code"]
            if code.startswith("E-CITE-") and "NAME" not in code and p in S["cites"]:
                if debt: c["debt"] = sorted({*c["debt"], p}); continue
                m = re.search(r"REC-(draft-\w+-)?\d+(\.\d+)*|RUL-\d+|PLAN-\d+", e["message"])
                if m: k = (code, p, m[0]); items[k] = items.get(k, 0) + 1
            elif p in S["cites"]:
                line = int(e["location"].split(":")[1]); i = (line - 3) // 2
                if 0 <= i < len(S["cites"][p]): S["cites"][p][i] = "Text."
            elif code == "E-ENTRY-UNREGISTERED": S["docs"].pop(p, None)
            elif code == "E-ENTRY-UNBOUND" and (m := re.match(r"REC-(\d+) ", e["message"])): S["docs"][p] = Doc(int(m[1]))
            elif code == "E-MOVES-LINE": S["moves"] = []
            elif code == "E-DEBT-STALE": m = e["message"].split(" is listed")[0]; c["debt"] = [x for x in c["debt"] if x != m]
            elif code.startswith("E-SHAPE"): c["cap"] = c["entries"] = None; c["field"] = False
            elif code.startswith("E-FORM"): S["rules"] = [[1, "R1", "x"], [2, "R2", "y"]]
            elif code.startswith("E-NAME"): S["names"] = [["Engine", "Valve"], ["Piston"]]
        S["items"] = [(*k, n) for k, n in items.items()]; c.update(path="docs/adr", prefix="REC", candidates=None, xpat=[], decl=False)
        if R.random() < .5: c.update(history=[], exclude=[])
        if keepgreen:
            S["docs"] = {p: d for p, d in S["docs"].items() if not hasattr(d, "id") or P["topic"]}; have = {d.n for d in S["docs"].values()}
            for n_ in range(1, 6):
                if n_ not in have and any(e["message"].startswith(f"REC-{n_} is unbound") for e in bad_): S["docs"][f"docs/adr/REC-{n_}.md"] = Doc(n_)
            S["docs"] = {p: d for p, d in S["docs"].items() if not any(e["code"] == "E-ENTRY-UNREGISTERED" and e["path"] == p for e in bad_)}
        for d in S["docs"].values(): d.extra = d.extra if "REC" not in d.extra else ""
        return "heal"
    def configure():
        c = S["conf"]; k = R.randrange(9)
        if k == 0: c["prefix"] = pick(["REC", "DEC"]); return "prefix"
        if k == 1: c["path"] = pick(["docs/adr", "docs/adr", "docs/adr/sub", "docs"]); return "path " + c["path"]
        if k == 2: c["candidates"] = pick([None, "all", "named"]); return "candidates"
        if k == 3: c["xpat"] = pick([[], ["u*.md"], ["REC-2.md"], ["u1.md", "m*.md"]]); return "exclude pat"
        if k == 4: c["cap"] = pick([None, 6, 9, 14]); return "cap"
        if k == 5: c["field"] = not c["field"]; return "field"
        if k == 6: c["entries"] = pick([None, 4, 5, 6]) if P["temp"] else None; return "entries"
        if k == 7 and not P["remote"]: c["decl"] = not c["decl"]; return "decl"
        c["untracked"] = pick([[], ["gen/**"]]); return "untracked"
    def step():
        nonlocal draft
        docs, k = S["docs"], R.randrange(24); D = lambda: docs[pick(sorted(docs))]
        if k in (0, 1) and docs: d = D(); d.secs.insert(R.randrange(len(d.secs) + 1), [title(), body()]); return "add section"
        if k == 2 and docs: d = D(); d.secs and d.secs.pop(R.randrange(len(d.secs))); return "drop section"
        if k == 3 and docs: d = D(); d.secs and pick(d.secs).__setitem__(0, title()); return "retitle"
        if k == 4 and docs: d = D(); d.secs and pick(d.secs).__setitem__(1, body()); return "body"
        if k == 5 and docs: d = D(); R.shuffle(d.secs); return "shuffle"
        if k == 6 and docs: d = D(); d.extra = pick(["", "\nStatus: ok\n", "\nx\n\ny\n\nz\n", f"\nSee REC-{R.randrange(1,7)}.{R.randrange(1,4)}.\n"]); return "head"
        if k == 7 and len(docs) > 2: p = pick(sorted(docs)); docs.pop(p); return "delete " + p
        if k == 8 and docs: p = pick(sorted(docs)); q = f"docs/adr/m{R.randrange(99)}.md"; docs[q] = docs.pop(p); return f"move {p} {q}"
        if k == 9 and docs: p = pick(sorted(docs)); docs[f"docs/adr/u{R.randrange(3)}.md"] = copy.deepcopy(docs[p]); return "copy " + p
        if k == 10: q = f"docs/adr/u{R.randrange(3)}.md"; (docs.pop(q) if q in docs else docs.__setitem__(q, Doc(pick([9, 3, 1])))); return "toggle " + q
        if k == 11:
            draft = pick([1, 2]); q = f"docs/adr/REC-draft-abc123-{draft}.md"
            if q in docs: docs.pop(q)
            else: d = Doc(0); d.id = f"REC-draft-abc123-{draft}"; docs[q] = d
            return "draft " + q
        if k == 12: f = pick(["target.md", "dir/x.txt", ".gitignore", "docs/plans/p.md", "gen/keep"]); v = {"target.md": "# T\n", "dir/x.txt": "1\n2\n3\n", ".gitignore": "gen/out.md\ntarget.md\n", "docs/plans/p.md": "# PLAN-1 — P\n", "gen/keep": "x"}[f]; (S["files"].pop(f) if f in S["files"] else S["files"].__setitem__(f, v)); return "file " + f
        if k == 13: n = pick(NAMES); i = R.randrange(2); l = S["names"][i]; l.remove(n) if n in l else l.insert(R.randrange(len(l) + 1), n); return f"name {n} {i}"
        if k == 14: S["pre"][R.randrange(2)] = pick(["", "Text.\n\n", "See REC-1.1.\n\n"]); return "names prose"
        if k == 15:
            a = R.randrange(3)
            if a == 0: n = R.randrange(1, 5); S["rules"].append([n, f"R{n}", pick(["z", f"See REC-{R.randrange(1,6)}.1."])]); return f"row {n}"
            if a == 1 and S["rules"]: S["rules"].pop(R.randrange(len(S["rules"]))); return "row less"
            if S["rules"]: pick(S["rules"])[2] = body(); return "row body"
        if k == 16:
            if S["moves"] and R.random() < .5: S["moves"].pop(R.randrange(len(S["moves"]))); return "moves less"
            q = pick(["bad line", "relink", "relink", "bad line 2"])
            if q == "relink": n = R.randrange(1, 6); q = "\t".join(["relink", f"REC-{n}", pick(sorted(docs) or ["docs/adr/x.md"])])
            S["moves"].append(q); return "moves " + q
        if k in (18, 24, 25): return heal()
        if k == 17: return lists()
        if k == 19: return configure()
        if k == 20: S["files"]["n.txt"] = str(R.random()); return "notes"
        p = pick(sorted(S["cites"])); x = S["cites"][p]; x.insert(R.randrange(len(x) + 1), para()) if R.random() < .6 or not x else x.pop(R.randrange(len(x))); return "cite " + p
    def pathof(e): return e["path"]
    def with_paths(o, keyname, tree=None):
        return o
    TOK = lambda e: e
    began, n, bad, skip, exempt, kinds, stats = time.time(), 0, 0, 0, 0, {}, {}; aside, sample, green, dots, waits = {}, {}, 0, 0, 0
    def ann(o):
        """each finding with the path it is located in, by the longest tracked path that begins its location"""
        for part in ("errors", "ignored", "debt", "unfinished"):
            for e in o.get(part) or []:
                l = e["location"]; m = re.match(r"(.*?\.(?:md|toml|txt)|[^:#]*)", l); e["path"] = m[1]
        return o
    strip = lambda e: {k: v for k, v in e.items() if k not in ("path",)}
    if P["topic"]: r.git("checkout", "-q", "-b", "topic")
    saved = []; keepgreen = seed >= 50
    while time.time() - began < limit and n < cap:
        merging = None
        if saved and R.random() < .12:
            sha, side = saved.pop(R.randrange(len(saved)))
        else: sha = None
        if R.random() < .15: saved.append((r.git("rev-parse", "HEAD"), copy.deepcopy(S)))
        if P["topic"] and R.random() < .15: (r.git("push", "-q", "-f", "--no-verify", "origin", "HEAD:main"), r.git("fetch", "-q", "origin")) if P["remote"] else r.git("branch", "-f", "main", "HEAD")
        head = ann(r.check("staged")); last["raw"] = [*head["errors"], *(head.get("ignored") or []), *(head.get("debt") or [])]
        headrev = r.git("rev-parse", "HEAD"); before = copy.deepcopy(S)
        if sha:   # a merge: the side's own commits on an earlier commit, then their content brought in
            cur = r.git("rev-parse", "--abbrev-ref", "HEAD"); keep = S; r.git("checkout", "-q", "--detach", sha); S = side
            what = ["side"] + [step() for _ in range(R.choice([1, 2, 3]))]; flush(); r.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "side"); tip = r.git("rev-parse", "HEAD"); S = keep
            r.git("checkout", "-q", cur); m = r.git("merge", "--no-commit", "--no-ff", "-X", "ours", tip, ok=False)
            if r.git("ls-files", "-u"): r.git("add", "-A")
            if not (r.p / ".git/MERGE_HEAD").exists(): r.git("reset", "-q", "--hard"); continue
            merging = tip
        else:
            what = [heal()] if keepgreen and head["errors"] and R.random() < .6 else [step() for _ in range(R.choice([1, 1, 1, 2, 3]))]
            try: flush()
            except Exception: S = before; r.git("reset", "-q", "--hard"); continue
        touched = set(r.git("diff", "--cached", "--name-only", "--no-renames", "HEAD").split("\n")) - {""}
        if not touched:
            if merging: r.git("commit", "-q", "--no-verify", "-m", "m")
            continue
        full, hook = ann(r.check("staged")), ann(r.check("staged", True)); n += 1
        if any(e['code'].startswith('E-CONFIG') for e in full['errors']) and R.random() < .8: S = before; r.git('reset', '-q', '--hard'); r.git('clean', '-fdq'); continue
        ran = lambda o: o["arms_run"] if "arms_run" in o else o.get("arms")
        dot = any(p.startswith(".tessera/") for p in touched)
        got = [key(e) for e in hook["errors"]]
        whole = len(ran(full) or []) == 6; judged = len(ran(head) or []) == 6
        rawh = {}
        for part in ("errors", "debt", "ignored"):
            for e in head.get(part) or []: rawh.setdefault(ident(e), []).append((part, e))
        places = {(e["location"]) for e in last["raw"]}
        want, free = [], set()
        now, was = S, before
        LISTS = {".tessera/registries.toml", ".tessera/ignore.toml"}
        for e in full["errors"]:
            k = key(e); x = CATALOG[e["code"]].exit; d = ident(e)
            if not whole or not judged or x == 2 or e["path"] in touched and e["code"] != "E-SHAPE-COUNT" or not e["path"] or e["path"].startswith("refs/"): want.append(k); continue
            if e["code"] in ("E-IGNORE-STALE", "E-DEBT-STALE"):
                if touched & LISTS: want.append(k); continue
                if any(p == "errors" and far(e) <= far(o) for p, o in rawh.get(d, [])): continue
                if any(head.get(l) != full.get(l) for l in ("outcome_lists", "ignore_list", "outcome_held", "configuration")): free.add(k); waits += 1; continue
                want.append(k); continue
            got_ = rawh.get(d, [])
            if any(p == "errors" and far(e) <= far(o) for p, o in got_): continue
            if got_ and got_[0][0] != "errors":
                part, o = got_[0]
                if part == "ignored":
                    a = {i[:3]: i[3] for i in was["items"]}; b = {i[:3]: i[3] for i in now["items"]}
                    f = next((i for i in a if o["reason"] == f"q {i[0]} {i[1]} {i[2]}"), None)
                    if f and (b.get(f, 0) < a[f]): want.append(k); continue
                elif e["path"] in was["conf"]["debt"] and e["path"] not in now["conf"]["debt"]: want.append(k); continue
                if head.get("ignore_list") == full.get("ignore_list") and head.get("outcome_lists") == full.get("outcome_lists") and not touched & LISTS and not merging: want.append(k); continue
                free.add(k); skip += 1; continue
            if any(e["path"] in c["conf"][l] for c in (was, now) for l in ("history", "exclude")): free.add(k); skip += 1; continue
            want.append(k)
        miss = [k for k in want if k not in got]; more = [k for k in got if k not in want and k not in free]
        # set aside: 1, the refusal of a listed file's Citation changes through a node it does not name; 2, a position in another file; 3, a stale item or entry, where the lists change
        known = lambda k, side: 0
        named_ = {i[1] for c in (was, now) for i in c["items"]} | {p for c in (was, now) for p in c["conf"]["debt"]}
        if str(n) == os.environ.get("DUMP"):
            for nm, o in (("HEAD", head), ("full", full), ("hook", hook)): print(nm, ran(o), *[f"\n    {key(e)}" for p_ in ("errors", "ignored", "debt") for e in o.get(p_) or []]); 
            print(what, sorted(touched)); os.environ["KEEP"] = "1"; print(r.p); return
        for side, ks in (("miss", miss), ("more", more)):
            for k in ks:
                if known(k, side): aside[known(k, side)] = aside.get(known(k, side), 0) + 1; sample.setdefault(known(k, side), (n, what, k))
        miss, more = [k for k in miss if not known(k, "miss")], [k for k in more if not known(k, "more")]
        green += not head["errors"]; dots += dot
        for e in hook["errors"]:
            continue
            same = [k for k in rawh if k[0] == e["code"] and k[1].split(":")[0] == e["location"].split(":")[0] and k not in {key(x) for x in full["errors"]}]
            if same: kinds.setdefault("SHIFTED " + e["code"], []).append((n, "merge" if merging else "", what, same[0], key(e)))
        order = [e for e in full["errors"] if key(e) in got]
        if [strip(e) for e in order] != [strip(e) for e in hook["errors"]] and not more: kinds.setdefault("not byte for byte", []).append((what, [e for e in hook["errors"] if e not in full["errors"]][:1]))
        for e in full["errors"]: stats[e["code"]] = stats.get(e["code"], 0) + 1
        if miss or more:
            bad += 1
            kinds.setdefault(f"MISS {sorted({m[0] for m in miss})} MORE {sorted({m[0] for m in more})}", []).append((n, "merge" if merging else "", what, sorted(touched), miss[:2], more[:2], [k for k in rawh if any(k[1] == m[1] for m in miss + more)][:2]))
        # the other ways to ask
        norm = lambda e: (e["code"], e["location"], re.sub(r"\b(worktree|HEAD|staged|working) tree", "T tree", e["message"]).split("; adopting it")[0])
        if R.random() < .2:
            wt = ann(r.check("worktree", True)); wf = ann(r.check("worktree"))
            a = sorted({norm(e) for e in [*wt["errors"], *(wt.get("unfinished") or [])]}); b = sorted({norm(e) for e in hook["errors"]})
            if a != b: kinds.setdefault("worktree differs " + str(sorted({x[0] for x in set(a) ^ set(b)})), []).append((n, what, [x for x in a if x not in b][:2], [x for x in b if x not in a][:2]))
            ed = ann(r.check("worktree", True, units="utf-16"))
            w = [key(e) for e in wf["errors"] if e["path"] in touched]; g = [key(e) for e in ed["errors"]]
            lst = lambda ks: sorted(k for k in ks if k[0] not in ("E-DEBT-STALE", "E-IGNORE-STALE"))
            if lst(w) != lst(g): kinds.setdefault("editor differs", []).append((n, what, [x for x in w if x not in g][:2], [x for x in g if x not in w][:2]))
        if keepgreen and full["errors"] and len(head["errors"]) < len(full["errors"]) and R.random() < .8 and "heal" not in what:
            S = before; r.git("merge", "--abort", ok=False); r.git("reset", "-q", "--hard"); r.git("clean", "-fdq"); continue
        r.git("commit", "-q", "--no-verify", "-m", "; ".join(what))
        if R.random() < .3:
            c = ann(r.check("HEAD", True)); a, b = {norm(e) for e in c["errors"]}, {norm(e) for e in hook["errors"]}
            if a != b: kinds.setdefault("HEAD --changed differs " + str(sorted({x[0] for x in a ^ b})), []).append((n, "merge" if merging else "", what, list(a - b)[:2], list(b - a)[:2]))
        if merging:   # the world follows the merge: judged once, then the first side's own text again, in a commit of its own
            pass
    print(f"seed {seed}: {n} commits, {bad} differ, {exempt} exempt, {skip} unknown (history/exclude); set aside {aside}; stale by waiting lists {waits}; from a green HEAD {green}; under .tessera/ {dots}; {P}", dict(sorted(stats.items())))
    for k, v in kinds.items():
        print("  ##", k, len(v)); [print("     ", x) for x in v[:3]]
    print('  aside', sample)
    if not os.environ.get("KEEP"): r.close()
if __name__ == "__main__": main()
