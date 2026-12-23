import sys,time; import lib; from lib import *
o=World.end
def end(self,c,a,p):
    t=time.time(); r=o(self,c,a,p); print(round(time.time()-t,2), c, a[:3], r.rc, flush=True); return r
World.end=end
import sweep
t=time.time(); r=sweep.trial(Path(sys.argv[2]),Path(sys.argv[1]),"mint",lambda w:w.kill_at("a",40)); print(time.time()-t)
t=time.time(); r=sweep.trial(Path(sys.argv[2]),Path(sys.argv[1]),"mint",lambda w:w.kill_at("a",40)); print(time.time()-t, r["notes"],r["broken"])
