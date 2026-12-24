from h1 import *
import os
def hooks(r):
    b=r.root/"bin"; b.mkdir(exist_ok=True); (b/"tessr").write_text(f'#!/bin/sh\nPYTHONPATH={SRC} exec {sys.executable} -m tessr "$@"\n'); (b/"tessr").chmod(0o755)
    r.env["PATH"]=f"{b}:{os.environ['PATH']}"; print("hooks:",r.tessr("setup","hooks").stdout.strip()[-200:])
@case
def merge_hook():
    """an accepted E-CITE-STALE on both branches; main adds a key; the topic merges main with no conflict"""
    for how in ("item","debt","item-section"):
        r=mk("mh",{"docs/adr/REC-1.md":rec(1,A),"a.md":"See REC-1.1.\n"}); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.commit("moved to .2")
        if how=="debt": r.write({".tessera/registries.toml":conf(debt='debt = ["a.md"]\n')})
        else: r.write({".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))})
        r.commit("accepted, landed"); show(r,how+": HEAD green")
        r.git("checkout","-qb","t"); r.write({"t.txt":"1"}); r.commit("topic"); r.git("checkout","-q","main")
        r.write({".tessera/registries.toml":conf(debt='debt = ["a.md"]\n' if how=="debt" else "").replace('title = "D"','title = "E"')}); r.commit("a key on main"); show(r,"main green")
        r.git("checkout","-q","t"); r.stop(); hooks(r)
        q=subprocess.run(["git","merge","--no-ff","-m","m","main"],cwd=r.p,env=r.env,capture_output=True,text=True); print("merge exit",q.returncode,q.stdout,q.stderr)
        if q.returncode: r.git("add","-A"); print("full check of what it holds:",r.tessr("check","--tree","staged").stdout)
        r.close()
@case
def drafted_adoption():
    """a file that states REC-9, its adoption drafted on a branch; REC-9.2 cited; section 2 taken out"""
    r=mk("dad",{"docs/adr/REC-1.md":rec(1,A),"x.md":"x\n"}); r.git("checkout","-qb","t")
    print(r.tessr("draft","start").stdout); r.write({"docs/adr/REC-9.md":rec(9,A,X)}); r.git("add","-A"); q=r.tessr("adopt","docs/adr/REC-9.md"); print(q.stdout,q.stderr); print((r.p/".tessera/moves").read_text())
    r.write({"a.md":"See REC-9.2.\n","b.md":"See REC-9.\n"}); r.commit("cited"); show(r,"HEAD")
    r.stage({"docs/adr/REC-9.md":rec(9,A)}); show(r,"section 2 removed from the file"); print("hook",r.tessr("system","pre-commit").returncode)
    r.git("reset","-q","--hard"); r.git("rm","-q","docs/adr/REC-9.md"); show(r,"file removed"); r.close()
@case
def symlink_target():
    import os
    r=mk("sl",{"docs/adr/REC-1.md":rec(1,A),"real/t.md":"# T\n\n## Part\n","x.md":"x\n"})
    os.symlink("real/t.md",r.p/"l.md"); r.write({"a.md":"A [l](l.md#part) here.\n","b.md":"A [l](l.md) x.\n"}); r.commit("links"); show(r,"HEAD")
    r.stage({"real/t.md":"# T\n\n## Other\n"}); show(r,"real heading retitled"); r.git("reset","-q","--hard"); r.git("rm","-q","real/t.md"); show(r,"real removed"); r.close()
