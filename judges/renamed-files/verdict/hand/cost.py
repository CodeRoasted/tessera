"""cost.py prep|time : `check`, `check --changed`, a commit through the hook; build under test and origin/main, medians."""
import sys,time,statistics as st,random; from w import *
C=ROOT/"cost"; ENV={**os.environ,"HOME":str(HOME),"GIT_CONFIG_NOSYSTEM":"1","NO_COLOR":"1","PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"0"}
def env(b): return {**ENV,"PYTHONPATH":BUILDS[b]+"/src","PATH":str(C/f"bin-{b}")+":"+os.environ["PATH"]}
def run(b,c,d,ok=False):
    t=time.time(); p=subprocess.run(c,shell=True,cwd=d,env=env(b),capture_output=True,text=True); t=time.time()-t
    if p.returncode and not ok: raise SystemExit(f"{b} {c}: {p.returncode}\n{p.stdout[-1500:]}{p.stderr[-1500:]}")
    return t,p
def prep():
    shutil.rmtree(C,ignore_errors=True); C.mkdir()
    for b in BUILDS:
        (C/f"bin-{b}").mkdir(); f=C/f"bin-{b}/tessr"; f.write_text(f"#!/bin/sh\nPYTHONPATH={BUILDS[b]}/src exec python3 -m tessr \"$@\"\n"); f.chmod(0o755)
    # a repository of many old entries and renames
    r=R("new","many",verbose=False); N=1000; rnd=random.Random(7)
    docs={f"n{i:04}":text(f"q{i}",600,True) for i in range(N)}
    for n,t in docs.items(): r.w(n,t)
    r.w(".tessera/registries.toml",CFG%""); r.x("git checkout -q -B main"); r.c("root",push=False); r.x("git push -q -u origin main"); r.x("git remote set-head origin main"); r.t("sync")
    p=r.t("adopt "+" ".join(f"docs/notes/{n}.md" for n in docs)); assert p.returncode==0,p.stderr[-800:]
    r.c("adopted"); r.w(".tessera/registries.toml",CFG%SHAPE); r.c("shape")
    names=list(docs)
    for k in range(60):
        for j in range(10): 
            i=rnd.randrange(N); new=f"m{k:02}{j}-{i}"; r.x(f"git mv docs/notes/{names[i]}.md docs/notes/{new}.md"); names[i]=new
        r.c(f"moves {k}"); p=r.t("sync"); assert p.returncode==0,p.stderr
        for j in range(5):
            i=rnd.randrange(N); f=r.d/f"docs/notes/{names[i]}.md"; f.write_text(f.read_text().replace(" ","-",1) if 0 else f.read_text()[:-2]+"q\n")
        r.c(f"edits {k}")
    print("ledger commits",r.x("git rev-list --count refs/tessera/alloc/notes",ok=True).stdout, r.t("check").stdout[:200])
    for b in BUILDS: shutil.copytree(r.root,C/f"many-{b}",symlinks=True)
    # this repository, its full clone, at origin/main, its ledgers fetched
    for b in BUILDS:
        d=C/f"repo-{b}"; subprocess.run(["git","clone","-q","https://github.com/CodeRoasted/tessera",str(d)],check=True,env=ENV)
        subprocess.run("git fetch -q origin 'refs/tessera/*:refs/tessera/*'",shell=True,cwd=d,env=ENV); subprocess.run("git checkout -q -B main 0e2b496949f6c3526d13a4901a1ba14c3b7680ed",shell=True,cwd=d,env=ENV)
        print(b,subprocess.run("git rev-parse HEAD; git remote -v|head -1; git push --dry-run -q 2>&1 | head -1; git remote set-url --push origin DISABLED",shell=True,cwd=d,env=ENV,capture_output=True,text=True).stdout)
def timing(which,reps):
    res={}
    for b in BUILDS:
        d=C/f"{which}-{b}"+"" if False else C/f"{which}-{b}"; d=d/"me" if which!="repo" else d
        p=run(b,"tessr setup hooks",d,ok=True)[1]; run(b,"tessr check --tree staged",d,ok=True)
    files={}
    for i in range(reps):
        for b in (("new","main") if i%2 else ("main","new")):
            d=C/f"{which}-{b}"; d=d/"me" if which!="repo" else d
            fs=files.setdefault(b,subprocess.run("git ls-files 'docs/**/*.md' | sort",shell=True,cwd=d,env=ENV,capture_output=True,text=True).stdout.split())
            for k,c in {"check":"tessr check","staged":"tessr check --tree staged","default":"tessr check --tree default"}.items():
                t,p=run(b,c,d,ok=True); res.setdefault((k,b),[]).append(t); res.setdefault(("exit "+k,b),set()).add(p.returncode)
            f=d/fs[(i*37)%len(fs)]; s=f.read_bytes(); f.write_bytes(s.rstrip()+b"\n\n"); subprocess.run("git add -A",shell=True,cwd=d,env=ENV)
            t,p=run(b,"tessr check --tree staged --changed",d,ok=True); res.setdefault(("changed",b),[]).append(t); res.setdefault(("exit changed",b),set()).add(p.returncode)
            t,p=run(b,"git commit -q -m x",d,ok=True); res.setdefault(("commit",b),[]).append(t); res.setdefault(("exit commit",b),set()).add(p.returncode)
            subprocess.run("git reset -q --hard HEAD",shell=True,cwd=d,env=ENV)
    for k in ("check","staged","default","changed","commit"):
        a,m=res[(k,"new")],res[(k,"main")]; print(f"{which:5} {k:8} new {st.median(a)*1000:7.0f} ms  main {st.median(m)*1000:7.0f} ms  ratio {st.median(a)/st.median(m):.3f}  n={len(a)} exits {res[('exit '+k,'new')]} {res[('exit '+k,'main')]}")
if sys.argv[1]=="prep": prep()
else: timing(sys.argv[2],int(sys.argv[3]))
