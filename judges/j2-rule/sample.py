import json,random,hist,re,collections
un={f.split("::")[1] for f,_ in json.load(open("self.json"))}
R="/tmp/claude-0/s/575538055764/scratchpad/wt-j2-rule"
allk=[]
import subprocess
for p,f in hist.FOLD.items():
    for path in hist.g("ls-tree","-r","--name-only",hist.TIP,f+"/").decode().split("\n"):
        if not path.endswith(".md"): continue
        t=hist.text(f"{hist.TIP}:{path}"); m=re.match(r"# ([A-Z]+-\d+)",t)
        if not m: continue
        allk+=[f"{m[1]}.{k}" for _,k,_,_ in hist.secs(t) if k]
allk=list(dict.fromkeys(allk)); proved=[a for a in allk if a not in un]; print(len(allk),"addresses,",len(proved),"proved")
# all of them: which proved ones ever had more than one title
idx=collections.defaultdict(list); 
many=[]
random.seed(77); smp=random.sample(proved,30)
def titles(a):
    s=hist.stood(a); return s
pre={}
for a in smp:
    s=titles(a); ts=list(dict.fromkeys(x[3] for x in s)); print(a,len(s),"versions",ts)
