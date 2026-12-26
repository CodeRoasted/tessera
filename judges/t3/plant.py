import subprocess,sys
S="/tmp/claude-0/s/575538055764/scratchpad/"; sys.path.insert(0,S+"j3-rule"); from plant import F
X=S+"wt-tests2/src/tessr/"; Y=S+"t3/mut/src/tessr/"
K={"F5":"cannot_be_told","F1":"folder_list_that","F6":"cannot_be_told","F7":"cannot_be_told","F9":"cannot_be_told","F14":"slash"}
for n,f,a,b in [x for x in F if x[0].split()[0] in sys.argv[1:]]:
    k=n.split()[0]
    if k not in K: continue
    src=open(X+f).read(); assert src.count(a)==1,n
    open(Y+f,"w").write(src.replace(a,b))
    subprocess.run([S+"t3/run.sh","plant-"+k,S+"t3/mut","4","tests/citations/test_foreign_history_rule.py",K[k]])
    open(Y+f,"w").write(src); r=open(S+f"t3/plant-{k}.txt").read().splitlines()
    print(n,"|",*[l[-110:] for l in r if l.startswith("FAILED")],*[l[:260] for l in r if l.startswith("E   A")],r[-2],sep="\n   ",flush=True)
