"""journeys.py [name...]: every `next:` of a storage change that takes in files already there, followed with the hook installed."""
import sys, re, json, subprocess
from lib import *
only = sys.argv[1:]; N = "# Names\n\n| Name | Meaning |\n|---|---|\n"
def cfg(path="docs/dec", excl=(), remote="", file_name=None, cand=None, more="", rules=None):
    return f'''schema = 15
[project]
name = "x"
{"" if remote else 'default_branch = "main"'}
[allocator]
remote = "{remote}"
''' + (f'''[registries.dec]
prefix = "DEC"
title = "D"
counter_start = 1
[registries.dec.storage]
kind = "directory"
path = "{path}"
''' + (f'file_name = "{file_name}"\n' if file_name else "") + (f'candidates = "{cand}"\n' if cand else "") + (f"exclude = {json.dumps(list(excl), ensure_ascii=False)}\n" if excl else "") if path else "") + (f'''[registries.rules]
prefix = "RL"
title = "R"
counter_start = 1
[registries.rules.storage]
kind = "file"
path = "{rules}"
[registries.rules.rows]
on = "heading"
level = 2
syntax = "{{id}} — {{title}}"
''' if rules else "") + more
class J(Repo):
    def __init__(s, name, files, remote=False):
        super().__init__(name, files, True, remote); b = s.root / "bin"; b.mkdir(); (b / "tessr").write_text(f'#!/bin/sh\nPYTHONPATH={SRC} exec {sys.executable} -m tessr "$@"\n'); (b / "tessr").chmod(0o755)
        s.env["PATH"] = f"{b}:{s.env['PATH']}"; print("   hooks:", s.tessr("setup", "hooks").returncode); s.remote = remote
    def hook(s, what):
        s.git("add", "-A"); r = subprocess.run(["git", "commit", "-qm", what], cwd=s.p, env=s.env, capture_output=True, text=True)
        print(f"   [{'PASS' if not r.returncode else 'REFUSED'}] commit: {what}"); out = r.stdout + r.stderr
        if r.returncode: print("      " + "\n      ".join(l for l in out.splitlines() if "error[" in l or "next:" in l))
        return r.returncode, re.findall(r"next: (.*)", out)
    def land(s):
        """a merge commit on main from the branch, judged before it lands"""
        b = s.git("rev-parse", "--abbrev-ref", "HEAD")
        if b != "main":
            s.git("checkout", "-q", "main"); r = subprocess.run(["git", "merge", "-q", "--no-ff", "-m", "land", b], cwd=s.p, env=s.env, capture_output=True, text=True); print(f"   [{'PASS' if not r.returncode else 'REFUSED'}] merge", (r.stdout + r.stderr)[:600] if r.returncode else "")
        c = s.tessr("check", "--tree", "HEAD"); print(f"   [{'PASS' if not c.returncode else 'REFUSED'}] check HEAD before it lands", "" if not c.returncode else "\n".join(l[:260] for l in c.stdout.splitlines() if "error[" in l))
        if s.remote: s.git("push", "-q", "origin", "main")
        if b != "main": s.git("checkout", "-q", b); s.git("merge", "-q", "--ff-only", "main")
    def run(s, line):
        r = subprocess.run(["bash", "-c", line], cwd=s.p, env=s.env, capture_output=True, text=True); print(f"   [{'PASS' if not r.returncode else 'REFUSED'}] $ {line}"); print("      " + (r.stdout + r.stderr)[:900].replace("\n", "\n      ")) if r.returncode or "resolve" in line or "adopt" in line else None; return r
def patterns(nx): return json.loads("[" + re.search(r'patterns? (".*") added to', nx)[1] + "]")
def journey(f):
    if __name__ == "__main__" and (not only or f.__name__ in only):
        for branch in (False, True):
            for remote in (False, True):
                print(f"#### {f.__name__} {'topic' if branch else 'main'} {'remote' if remote else 'local'}", flush=True)
                try: f(branch, remote)
                except Exception as e: import traceback; print("!!"); traceback.print_exc(limit=4, file=sys.stdout)
def begin(name, files, branch, remote, adopt=()):
    r = J(name, files, remote)
    for p in adopt:
        a = r.tessr("adopt", p); assert not a.returncode, a.stdout + a.stderr
    if adopt: r.commit("adopted"); r.git("push", "-q", "origin", "main") if remote else None
    if branch: r.git("checkout", "-qb", "topic")
    return r
@journey
def wide(branch, remote):
    O = "origin" if remote else ""; odd = ["docs/other/guide.md", "docs/other/a [1] b.md", "docs/other/qu'ote.md", "docs/!bang.md", "docs/other/é.md", "docs/#hash.md"]
    r = begin("wide", {".tessera/registries.toml": cfg(excl=["notes.md"], remote=O), "docs/dec/a.md": "# A\n\na\n", "docs/dec/notes.md": "# N\n", **{p: "# X\n" for p in odd}}, branch, remote, ["docs/dec/a.md"])
    r.write({".tessera/registries.toml": cfg("docs", ["notes.md"], O), "docs/dec/new.md": "# New\n"}); code, nx = r.hook("widen")
    if not code: print("   ?? passed"); return
    print("   distinct next:", len(set(nx))); pats = patterns(nx[0]); print("   ", pats)
    r.git("reset", "-q", "--hard"); r.git("clean", "-fdq")
    r.write({".tessera/registries.toml": cfg("docs/dec", ["notes.md", *pats], O)}); r.hook("the patterns alone"); r.land()
    r.write({".tessera/registries.toml": cfg("docs", ["notes.md", *pats], O)}); r.hook("then this change"); r.land(); r.run("tessr resolve DEC-1")
    r.write({".tessera/registries.toml": cfg("docs", ["notes.md", *[p for p in pats if "guide" not in p]], O)}); r.hook("a pattern removed"); r.land(); r.git("checkout", "-q", "main"); r.run("tessr adopt docs/other/guide.md"); r.run("tessr check"); r.close()
