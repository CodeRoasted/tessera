import sys,time,resource; sys.path.insert(0,"/home/user/wt/verdict7/src")
from pathlib import Path; from tessr.foundation.gitio import Git; from tessr.registries.index import DerivedIndex; from tessr.registries.trees import CommitTree; from tessr.citations.held import every_text
import inspect,statistics,tempfile
class No:
    def get(s,*a,**k): return None
    def put(s,*a,**k): pass
d=sys.argv[1]; g=Git(Path(d)); c=g.check("rev-parse","HEAD").text.strip(); ts=[]
for i in range(5):
    t=time.time(); n=len(every_text(g,No(),CommitTree(g,"b",c))); ts.append(time.time()-t)
print(d.split("/")[-2],n,"texts; every_text s:",[round(x,2) for x in ts],"peak MB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024)
