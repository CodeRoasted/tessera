"""Random histories of a branch that cites sections, and what `tessr sync` must keep over each (ADR-6.2, AC-57): its plan
lists what it writes, it clears no refusal nobody proved, a branch it leaves green lands green, as a merge and as a
squash, and every Citation still names the section it named when its line was written. Sections are renamed, edited,
moved, exchanged, dropped and doubled, drafts and names minted and cited, files renamed, by commits, in the index and in
the working tree, over up to three branches. A section holds its identity in its body (`u<n>`), a citing line its own in
its first word (`L<n>`), so a verdict here never asks the engine.

    PYTHONPATH=src:tests python -m support.sync_histories <directory> <first seed> <count>

prints each seed's outcome and, for each promise broken, `BAD` with the history. A seed's history depends on nothing
else; from 3000 on, the histories dwell on renames and edits of few sections."""

from __future__ import annotations

import json
import random
import re
import shutil
import sys
import traceback
from pathlib import Path

from support import world as w
from support.landedrepo import DECISIONS, MOVES, REGISTRIES, directory, landed, write

GLOBAL = """
[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
CFG = REGISTRIES.replace(DECISIONS, GLOBAL + DECISIONS) + directory("nte", "NTE", "docs/nte")
ADDR = re.compile(r"\b(DEC-(?:draft-[0-9a-z]+-)?\d+)\.(\d+)\b")


class Fz:
    def __init__(s, seed):
        s.seed = seed
        s.r = random.Random(seed)
        s.n = 0
        s.mean = {}
        s.log = []
        s.bad = []
        s.drafts = 0
        s.names = 0
        s.hot = seed >= 3000
        s.past = False

    def t(s, *a, env=None):
        r = s.w.tessr(s.repo, *a, env=env)
        return r

    def j(s, *a):
        r = s.t(*a, "--json")
        try:
            return r.code, r.json()
        except Exception:
            return r.code, {"raw": r.out + r.err}

    def g(s, *a, check=True):
        return s.w.git(s.repo, *a, check=check)

    def fresh(s):
        s.n += 1
        return s.n

    # documents: parsed back from the file each time
    def docs(s, read=None):
        out = {}
        for p in sorted((s.repo / "docs/dec").glob("DEC-*.md")):
            x = p.read_text("utf-8")
            m = re.match(r"# (DEC-draft-[0-9a-z]+-[0-9]+)", x)
            if m is None and "draft" in p.name:
                continue
            out[m[1] if m else "DEC-%d" % int(p.name.split("-")[1])] = (p, s.parse(x))
        return out

    def parse(s, text):
        head, *rest = re.split(r"(?m)^## \d+\. ", text)
        secs = []
        for x in rest:
            t, _, b = x.partition("\n")
            secs.append((t, b.strip("\n")))
        return head, secs

    def put(s, p, head, secs):
        write(
            s.repo,
            {str(p.relative_to(s.repo)): head + "".join(f"## {i}. {t}\n\n{b}\n\n" for i, (t, b) in enumerate(secs, 1))},
        )

    def uid(s, b):
        m = re.search(r"\bu(\d+)\b", b)
        return m and m[1]

    def sec(s, u=None, cite=""):
        u = u or s.fresh()
        return (
            f"Title t{s.fresh()}{cite}",
            "\n".join([f"Body u{u}.", f"rev v{s.fresh()}.", *[f"filler {u}-{i}." for i in range(4)]]),
        )

    def somecite(s, mx=2):
        d = s.docs()
        c = []
        for _ in range(s.r.randint(1, mx)):
            k = s.r.choice(list(d))
            n = len(d[k][1][1])
            if n:
                c.append(f"{k}.{s.r.randint(1, n)}")
        return c

    def op(s, allow_new=True):
        r = s.r
        d = s.docs()
        k = r.choice(list(d))
        k = "DEC-1" if s.hot and r.random() < 0.6 else k
        p, (h, secs) = d[k]
        secs = list(secs)
        o = r.choices(
            [
                "cite",
                "rename",
                "body",
                "swap",
                "move",
                "drop",
                "dup",
                "insert",
                "both",
                "titlecite",
                "draft",
                "name",
                "bodycite",
                "prefixline",
                "citedraft",
                "mvfile",
                "todraft",
                "tidy",
            ],
            [6, 5, 5, 3, 4, 1, 1, 3, 0.6, 1.5, 1.2, 0.5, 2, 2, 1.5, 0.6, 1, 1]
            if not s.hot
            else [3, 12, 12, 1.5, 5, 0.7, 0.7, 2, 2, 4, 1.2, 0.3, 1.5, 2, 3, 0, 1.5, 2],
        )[0]
        n = len(secs)
        i = r.randrange(min(n, 3) if s.hot else n) if n else 0
        if o in ("cite", "prefixline"):
            f = s.repo / r.choice(["a.md", "b.md"])
            L = f.read_text("utf-8").splitlines()
            tag = s.fresh()
            new = f"L{tag}: see {' and '.join(s.somecite()) if o == 'cite' else 'nothing'}."
            L.insert(0 if o == "prefixline" else r.randint(0, len(L)), new)
            write(s.repo, {f.name: "\n".join(L) + "\n"})
        elif o == "bodycite" and n:
            t, b = secs[i]
            secs[i] = (t, b + f"\nL{s.fresh()}: see {' and '.join(s.somecite())}.")
            s.put(p, h, secs)
        elif o == "rename" and n:
            secs[i] = (f"Title t{s.fresh()}", secs[i][1])
            s.put(p, h, secs)
        elif o == "titlecite" and n:
            secs[i] = (f"Title t{s.fresh()} of {s.somecite(1)[0]}", secs[i][1])
            s.put(p, h, secs)
        elif o == "body" and n:
            t, b = secs[i]
            secs[i] = (t, re.sub(r"rev v\d+", f"rev v{s.fresh()}", b))
            s.put(p, h, secs)
        elif o == "both" and n:
            t, b = secs[i]
            secs[i] = (f"Title t{s.fresh()}", re.sub(r"rev v\d+", f"rev v{s.fresh()}", b))
            s.put(p, h, secs)
        elif o == "swap" and n > 1:
            m = r.randrange(n)
            secs[i], secs[m] = secs[m], secs[i]
            s.put(p, h, secs)
        elif o == "move" and n > 1:
            x = secs.pop(i)
            secs.insert(r.randint(0, n - 1), x)
            s.put(p, h, secs)
        elif o == "drop" and n > 2:
            secs.pop(i)
            s.put(p, h, secs)
        elif o == "dup" and n:
            secs.insert(r.randint(0, n), secs[i])
            s.put(p, h, secs)
        elif o == "insert":
            secs.insert(r.randint(0, n), s.sec())
            s.put(p, h, secs)
        elif o == "mvfile" and "draft" not in k:
            p.rename(p.with_name(p.name.replace(".md", f"-x{s.fresh()}.md"))) if s.r.random() < 1 else None
        elif o == "todraft" and n > 2:
            q = sorted((s.repo / "docs/dec").glob("*draft*.md"))
            if not q or not allow_new:
                return

            if q[0] == p:
                return
            x = secs.pop(i)
            s.put(p, h, secs)
            T = q[0].read_text("utf-8")
            h2, S2 = s.parse(T)
            s.put(q[0], h2 if h2.endswith("\n\n") else h2.rstrip("\n") + "\n\n", S2 + [x])
        elif o == "tidy":
            s.settle()
            s.repair()
        elif o == "draft" and allow_new and s.drafts < 4:
            s.drafts += 1
            reg = r.choice(["dec", "nte"])
            q = s.t("mint", reg, f"Draft {s.fresh()}", "--provisional")
            assert q.code == 0, q.out + q.err
        elif o == "name" and allow_new and s.names < 2:
            s.names += 1
            q = s.t(
                "mint", "lexicon", f"Name {'abcdefgh'[s.names]}{'abcdefghij'[s.fresh() % 10]}thing", "--provisional"
            )
            assert q.code == 0, q.out + q.err
        elif o == "citedraft":
            ids = [re.match(r"# (\S+?)[:\s]", x.read_text("utf-8") + " ") for x in s.repo.glob("docs/*/*draft*.md")]
            ids = [m[1] for m in ids if m]
            if not ids:
                return
            x = r.choice(ids)
            if n and r.random() < 0.5:
                secs[i] = (f"Title t{s.fresh()} about {x}", secs[i][1])
                s.put(p, h, secs)
            else:
                write(s.repo, {"a.md": (s.repo / "a.md").read_text("utf-8") + f"L{s.fresh()}: draft {x}.\n"})
        else:
            return
        s.log.append(f"{o} {k}.{i + 1}")

    def lines(s):
        out = {}
        for p in [s.repo / "a.md", s.repo / "b.md", *(s.repo / "docs/dec").glob("*.md")]:
            for l in p.read_text("utf-8").splitlines():
                m = re.match(r"(L\d+):", l)
                if m and p.exists():
                    out.setdefault(m[1], set()).add((l))
        return out

    def holds(s, l, d):
        out = []
        for a, k in ADDR.findall(l):
            e = d.get(a)
            k = int(k)
            out.append(s.uid(e[1][1][k - 1][1]) if e and k <= len(e[1][1]) else None)
        return out

    def settle(s, sync=False):
        """the lines new since the last commit take their meaning from the tree"""
        d = s.docs()
        for tag, ls in s.lines().items():
            if len(ls) > 1:
                s.mean[tag] = ("dup", None)
                continue
            l = next(iter(ls))
            old = s.mean.get(tag)
            if old is None:
                s.mean[tag] = (l, s.holds(l, d))
            elif old[0] == "dup":
                continue
            elif old[0] != l and not sync:
                s.mean[tag] = (l, s.holds(l, d))
            elif old[0] != l:
                s.mean[tag] = (l, old[1])

    def commit(s, msg, sync=False):
        s.settle(sync)
        s.g("add", "-A")
        if s.g("status", "--porcelain"):
            if msg != "sync" and not s.past:
                e = s.errs("--tree", "staged")
                if e and all(x[0] == "E-CITE-STALE" for x in e):
                    s.t("fix")
                    s.log.append("fix at the hook")
                    s.settle(True)
                    s.g("add", "-A")
                    e = s.errs("--tree", "staged")
                if e:
                    s.past = True
                    s.log.append(f"PAST THE HOOK {e[0]}")
            s.g("commit", "-q", "--no-verify", "-m", msg)
        s.log.append(f"[commit {msg}]")

    def errs(s, *a):
        c, x = s.j("check", *a)
        f = x.get("errors", x.get("error", [x]))
        f = f if isinstance(f, list) else [f]
        return sorted((e.get("code", "?"), e.get("location", "?")) for e in f)

    def fail(s, what, detail=""):
        s.bad.append((what, str(detail)[:1800]))

    def remote(s):
        return s.w.git(s.w.root / "remote.git", "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera")

    def syncjudge(s, label):
        pre = s.errs()
        before = (s.repo / MOVES).read_text("utf-8") if (s.repo / MOVES).exists() else ""
        refs = s.remote()
        snap = {
            p: p.read_bytes() for p in s.repo.rglob("*") if p.is_file() and ".git" not in p.relative_to(s.repo).parts
        }
        c0, plan = s.j("sync", "--plan")
        now = {
            p: p.read_bytes() for p in s.repo.rglob("*") if p.is_file() and ".git" not in p.relative_to(s.repo).parts
        }
        if now != snap or s.remote() != refs:
            s.fail("plan wrote")
        dg = ["--digest", plan["digest"]] if c0 == 0 and s.r.random() < 0.5 else []
        c1, act = s.j("sync", *dg)
        if c0 != c1:
            s.fail("plan/act exit differ", (c0, c1, plan if c0 else act))
        if c1:
            if s.remote() != refs:
                s.fail("refused after a grant", act)
            e = act.get("error", act)
            s.log.append(f"sync refused {e.get('code')}")
            s.refused = (e.get("code"), e)
            return pre, False
        s.refused = None
        after = (s.repo / MOVES).read_text("utf-8") if (s.repo / MOVES).exists() else ""
        added = [l for l in after.splitlines() if l not in before.splitlines()]
        {g.get("draft"): g["id"] for g in plan["grants"]}
        want = list(
            dict.fromkeys(
                [f"relink\t{x['id']}\t{x['path']}" for x in plan["relinks"]] + [x["line"] for x in plan["landing"]]
            )
        )
        if sorted(added) != sorted(w for w in want if w not in before.splitlines()):
            s.fail("moves lines: plan!=written", (want, added))
        for k in ("relinks", "landing"):
            if plan[k] != act[k]:
                s.fail(f"plan!=act {k}", (plan[k], act[k]))
        key = lambda xs: sorted(json.dumps(x, sort_keys=True) for x in xs)
        if key(plan["stale"]) != key(act["stale"]):
            s.fail("plan!=act stale", (plan["stale"], act["stale"]))
        got = {m.get("provisional") or m.get("adopt"): m.get("id") for m in act["mappings"]}
        if {g.get("draft", g.get("adopt")): g["id"] for g in plan["grants"]} != got:
            s.fail("plan!=act grants", (plan["grants"], act["mappings"]))
        if len(plan.get("bound", [])) != len(act["bound"]):
            s.fail("plan!=act bound", (plan.get("bound"), act["bound"]))
        s.stats = (len(plan["landing"]), len(plan["stale"]), len(plan["grants"]), len(plan["relinks"]))
        # each changed file is named by the plan
        named = (
            {x["path"] for x in plan["stale"]}
            | {x["path"] for x in plan["rewrites"]}
            | {x["path"] for x in plan["links"]}
            | {g["path"] for g in plan["grants"]}
            | {MOVES, "docs/lexicon.md", ".tessera/.gitattributes"}
            | {x["path"] for x in plan["days"]}
        )
        for p in s.repo.rglob("*"):
            if p.is_file() and ".git" not in p.relative_to(s.repo).parts and snap.get(p) != p.read_bytes():
                q = str(p.relative_to(s.repo))
                if q not in named:
                    s.fail("file written, not planned", q)
        post = s.errs()
        P = lambda es: {e for e in es if e[0] in ("E-CITE-IDENTITY",)}
        lines_rew = {(x["path"], x["line"]) for x in plan["stale"] + plan["rewrites"]}
        pI = {(l.rsplit(":", 2)[0], int(l.rsplit(":", 2)[1]), l) for _, l in P(pre)}
        for path, ln, l in pI:
            if (path, ln) not in lines_rew and ("E-CITE-IDENTITY", l) not in post:
                s.fail("sync cleared a refusal nobody proved", (l, want))
        if not pI and P(post):
            s.fail("sync made an identity refusal", (P(post), want))
        if any(e[0] == "E-MOVES-CONFLICT" for e in post) and not any(e[0] == "E-MOVES-CONFLICT" for e in pre):
            s.fail("sync wrote a conflict", want)
        c2, again = s.j("sync", "--plan")
        if c2:
            s.fail("second plan refused", again)
        elif (
            again["landing"]
            and any(x["line"] not in after.splitlines() for x in again["landing"])
            or again["stale"]
            or again["grants"]
            or again["relinks"]
        ):
            s.fail("second sync still writes", {k: again[k] for k in ("landing", "stale", "grants", "relinks")})
        elif again["landing"]:
            s.fail("landing listed twice", again["landing"])
        return pre, post

    def meaning(s, where, ignore=()):
        d = s.docs()
        for tag, ls in s.lines().items():
            m = s.mean.get(tag)
            if m is None or m[0] == "dup" or len(ls) > 1:
                continue
            h = s.holds(next(iter(ls)), d)
            if h != m[1] and None not in m[1]:
                s.fail(f"{where}: a citation changed its meaning", (tag, next(iter(ls)), "meant", m[1], "holds", h))

    def repair(s):
        """what a user does at a refusal: confirm, renumber or drop, by what the citation really meant"""
        for _ in range(8):
            c, x = s.j("check")
            f = [e for e in x.get("errors", []) if e["code"] == "E-CITE-IDENTITY"]
            done = False
            for e in f:
                path, ln, col = e["location"].rsplit(":", 2)
                l = (s.repo / path).read_text("utf-8").splitlines()[int(ln) - 1]
                m = re.match(r"L\d+", l)
                hit = ADDR.match(l, int(col) - 1)
                if not m or not hit or s.mean.get(m[0], ("dup",))[0] != l:
                    continue
                a = hit[0]
                idx = [q.start() for q in ADDR.finditer(l)].index(hit.start())
                u = s.mean[m[0]][1][idx]
                if u is None:
                    continue
                at = [
                    f"{k}.{i}" for k, (p, (h, S)) in s.docs().items() for i, (t, b) in enumerate(S, 1) if s.uid(b) == u
                ]
                if len(at) > 1:
                    continue
                q = s.t("fix", "confirm", a) if at == [a] else s.t("fix", "renumber", f"{a}={at[0] if at else '-'}")
                s.log.append(f"repair {a}->{at} {q.code} {'' if q.code == 0 else (q.out + q.err).splitlines()[0][:90]}")
                if q.code:
                    if "E-MOVES-CONFLICT" in q.out + q.err:
                        s.stuck = a
                    continue
                for tag, ls in s.lines().items():
                    if len(ls) == 1 and tag in s.mean and s.mean[tag][0] != "dup":
                        s.mean[tag] = (next(iter(ls)), s.mean[tag][1])
                if s.r.random() < 0.7:
                    b = s.errs()
                    if any(z[0] == "E-MOVES-CONFLICT" for z in b):
                        s.fail("repair wrote a conflict", s.log[-1])
                done = True
                break
            if not done:
                return

    def ops(s, k, **kw):
        for _ in range(k):
            s.op(**kw)

    def run(s, setup):
        setup(s)
        r = s.r
        main_moves = r.random() < 0.35
        other = r.random() < 0.3
        s.log.append("== topic")
        s.base = dict(s.mean)
        s.sides = {}
        s.g("switch", "-q", "-c", "topic")
        tainted = False

        def stretch(name, c):
            nonlocal tainted
            for i in range(c):
                s.ops(r.randint(1, 3))
                if r.random() < 0.3 and not s.syncq():
                    tainted = True
                s.commit(f"{name}{i}")

        def side(br, frm, c, back):
            s.g("switch", "-q", frm)
            save = dict(s.mean)
            s.mean = dict(s.base)
            if br != frm:
                s.g("switch", "-q", "-c", br)
            s.log.append(f"== {br}")
            for i in range(c):
                s.ops(r.randint(1, 2), allow_new=False)
                s.commit(f"{br}{i}")
            if br == "main":
                s.t("fix")
                s.commit("main fix", sync=True)
                e = s.errs("--tree", "HEAD")
                if e:
                    s.g("reset", "-q", "--hard", "origin/main")
                    s.log.append("main undone")
                else:
                    s.g("push", "-q", "--no-verify", "origin", "main")
            s.sides[br] = s.mean
            s.mean = save
            s.g("switch", "-q", back)
            s.log.append(f"== {back}")

        stretch("t", r.randint(0, 3))
        if other:
            side("other", "main", r.randint(1, 2), "topic")
        if main_moves:
            side("main", "main", r.randint(1, 2), "topic")
        stretch("t", r.randint(0, 2))
        for b, on in (("other", other), ("main", main_moves)):
            if on:
                keep = r.random() < 0.3
                try:
                    s.g("merge", "-q", "--no-commit", "--no-ff", b) if keep else s.g(
                        "merge", "-q", "--no-verify", "-m", f"merge {b}", b
                    )
                    s.log.append(f"merged {b}")
                except AssertionError:
                    s.g("merge", "--abort", check=False)
                    s.log.append(f"merge {b} conflicts")
                for tag, ls in s.lines().items():
                    th = s.sides[b].get(tag)
                    me = s.mean.get(tag)
                    if th and len(ls) == 1 and next(iter(ls)) == th[0] and (me is None or me[0] != th[0]):
                        s.mean[tag] = th
                if keep and r.random() < 0.5 and b == "main" and (s.repo / ".git/MERGE_HEAD").exists():
                    s.log.append("(merge left in progress)")
                    s.syncjudge("merging")
                    s.g("add", "-A")
                    s.g("commit", "-q", "--no-verify", "-m", "merge done")
                    continue
                if (s.repo / ".git/MERGE_HEAD").exists():
                    s.g("commit", "-q", "--no-verify", "-m", f"merge {b}")
                if r.random() < 0.5:
                    s.ops(1)
                    s.commit("after merge")
        x = r.random()
        s.ops(r.randint(0, 3))
        if x < 0.35:
            s.g("add", "-A")
            s.ops(r.randint(0, 2))
            s.log.append("(staged, then more)")
        elif x < 0.7:
            s.commit("last")
        else:
            s.log.append("(uncommitted)")
        if r.random() < 0.5:
            s.settle()
            s.repair()
        s.settle()  # what is uncommitted means what the tree holds now
        pre, post = s.syncjudge("final")
        if post is False:
            return "refused"
        s.commit("sync", sync=True)
        clean = not s.past and not [
            e for e in pre if e[0] not in ("E-CITE-STALE", "E-CITE-PROVISIONAL", "E-ENTRY-DRAFT")
        ]
        if clean:
            s.meaning("branch")
        branch = s.errs("--tree", "HEAD")
        if clean and branch and [e for e in branch]:
            s.fail("clean before, red after sync+commit", (pre, branch))
        # is the branch's own check green while what it lands is red?
        s.g("switch", "-q", "main")
        base = s.g("rev-parse", "HEAD")
        ff = s.g("merge-base", "main", "topic") == base
        if s.w.git(
            s.repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "Land", "topic", check=False
        ) is not None and not s.g("status", "--porcelain"):
            e = s.errs("--tree", "HEAD")
            if not branch and e:
                s.fail("green branch, red merge" if ff else "green branch, red merge (main ahead)", (e,))
            if not e and clean:
                s.meaning("merge")
            if ff:
                s.g("reset", "-q", "--hard", base)
                s.g("merge", "-q", "--squash", "topic")
                s.g("commit", "-q", "--no-verify", "--allow-empty", "-m", "Squash")
                e = s.errs("--tree", "HEAD")
                if not branch and e:
                    s.fail("green branch, red squash", (e,))
        else:
            s.g("merge", "--abort", check=False)
            s.log.append("landing conflicts")
        return f"{'clean' if clean else 'unclean'} {s.stats}"

    def syncq(s):
        s.settle()
        c, x = s.j("sync")
        s.log.append(f"sync {c} {x.get('error', {}).get('code', '') if c else [l['line'] for l in x['landing']]}")
        s.settle(True)
        return c == 0


def template(root):
    T = root / "template"
    if (T / "done").exists():
        return T
    wd = mk(T)
    f = Fz(0)
    f.w = wd
    try:
        F = {}
        names = ["DEC-001-first.md", "DEC-002-second.md"]
        for q in names:
            F["docs/dec/" + q] = (
                "# "
                + q[8:-3].title()
                + "\n\n"
                + "".join(f"## {i}. {t}\n\n{b}\n\n" for i, (t, b) in enumerate([f.sec() for _ in range(4)], 1))
            )
        F["a.md"] = (
            "".join(f"L{f.fresh()}: see DEC-1.{i}.\n" for i in (1, 2, 3)) + f"L{f.fresh()}: see DEC-2.1 and DEC-1.2.\n"
        )
        F["b.md"] = f"L{f.fresh()}: see DEC-1.2.\nL{f.fresh()}: see DEC-2.2 and DEC-2.3.\n"
        F["docs/lexicon.md"] = "# Names\n\n| ID | Name | Aliases |\n|---|---|---|\n"
        f.repo = landed(wd, F, CFG)
        f.settle()
        w.write_lf(T / "state.json", json.dumps([f.n, f.mean]))
    finally:
        wd.stop_all()
    w.write_lf(T / "done", "ok")
    return T


def mk(p):
    if p.exists():
        shutil.rmtree(p)
    p.mkdir(parents=True)
    return w.World(p)


def one(root, seed, tail=None):
    T = template(root)
    wd = mk(root / f"s{seed}")
    f = Fz(seed)
    f.w = wd
    try:
        for d in ("landed", "remote.git"):
            shutil.copytree(
                T / d,
                wd.root / d,
                symlinks=True,
                ignore=lambda p, ns: set(ns) & w.TEMPLATE_LEFT_BEHIND if p.endswith(".git/tessera") else set(),
            )
        f.repo = wd.root / "landed"
        wd.clones.append(f.repo)
        f.g("remote", "set-url", "origin", str(wd.root / "remote.git"))
        f.n, m = json.loads((T / "state.json").read_text("utf-8"))
        f.mean = {k: tuple(v) for k, v in m.items()}
        res = f.run(lambda s: None)
        if tail:
            tail(f)
    except Exception:
        res = "CRASH"
        f.fail("harness", traceback.format_exc()[-1500:])
    finally:
        wd.stop_all()
        shutil.rmtree(wd.root)
    return f, res


if __name__ == "__main__":
    where, first, count = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    for seed in range(first, first + count):
        f, res = one(where, seed)
        print(f"seed {seed}: {res} {f.refused[0] if getattr(f, 'refused', None) else ''}", flush=True)
        for found in f.bad:
            print("   BAD", *found, "\n   LOG", f.log, flush=True)
