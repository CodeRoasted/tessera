from h1 import *
from c2 import hooks
def merge(r): return subprocess.run(["git","merge","--no-ff","-m","m","main"],cwd=r.p,env=r.env,capture_output=True,text=True)
@case
def merge_hook2():
    """accepted section findings, by code; main adds a key, or an unrelated debt entry; or main brings the acceptance itself"""
    for how in ("item STALE","debt STALE","debt SECTION","debt IDENTITY","main accepts","no .tessera"):
        r=mk("m2",{"docs/adr/REC-1.md":rec(1,A),"a.md":"See REC-1.1.\n" if "SECTION" not in how else "x\n"})
        sec=rec(1,X,A) if "IDENTITY" not in how else rec(1,("Q","Wholly other words."))
        r.write({"docs/adr/REC-1.md":sec}); 
        if "SECTION" in how: r.write({"a.md":"See REC-1.7.\n"})
        r.commit("moved")
        L='debt = ["a.md"]\n'; acc={".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))} if how[0]=="i" else {".tessera/registries.toml":conf(debt=L)}
        if how!="main accepts": r.write(acc); r.commit("accepted, landed")
        r.git("checkout","-qb","t"); r.write({"t.txt":"1"}); r.commit("topic"); r.git("checkout","-q","main")
        if how=="main accepts": r.write(acc); r.commit("accepted on main")
        elif how=="no .tessera": r.write({"m.txt":"1"}); r.commit("m")
        else: r.write({".tessera/registries.toml":conf(debt=L if how[0]=="d" else "").replace('title = "D"','title = "E"')}); r.commit("a key on main")
        print("==",how,"| main full:",r.tessr("check","--tree","HEAD").stdout.splitlines()[0]); r.git("checkout","-q","t"); r.stop(); import io,contextlib
        with contextlib.redirect_stdout(io.StringIO()): hooks(r)
        q=merge(r); print("  merge exit",q.returncode,"\n   ".join([""]+[l[:230] for l in (q.stdout+q.stderr).splitlines() if "error" in l or "next" in l]))
        if q.returncode:
            print("  full check of the merged index:",r.tessr("check","--tree","staged").stdout.splitlines()[0])
            c=subprocess.run(["git","commit","-q","-m","m"],cwd=r.p,env=r.env,capture_output=True,text=True); print("  then git commit (pre-commit hook): exit",c.returncode)
        r.close()
