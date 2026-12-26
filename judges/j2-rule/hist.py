import subprocess,re,sys,collections,random
R="/tmp/claude-0/s/575538055764/scratchpad/wt-j2-rule"; TIP="8b8ee42f"
g=lambda *a,i=None: subprocess.run(["git","-C",R,*a],input=i,capture_output=True,check=True).stdout
FOLD={"ADR":"docs/adr","UC":"src/tessr/manual/cases","EX":"src/tessr/manual/examples","KBG":"docs/kb-guide","UG":"docs/user-guide","UGD":"docs/user-guide-depth"}
_l=None
def log():
    global _l
    if _l is None:
        _l=[]
        for c in g("log","--topo-order","--reverse","-m","--root","--no-renames","--raw","--no-abbrev","--format=\x01%H %P\x02%cs %s",TIP,"--","*.md").decode("utf-8","replace").split("\x01")[1:]:
            h,_,rest=c.partition("\n"); ids,_,s=h.partition("\x02")
            _l.append((ids.split(" (from ")[0].split(),s,[(x.split("\t")[1],*x.split()[2:4]) for x in rest.splitlines() if x.startswith(":")]))
    return _l
blob={}
def text(o):
    if o not in blob: blob[o]=g("cat-file","blob",o).decode("utf-8","replace")
    return blob[o]
def secs(t):
    out=[];fence=None;cur=[]
    for l in t.split("\n"):
        m=re.match(r" {0,3}(```+|~~~+)",l)
        if m: fence=None if fence and l.strip().startswith(fence) else fence or m[1]
        m=None if fence else re.match(r"(#{1,6}) (.*)$",l)
        if m:
            lev=len(m[1]); cur=[x for x in cur if x[0]<lev]
            k=re.match(r"(\d+(?:\.\d+)*)\.? +(.*)$",m[2]); r=[lev,k[1] if k else None,k[2] if k else m[2],[]]
            for x in cur: x[3].append(l)
            cur.append(r); out.append(r)
        else:
            for x in cur: x[3].append(l)
    return out
def stood(addr):
    """every (title, body) at addr, whatever path a file of its number had, in order, with the commit that wrote it"""
    p,n,sub=re.match(r"([A-Z]+)-(\d+)\.(.*)$",addr).groups()
    pat=re.compile(r"(?:^|/)(?:%s-)?0*%s(?:[-.])[^/]*$|(?:^|/)(?:%s-)?0*%s\.md$"%(p,n,p,n))
    out=[];seen=set()
    for ids,s,ch in log():
        for path,old,new in ch:
            if not pat.search(path) or set(new)=={"0"} or (FOLD[p].split("/")[-1] not in path): continue
            for lev,k,t,b in secs(text(new)):
                if k==sub:
                    body="\n".join(b).strip()
                    if (t,body) not in seen: seen.add((t,body)); out.append((ids[0][:9],s[:60],path,t,body))
    return out
if __name__=="__main__":
    for a in sys.argv[1:]:
        print("=====",a)
        for c,s,p,t,b in stood(a): print(f"  {c} {s} | {p}\n      T: {t}\n      B({len(b)}): {b[:170]!r}")
