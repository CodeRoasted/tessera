"""Warm and one-file-edited checks, many short interleaved rounds; CPU seconds of the engine beside the wall time."""
from lib import *
import time,statistics as st
SRC["main2"]=H/"main2/src"; reps={}; root=T/f"cost-{os.getpid()}"; root.mkdir()
for b in("main","build","main2"):
    subprocess.run(["git","clone","-q",str(T/"big.git"),str(root/b)],env=env(b),check=True); reps[b]=R(root/b,b); reps[b].t("system","fetch"); reps[b].t("check")
def cpu(r):
    pid=json.loads((r.p/".git/tessera/engine.json").read_text())["pid"]; tot=0
    def one(p):
        f=open(f"/proc/{p}/stat").read().rsplit(")",1)[1].split(); return sum(map(int,f[11:15]))/100
    return one(pid)
res={};t0=time.time()
i=0
while time.time()-t0<170:
    o=["main","build","main2"]; o=o[i%3:]+o[:i%3]
    for b in o:
        r=reps[b]; f=r.p/"docs/user-guide-depth/008-citing-in-depth.md"
        for k in("warm","edited"):
            if k=="edited": f.write_text(f.read_text()+f"\nPlain {i}.\n")
            try: c=cpu(r)
            except Exception: c=None
            t=time.perf_counter(); r.t("check"); res.setdefault((k+" wall",b),[]).append(time.perf_counter()-t)
            if c is not None:
                try: res.setdefault((k+" engine cpu",b),[]).append(cpu(r)-c)
                except Exception: pass
    i+=1
for k in dict.fromkeys(k for k,_ in res): print(f"{k:20}"+"  ".join(f"{b} {st.median(res[(k,b)]):.3f} [{min(res[(k,b)]):.3f}-{max(res[(k,b)]):.3f}] n={len(res[(k,b)])}" for b in reps))
for r in reps.values(): r.t("system","engine","stop")