@journey
def taken(branch, remote):
    O = "origin" if remote else ""
    r = begin("taken", {".tessera/registries.toml": cfg(remote=O), "docs/dec/a.md": "# A\n\na\n", "docs/dec/b.md": "# B\n\nb\n", "docs/a.md": "# other a\n", "docs/b.md": "# other b\n", "docs/z.md": "# z\n"}, branch, remote, ["docs/dec/a.md", "docs/dec/b.md"])
    r.write({".tessera/registries.toml": cfg("docs", remote=O)}); code, nx = r.hook("widen"); print("   distinct next:", len(set(nx))); r.git("reset", "-q", "--hard")
    before = r.tessr("resolve", "DEC-1", "DEC-2").stdout
    r.git("mv", "docs/dec/a.md", "docs/dec/a-one.md"); r.git("mv", "docs/dec/b.md", "docs/dec/b-two.md"); r.hook("the renames alone"); r.land(); r.run("tessr sync")
    r.write({".tessera/registries.toml": cfg("docs", remote=O)}); code, nx = r.hook("make this change again")
    if code:
        pats = patterns(nx[0]); r.git("reset", "-q", "--hard"); r.write({".tessera/registries.toml": cfg(excl=pats, remote=O)}); r.hook("the patterns alone"); r.land(); r.write({".tessera/registries.toml": cfg("docs", pats, O)}); r.hook("then this change"); r.land()
    r.run("tessr resolve DEC-1; tessr resolve DEC-2"); r.close()
@journey
def rows(branch, remote):
    O = "origin" if remote else ""
    row = lambda *n: "# R\n" + "".join(f"\n## RL-{i} — r{i}\n\nx\n" for i in n)
    r = begin("rows", {".tessera/registries.toml": cfg(None, remote=O, rules="docs/rules.md"), "docs/rules.md": row(1), "docs/more.md": row(1, 2, 3)}, branch, remote)
    r.write({".tessera/registries.toml": cfg(None, remote=O, rules="docs/more.md")}); code, nx = r.hook("move the rows"); r.git("reset", "-q", "--hard")
    if code:
        r.write({".tessera/registries.toml": cfg(None, remote=O, rules="docs/more.md"), "docs/more.md": row(1)}); r.hook("the change without the rows"); r.land()
        r.write({"docs/more.md": row(1, 2, 3)}); m = re.search(r"tessr adopt .*", nx[0]); r.run(m[0]); r.run(m[0].replace(" --plan", "")); r.hook("written back"); r.land()
    r.close()
@journey
def undecided(branch, remote):
    O = "origin" if remote else ""
    r = begin("undec", {".tessera/registries.toml": cfg("docs/dec", remote=O, file_name="{n:03}-{title}.md"), "tech/001-a.md": "# A\n", "tech/002-b.md": "# B\n", "tech/002-c.md": "# C\n", "tech/notes.md": "# N\n"}, branch, remote)
    r.write({".tessera/registries.toml": cfg("tech", remote=O, file_name="{n:03}-{title}.md")}); code, nx = r.hook("redeclare"); print("   distinct next:", len(set(nx)))
    if code:
        pats = patterns(nx[0]); r.git("reset", "-q", "--hard"); r.write({".tessera/registries.toml": cfg("docs/dec", pats, O, file_name="{n:03}-{title}.md")}); r.hook("the patterns alone"); r.land(); r.write({".tessera/registries.toml": cfg("tech", pats, O, file_name="{n:03}-{title}.md")}); r.hook("then this change"); r.land()
    r.git("checkout", "-q", "main"); r.run("tessr setup converge"); r.run("tessr check"); r.close()
@journey
def twice(branch, remote):
    """candidates or template change; an old finding stands elsewhere"""
    O = "origin" if remote else ""
    r = begin("tw", {".tessera/registries.toml": cfg("docs/dec", remote=O, file_name="{n:03}-{title}.md", cand="named"), "docs/dec/001-a.md": "# A\n", "docs/dec/notes.md": "# N\n", "docs/dec/x y.md": "# N\n", "README.md": "See DEC-9.\n"}, branch, remote)
    r.write({".tessera/registries.toml": cfg("docs/dec", remote=O, file_name="{n:03}-{title}.md")}); code, nx = r.hook("candidates all"); print("   distinct next:", len(set(nx)))
    if code:
        pats = patterns(nx[0]); r.git("reset", "-q", "--hard"); r.write({".tessera/registries.toml": cfg("docs/dec", pats, O, file_name="{n:03}-{title}.md", cand="named")}); r.hook("the patterns alone"); r.land(); r.write({".tessera/registries.toml": cfg("docs/dec", pats, O, file_name="{n:03}-{title}.md")}); r.hook("then this change"); r.land()
    r.close()
