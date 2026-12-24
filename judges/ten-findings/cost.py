"""Cost of `check` against main, interleaved, on two clones of this repository at be154a71; twice the same build as a control."""
from lib import *
import time,statistics as st
SRC["main2"]=H/"main2/src"
if not (H/"main2").exists(): shutil.copytree(H/"main",H/"main2")
n=int(sys.argv[1]); reps={}; root=T/f"cost-{os.getpid()}"; shutil.rmtree(root,ignore_errors=True); root.mkdir()
for b in("main","build","main2"):
    subprocess.run(["git","clone","-q",str(T/"big.git"),str(root/b)],env=env(b),check=True); reps[b]=R(root/b,b); print(b,"fetch",reps[b].t("system","fetch").code,"check",reps[b].t("check").t[:200])
res={}
for i in range(n):
    o=["main","build","main2"]; o=o[i%3:]+o[:i%3]
    for b in o:
        r=reps[b]; 
        def rec(k,*a):
            t=time.perf_counter(); d=r.t(*a); res.setdefault((k,b),[]).append(time.perf_counter()-t); 
            if d.code: res.setdefault(("rc "+k,b),[]).append(d.code)
        r.t("system","engine","stop"); rec("cold check","check"); rec("warm check","check"); f=r.p/"docs/user-guide-depth/008-citing-in-depth.md"; f.write_text(f.read_text()+f"\nPlain {i}.\n"); rec("one file edited","check"); rec("staged","check","--tree","staged"); r.w(f"new{i}.md","# x\nADR-1\n"); rec("one untracked","check"); (r.p/f"new{i}.md").unlink()
    if i>=1 and sum(sum(v) for v in res.values())>110: break
for k in dict.fromkeys(k for k,_ in res): print(f"{k:18}"+"  ".join(f"{b} {st.median(res[(k,b)]):.3f} [{min(res[(k,b)]):.3f}-{max(res[(k,b)]):.3f}] n={len(res[(k,b)])}" for b in("main","build","main2") if (k,b) in res),os.getloadavg()[0] if k=="cold check" else "")
for r in reps.values(): r.t("system","engine","stop")
