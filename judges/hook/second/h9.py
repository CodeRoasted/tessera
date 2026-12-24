"""Cases of mine: each prints what git commit does under the hook, and what the full check gives."""
import sys, os
os.environ.setdefault("TD", "/home/user/lab/trials/verdict9/h9"); Path = __import__("pathlib").Path; Path(os.environ["TD"]).mkdir(exist_ok=True)
from orc import *
only = sys.argv[1:]; NH = "# Names\n\n| Name | Meaning |\n|---|---|\n"
def cf(extra="", cite="", adr="", rem="", more="", files='"docs/n1.md", "docs/n2.md"', shape="", names=True, schema=15):
    return f'schema = {schema}\n[project]\nname = "x"\n' + ('' if rem else 'default_branch = "main"\n') + f'[allocator]\nremote = "{rem}"\n[registries.adr]\nprefix = "REC"\ntitle = "D"\ncounter_start = 1\n{adr}[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n{more}[registries.adr.document]\nkind = "markdown"\n[[registries.adr.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{{label}}. "\n{shape}' + (f'[global]\nfiles = [{files}]\nprefix = "TERM"\ntitle = "Names"\n[global.rows]\non = "table"\ncolumn = "Name"\n' if names else "") + extra + (f"[citations]\n{cite}" if cite else "")
def rec(n, *s): return f"# REC-{n} — D{n}\n" + "".join(f"\n## {i+1}. {t}\n\n{b}\n" for i, (t, b) in enumerate(s))
A, B, X = ("Notes", "Alpha body."), ("Scope", "Beta body."), ("Other", "Gamma text here.")
def ig(*it): return "schema = 1\n" + "".join(f'\n[[ignore]]\ncode = "{c}"\npath = "{p}"\n' + (f'address = "{a}"\n' if a else "") + f'count = {n}\nreason = "q"\n' for c, p, a, n in it)
def mk(name, files, remote=False, **k):
    r = R({REG: cf(rem="origin" if remote else "", **k), "docs/n1.md": NH, "docs/n2.md": NH, "docs/adr/REC-1.md": rec(1, A, B), "docs/adr/REC-2.md": rec(2, X), "a.md": "x\n", **files}, remote, name); b = r.root / "bin"; b.mkdir()
    (b / "tessr").write_text(f'#!/bin/sh\nPYTHONPATH={SRC} exec {sys.executable} -m tessr "$@"\n'); (b / "tessr").chmod(0o755); r.env["PATH"] = f"{b}:{r.env['PATH']}"
    q = r.t("setup", "hooks"); assert not q.returncode, q.stderr; return r
def lines(q): return [l[:230] for l in (q.stdout + q.stderr).splitlines() if "error[" in l or "next:" in l or "Traceback" in l or "CI will" in l]
def full(r, tree="staged"): q = r.t("check", "--tree", tree); return q.returncode, [l[13:150] for l in (q.stdout + q.stderr).splitlines() if "error[" in l]
def go(r, what, *args, cwd=None):
    """the full check of what is staged, then git commit under the hook"""
    f = full(r); q = subprocess.run(["git", "commit", "-m", what, *args], cwd=cwd or r.p, env=r.env, capture_output=True, text=True)
    print(f"  -- {what}\n     full {f[0]} {f[1]}\n     commit {q.returncode}", *["\n       " + l for l in lines(q)]); return q
def case(f):
    if __name__ == "__main__" and (not only or f.__name__ in only):
        print("####", f.__name__, "|", (f.__doc__ or "").strip(), flush=True)
        try: f()
        except Exception as e: import traceback; print("!!"); traceback.print_exc(limit=5, file=sys.stdout)
def merge(r, b, *a): return subprocess.run(["git", "merge", "--no-ff", "-m", "m", *a, b], cwd=r.p, env=r.env, capture_output=True, text=True)

