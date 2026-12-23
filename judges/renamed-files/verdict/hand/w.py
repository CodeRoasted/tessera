"""A throwaway repository with a bare remote, driven through the command line of one build."""
import os, subprocess, shutil, re, sys, json
from pathlib import Path
BUILDS={"new":os.environ.get("TESSR_NEW","/home/user/lab/verdict2/full"),"main":"/home/user/lab/verdict2/main"}
ROOT=Path("/home/user/lab/trials/verdict2/hand"); ROOT.mkdir(parents=True,exist_ok=True)
HOME=ROOT/"home"; HOME.mkdir(exist_ok=True)
(HOME/".gitconfig").write_text("[user]\n name=J\n email=j@example.invalid\n[init]\n defaultBranch=main\n[protocol \"file\"]\n allow=always\n[advice]\n detachedHead=false\n")
for k in list(os.environ):
    if k.startswith("GIT_"): del os.environ[k]
CFG='''schema = 15

[project]
name = "hand"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
%s
[allocator]
remote = "origin"
'''
SHAPE='''
[registries.notes.shape]
enforce = "new"
max_bytes = 400
section_max_bytes = 100

[[registries.notes.shape.fields]]
name = "Owner"
'''
def text(tag,size,big=False):
    t=f"# Subject {tag}\n"
    if big: t+=f"\n## Kept\n\n{(tag+'k ')*60}"[:130].rstrip()+"\n"
    i=0
    while size-len(t)+1>0:
        i+=1; h=f"\n## P{i}\n\n"; room=size-len(t)+1
        n=min(room-len(h)-1,75)
        if n<1: t=t[:-1]+"x"*(room-1)+"\n" if room>1 else t; break
        t+=h+((tag+f"w{i} ")*40)[:n].rstrip().ljust(n,"y")+"\n"
    if len(t)-1<size: t=t[:-1]+'x'*(size-len(t)+1)+'\n'
    assert len(t)-1==size,(len(t)-1,size); return t
class R:
    def __init__(s,build,name,verbose=True):
        s.build,s.v=build,verbose; s.root=ROOT/f"{name}-{build}"; shutil.rmtree(s.root,ignore_errors=True); s.root.mkdir()
        s.env={**os.environ,"HOME":str(HOME),"PYTHONPATH":BUILDS[build]+"/src","GIT_CONFIG_NOSYSTEM":"1","NO_COLOR":"1","XDG_CACHE_HOME":str(HOME/".cache"),"PYTHONUTF8":"1","GIT_EDITOR":"true"}
        s.x("git init -q --bare remote.git",cwd=s.root); s.x("git clone -q remote.git me",cwd=s.root,ok=True)
        s.d=s.root/"me"; s.F="docs/notes/"
    def x(s,c,cwd=None,ok=False,show=False):
        p=subprocess.run(c,shell=True,cwd=cwd or s.d,env=s.env,capture_output=True,text=True)
        if p.returncode and not ok: raise SystemExit(f"FAILED {c}\n{p.stdout}{p.stderr}")
        if show and s.v: print(f"$ {c}  [exit {p.returncode}]\n"+"".join("    "+l+"\n" for l in (p.stdout+p.stderr).splitlines()),end="")
        return p
    def t(s,c,show=True,cwd=None):
        p=subprocess.run(f"python3 -m tessr {c}",shell=True,cwd=cwd or s.d,env=s.env,capture_output=True,text=True)
        if show and s.v: print(f"$ tessr {c}  [exit {p.returncode}]\n"+"".join("    "+l+"\n" for l in (p.stdout+p.stderr).splitlines()),end="")
        return p
    def w(s,n,t): 
        p=s.d/(n if "/" in n else s.F+n+".md"); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(t.encode())
    def c(s,m,push=None):
        s.x("git add -A"); s.x(f"git commit -q --allow-empty -m '{m}'")
        b=s.x("git rev-parse --abbrev-ref HEAD").stdout.strip()
        if push or (push is None and b=="main"): s.x(f"git push -q origin {b}"); s.x("git fetch -q origin")
    def mv(s,a,b,commit=True,f=""):
        s.x(f"git mv {f} {s.F}{a}.md {s.F}{b}.md"); commit and s.c(f"mv {a} {b}")
    def start(s,docs,adopt,shape=SHAPE,cfg=CFG):
        s.cfg=cfg
        for n,t in docs.items(): s.w(n,t)
        s.w(".tessera/registries.toml",cfg%""); s.x("git checkout -q -B main"); s.c("root",push=False); s.x("git push -q -u origin main"); s.x("git remote set-head origin main")
        p=s.t("sync",show=False)
        for a in adopt:
            p=s.t(f"adopt {s.F}{a}.md",show=False); assert p.returncode==0,p.stdout+p.stderr
        s.c("adopted")
        if shape: s.w(".tessera/registries.toml",cfg%shape); s.c("shape")
    def branch(s,b): s.x(f"git checkout -q -b {b} main")
    def land(s,b,how):
        s.x(f"git push -q origin {b}",ok=True); s.x("git checkout -q main; git pull -q --ff-only origin main")
        if how=="ff": s.x(f"git merge -q --ff-only {b}")
        if how=="merge": s.x(f"git merge -q --no-ff -m m {b}")
        if how=="squash": s.x(f"git merge -q --squash {b} && git commit -q --allow-empty -m sq")
        if how=="rebase": s.x(f"git checkout -q -b r{b} {b}; git rebase -q main; git checkout -q main; git merge -q --ff-only r{b}")
        s.x("git push -q origin main; git fetch -q origin")
        if s.v: print(f"== landed {b} by {how}")
    def list(s,tree="default",show=True,cwd=None):
        code=f"""
import sys,json
sys.path.insert(0,{BUILDS[s.build]+'/src'!r})
from tessr.engine.service import Service
from pathlib import Path
x=Service(Path('.').resolve()); x.begin_operation()
print(json.dumps({{e['address']:[e['state'],e.get('path'),e.get('title')] for e in x.list_entries('notes',{tree!r},0)['entries']}}))"""
        p=subprocess.run(["python3","-c",code],cwd=cwd or s.d,env=s.env,capture_output=True,text=True)
        d=json.loads(p.stdout) if p.returncode==0 else p.stderr[-300:]
        if show and s.v: print("   bindings",tree,d)
        return d
