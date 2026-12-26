import sys,time,os
T="/tmp/claude-0/s/575538055764/scratchpad/wt-tests2"; sys.path[:0]=[T+"/tests",T+"/src"]
from pathlib import Path
import shutil,threading
import support.world as W
from support.world import World
R=Path("/tmp/claude-0/s/575538055764/scratchpad/t3/w"); shutil.rmtree(R,ignore_errors=True); (R/"r").mkdir(parents=True);(R/"t").mkdir()
import citations.test_foreign_history_read as m
from support import foreign_history as fh
t0=time.time()
def log(*a): print("%.1f"%(time.time()-t0),*a,flush=True)
w=World(R/"r",R/"t"); g=w.git
def git(repo,*a,**k):
    t=time.time(); o=g(repo,*a,**k)
    if time.time()-t>1: log("git",a[:3],"%.1f"%(time.time()-t))
    return o
w.git=git; tt=w.tessr
def tessr(*a,**k):
    t=time.time(); o=tt(*a,**k); log("tessr",a[1:],"%.1f"%(time.time()-t),o.code, o.err[:330] if a[1]=="fix" else ""); return o
w.tessr=tessr
try:
    name=[n for n in m.SWOLLEN if sys.argv[1] in n][0]
    steps=m.SWOLLEN[name](); sc=fh.followed(w,steps); log("made")
    w.tessr(sc.priv,"check")
    with fh.Memory(w,sc.priv) as mem: w.tessr(sc.priv,"fix")
    log("engine",mem.engine,"git",mem.git,mem.git_said[-300:][:80])
finally: w.stop_all(); shutil.rmtree(R)