@case
def uncovered():
    """a longer name leaves its row; the shorter, retired, name it covered is now cited in a file nobody touches"""
    r = mk("un", {"docs/n1.md": NH + "| Rod | x |\n", "docs/n2.md": NH + "| Piston Rod | y |\n| Shaft | z |\n", "b.md": "The Piston Rod turns.\n"})
    print(r.t("retire", "TERM-1", "--force").stderr[-300:]); r.commit("retired Rod"); print("  HEAD", full(r, "HEAD"))
    print(r.t("retire", "TERM-2", "--force").stderr[-300:]); r.commit("x"); print("  HEAD, both retired", full(r, "HEAD"))
    r.write({"docs/n2.md": NH + "| Shaft | z |\n"}); r.git("add", "-A"); go(r, "the row of Piston Rod removed"); print("  HEAD", full(r, "HEAD")); r.close()
@case
def uncovered2():
    """the same, the longer name renamed away by the change instead of retired"""
    r = mk("u2", {"docs/n1.md": NH + "| Rod | x |\n", "docs/n2.md": NH + "| Piston Rod | y |\n| Shaft | z |\n", "b.md": "The Piston Rod turns.\n"})
    r.t("retire", "TERM-1", "--by", "TERM-3"); r.commit("retired Rod"); print("  HEAD", full(r, "HEAD"))
    r.write({"docs/n2.md": NH + "| Shaft | z |\n"}); r.git("add", "-A"); go(r, "the row of Piston Rod removed"); r.close()
@case
def merge_ours():
    """a.md cites REC-1.1; the side retitles and moves it, both sides edit it; the conflict settled as ours, or theirs; no file of the change is a.md"""
    for how in ("--ours", "--theirs", "sours"):
        r = mk("mo", {"a.md": "See REC-1.1.\n"})
        r.git("checkout", "-q", "-b", "side"); r.write({"docs/adr/REC-1.md": rec(1, X, ("Notes", "Alpha body."), B), "s.txt": "1\n"}); r.commit("side")
        r.git("checkout", "-q", "main"); r.write({"docs/adr/REC-1.md": rec(1, A, ("Scope", "Beta body, edited."))}); r.commit("main"); print("  HEAD", full(r, "HEAD"), "side", full(r, "side"))
        if how == "sours": q = merge(r, "side", "-s", "ours"); print("  -s ours", q.returncode, lines(q))
        else: merge(r, "side"); r.git("checkout", how, "docs/adr/REC-1.md"); r.git("add", "-A"); go(r, "settled " + how)
        print("  HEAD", full(r, "HEAD")); r.close()
@case
def merge_cited_on_side():
    """the side adds the citing file and main moves the section: clean merge; then the same with a conflict elsewhere"""
    for conflict in (False, True):
        r = mk("mc", {}); r.git("checkout", "-q", "-b", "side"); r.write({"b.md": "See REC-1.1.\n", "t.txt": "s\n"}); r.commit("side")
        r.git("checkout", "-q", "main"); r.write({"docs/adr/REC-1.md": rec(1, X, A, B), **({"t.txt": "m\n"} if conflict else {})}); r.commit("main"); q = merge(r, "side"); print("  merge", q.returncode, lines(q))
        if conflict: r.write({"t.txt": "both\n"}); r.git("add", "-A"); go(r, "settled")
        print("  HEAD", full(r, "HEAD")); r.close()
@case
def worktree():
    """a commit from a linked worktree, git commit <path>, git commit -a, --amend, an empty commit"""
    r = mk("wt", {"a.md": "See REC-1.1.\n", "c.md": "See REC-9.\n"}); r.git("worktree", "add", "-q", "../w", "-b", "w"); w = r.root / "w"
    def run(what, *a, p=w):
        q = subprocess.run(["git", *a], cwd=p, env=r.env, capture_output=True, text=True); print(f"  {what}: {q.returncode}", *["\n       " + l for l in lines(q)])
    (w / "docs/adr/REC-1.md").write_text(rec(1, X, B)); run("retitle, commit -am", "commit", "-am", "x"); run("retitle, commit <path>", "commit", "-m", "x", "docs/adr/REC-1.md")
    (w / "n.txt").write_text("1"); run("add", "add", "n.txt"); run("innocent path beside a bad unstaged edit", "commit", "-m", "n", "n.txt"); run("amend with -a", "commit", "--amend", "-a", "--no-edit"); run("empty", "commit", "--allow-empty", "-m", "e")
    (w / "c.md").write_text("See REC-9.\nmore\n"); run("a file that holds an old finding", "commit", "-m", "c", "c.md"); r.git("worktree", "remove", "--force", "../w"); r.close()
