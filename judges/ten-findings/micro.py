import sys,time,subprocess,statistics as st
b=sys.argv[1]; sys.path.insert(0,f"/home/user/lab/verdict5/{b}/src")
from tessr.citations import citations as c
root="/home/user/lab/verdict5/main"; import pathlib
L=[l for f in list(pathlib.Path(root).rglob("*.md"))+list(pathlib.Path(root,"src").rglob("*.py"))+list(pathlib.Path(root,"tests").rglob("*.py")) for l in f.read_text("utf-8","replace").split("\n")]
P=["AC","ADR","UC","EX","KBG","RUL","UG","UGD","TERM"]
a=(P,P,"tessera") if b!="main" else (P,P); p=c.token_pattern(*a)
ts=[]
for _ in range(9):
    t=time.process_time(); n=sum(len(p.findall(l)) for l in L); ts.append(time.process_time()-t)
print(b,"lines",len(L),"tokens",n,"cpu s median",round(st.median(ts),4),"min",round(min(ts),4))
