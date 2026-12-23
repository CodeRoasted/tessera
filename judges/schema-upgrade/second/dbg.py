import sys,compare as c
from pathlib import Path
from journeys import World
from lab import wheel
import json
commit=sys.argv[1]; seed=int(sys.argv[2]); w=World(commit,f"dbg-{seed}"); roles=w.role("release"),w.role("new"); roles[1].install(str(wheel(commit)))
orig=c.Twin.play
def play(self,*a,**k):
    out=orig(self,*a,**k); print(self.clone.role.name,{x:k[x] for x in('bump','within','baseline')}, sorted((q[0],q[1]) for q in out['found'] if 'IDENT' in q[0] or 'STALE' in q[0] or 'HIST' in q[0])); return out
c.Twin.play=play
c.shutil.rmtree=lambda *a,**k: None
r=c.judged(commit,seed,w,roles); print([ (x['place'],len(x['differences'])) for x in r['rows']]); w.end()
