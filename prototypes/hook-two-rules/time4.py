import os, sys, subprocess, time, statistics, shutil
from pathlib import Path
kind=sys.argv[1]; SRC=os.environ.get("SRC","/home/user/wt/hook-build/src")
T=Path("/home/user/lab/trials/design4")/("t-"+kind); shutil.rmtree(T,ignore_errors=True); T.mkdir()
env={**os.environ,"HOME":str(T),"XDG_RUNTIME_DIR":str(T),"PYTHONPATH":SRC,**{f"GIT_{w}_{k}":x for w in("AUTHOR","COMMITTER") for k,x in(("NAME","a"),("EMAIL","a@b"))}}
r=T/"r"
def run(*a,ok=True):
    p=subprocess.run(a,cwd=r,env=env,capture_output=True,text=True)
    if ok and p.returncode: raise SystemExit(f"{a}: {p.stdout}{p.stderr}")
    return p
tessr=lambda *a,ok=False: run(sys.executable,"-m","tessr",*a,ok=ok)
CONF=Path("/home/user/lab/verdict6/cost.py").read_text().split("CONF = '''")[1].split("'''")[0]
def rec(i,n,c): return f"# REC-{i} — D{i}\n"+"".join(f"\n## {s}. S{s}\n\nText {i} {s}.\n"+"".join(f"See REC-{(i*7+s*3+q)%n+1}.{q%4+1} here.\n" for q in range(c)) for s in range(1,5))
if kind=="this":
    subprocess.run(["git","clone","-q","--no-local","file:///home/user/lab/trials/verdict6/full.git",str(r)],check=True)
    pass
    subprocess.run(["git","fetch","-q","origin","+refs/tessera/*:refs/tessera/*"],cwd=r,check=True)
    print(run("git","log","-1","--oneline").stdout)
else:
    debt=kind.endswith("d"); n,c=map(int,kind.rstrip("d").split("x")); r.mkdir(); run("git","init","-q","-b","main")
    fs={".tessera/registries.toml":CONF+("[citations]\ndebt = [\"notes/x.md\"]\n" if debt else ""),"README.md":"# R\n","notes/x.md":"See REC-99999.\n" if debt else "x\n",**{f"docs/adr/REC-{i}.md":rec(i,n,c) for i in range(1,n+1)}}
    for p,t in fs.items(): f=r/p; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(t)
    run("git","add","-A"); run("git","commit","-qm","0"); tessr("setup","converge",ok=True); run("git","add","-A"); run("git","commit","-qm","1","--allow-empty")
def t(name,edit,k=6):
    out={"changed":[],"full":[]}; e={}
    for i in range(k):
        edit(i); run("git","add","-A")
        for m in (("changed","full") if i%2 else ("full","changed")):
            s=time.perf_counter(); p=tessr("check","--tree","staged",*(["--changed"] if m=="changed" else [])); out[m].append(time.perf_counter()-s); e[m]=(p.returncode,(p.stdout.splitlines() or [""])[0])
        run("git","commit","-qnm","x")
    print(kind,name,*(f"{m}: {statistics.median(x):.2f} [{min(x):.2f}-{max(x):.2f}]" for m,x in out.items()),e,flush=True)
s=time.perf_counter(); p=tessr("check"); print(kind,"cold",round(time.perf_counter()-s,2),(p.stdout+p.stderr)[-250:])
readme=lambda i:(r/"README.md").write_text(f"# R\n\n{i} {time.time_ns()}\n")
t("warm",readme,2); t("readme",readme)
d=next(iter(sorted(x for x in (r/"docs/adr").glob("*.md") if "ADR-007" in x.name or x.name=="REC-7.md")))
t("cited document",lambda i:d.write_text(d.read_text()+f"\n{i} more\n"))
tessr("system","engine","stop"); shutil.rmtree(T,ignore_errors=True)