@case
def initial():
    """the first commit of an orphan branch, and of a repository"""
    r = mk("in", {"c.md": "See REC-9.\n"}); r.git("checkout", "-q", "--orphan", "o"); r.git("add", "-A"); go(r, "orphan"); r.write({"c.md": "x\n"}); r.git("add", "-A"); go(r, "orphan repaired"); r.close()
@case
def copies():
    """an Entry's file copied, moved with the copy left, moved and the recorded path taken by another file, in one commit"""
    r = mk("co", {"a.md": "See REC-1.1.\n"}); r.write({"docs/adr/two.md": rec(1, A, B)}); r.git("add", "-A"); go(r, "copy"); r.git("reset", "-q", "--hard")
    r.git("mv", "docs/adr/REC-1.md", "docs/adr/z.md"); r.write({"docs/adr/REC-1.md": "# Another\n"}); r.git("add", "-A"); go(r, "moved, its place taken"); r.git("reset", "-q", "--hard")
    a, b = r.read("docs/adr/REC-1.md"), r.read("docs/adr/REC-2.md"); r.write({"docs/adr/REC-1.md": b, "docs/adr/REC-2.md": a}); r.git("add", "-A"); go(r, "two files exchanged"); r.git("reset", "-q", "--hard")
    r.git("mv", "docs/adr/REC-1.md", "docs/adr/z.md"); r.git("add", "-A"); go(r, "moved"); r.write({"docs/adr/y.md": r.read("docs/adr/z.md")}); r.git("add", "-A"); go(r, "then copied: which file is REC-1's"); r.git("rm", "-q", "--cached", "docs/adr/z.md"); (r.p / "docs/adr/z.md").unlink(missing_ok=True); r.git("add", "-A"); go(r, "then the first gone"); r.close()
@case
def link_kinds():
    """links through a symlink, a folder, a space, a case, a file that becomes a folder"""
    r = mk("lk", {"u/a b.md": "# T\n\n## Part\n", "a.md": "A [l](u/a%20b.md#part), [d](u), [e](u/).\n", "b.md": "A [f](k#part) x.\n\nA [g](/u/a%20b.md) y.\n", "k": "text\n", "c.md": "A [g](./u/../k) y.\n"}); print("  HEAD", full(r, "HEAD"))
    r.git("mv", "u/a b.md", "u/A b.md"); go(r, "case of the file"); r.git("reset", "-q", "--hard"); r.git("rm", "-qr", "u"); go(r, "folder gone"); r.git("reset", "-q", "--hard")
    r.git("rm", "-q", "k"); r.write({"k/x.md": "x\n"}); r.git("add", "-A"); go(r, "k becomes a folder"); r.git("reset", "-q", "--hard"); r.git("rm", "-qr", "k"); os.symlink("u", r.p / "k"); r.git("add", "-A"); go(r, "k becomes a symlink"); r.git("reset", "-q", "--hard")
    r.git("mv", "k", "k2"); go(r, "k renamed"); r.close()
@case
def patterns():
    """exclude and history patterns that a rename takes a file out of, or into; the debt of a renamed file"""
    r = mk("pa", {"old/a.md": "See REC-9.\n", "h/a.md": "See REC-9.\n", "d.md": "See REC-9.\n", "e.md": "A [l](old/a.md) x.\n"}, cite='exclude = ["old/**"]\nhistory = ["h/**"]\ndebt = ["d.md"]\n'); print("  HEAD", full(r, "HEAD"))
    r.git("mv", "old/a.md", "new.md"); go(r, "out of exclude"); r.git("reset", "-q", "--hard"); r.git("mv", "d.md", "old/d.md"); go(r, "a debt file into exclude"); r.git("reset", "-q", "--hard")
    r.git("mv", "d.md", "d2.md"); go(r, "a debt file renamed"); r.git("reset", "-q", "--hard"); r.write({"d.md": "See REC-1.\n"}); r.git("add", "-A"); go(r, "debt paid"); r.write({REG: r.read(REG).replace('debt = ["d.md"]\n', "")}); r.git("add", "-A"); go(r, "with its entry"); print("  HEAD", full(r, "HEAD")); r.close()
