"""Finding 4 (and 1's rewriters): each printed diff applied by git, compared byte for byte with what the command writes."""
from scoped import *
import random,sys,shutil,collections
seed=int(sys.argv[1]); N=int(sys.argv[2]); names=sys.argv[3] if len(sys.argv)>3 else "plain"; b=sys.argv[4] if len(sys.argv)>4 else "build"
LEX='''
[global]
key = "lexicon"
prefix = "WORD"
title = "Lexicon"
files = ["docs/lexicon.md"]
[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
'''
SEPS=["\n"]*6+["\r\n"]*4+["\r","\x0b","\x0c","\x1c","\x1d","\x1e","\x85","\u2028","\u2029","\n\n","\r\n\r\n","\n\r\n"]
WORDS=["alpha","See DEC-1.1.","See DEC-1.2 and DEC-1.1","priv::DEC-1.1","(priv::DEC-001.1)","DEC-001.1","REQ-001","priv::REQ-001","`DEC-1.1`","Wait list","the Wait list.","é","\u00a0","","\\ No newline at end of file","--- a/x","+++ b/x","@@ -1 +1 @@"," lead","trail ","\ttab","| DEC-1.1 |","\ufeff","- DEC-1.1","+DEC-1.1","DEC-2"]
def text(rng,uniform=None):
    out="" if rng.random()<.9 else "\ufeff"; n=rng.choice([1,1,2,3,5,9,20]); style=uniform or rng.choice(["mix","\n","\r\n","\n"])
    for k in range(n):
        out+=rng.choice(WORDS)+(" "+rng.choice(WORDS) if rng.random()<.3 else "")
        if k<n-1 or rng.random()<.5: out+= rng.choice(SEPS) if style=="mix" else style
    return out
def fname(rng,k):
    if names=="plain": return f"n/f{k}.{rng.choice(['md','txt'])}"
    return f"n/{rng.choice(['a b','é','q\"q','b\\s','-x',' lead','trail','n\x01','a#b','(p)'])}{k}.{rng.choice(['md','txt'])}"
stat=collections.Counter(); bad=[]
import time; t0=time.time()
for s in range(seed,seed+N):
    if time.time()-t0>290: print('stopped before',s); break
    rng=random.Random(s); r=fresh(f"diffs-{b}-{names}-{seed}",{**F,".tessera/registries.toml":CFG+LEX,"docs/lexicon.md":"# L\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"},b)
    r.t("setup","converge",ok=True); r.t("mint","lexicon","Wait list",ok=True); r.t("mint","lexicon","Queue",ok=True); r.land()
    files={fname(rng,k):text(rng) for k in range(30)}
    for f,t in files.items(): r.w(f,t)
    r.land("files")
    for op in ("pad","renumber","name","prefix"):
        q=r.copy("q")
        if op=="pad": cmd=["fix"]
        if op=="prefix": q.w(".tessera/registries.toml",(CFG+LEX).replace('prefix = "DEC"','prefix = "CHO"')); 
        if op=="prefix":
            for n in(1,2): (q.p/f"docs/dec/DEC-{n}.md").rename(q.p/f"docs/dec/CHO-{n}.md")
            q.git("add","-A"); cmd=["fix"]
        if op=="renumber":
            q.w("docs/dec/DEC-1.md",r.r("docs/dec/DEC-1.md").replace(b"## 1. First\n\nText one.",b"## 7. Fresh start\n\nAnother body entirely, with words.")); cmd=["fix","renumber","DEC-1.1=DEC-1.7"]
        if op=="name":
            cmd=["fix","name"]+(["Wait list","Queue"] if rng.random()<.5 else [])
            q.t("retire","WORD-1","--by","WORD-2","--now",ok=True)
            q.w("docs/lexicon.md",re.sub(rb"\| Wait list .*\n",b"",r.r("docs/lexicon.md")))
        p=q.t(*cmd,"--plan"); pj=q.t(*cmd,"--plan","--json")
        a=q.copy("a"); aj=q.copy("aj")
        try: J=json.loads(pj.out); diff=J.get("diff") or (J.get("fix_plan") or {}).get("diff")
        except Exception: diff=None
        done=q.t(*cmd)
        stat[op,p.code,done.code]+=1
        if done.code not in(0,1) or p.code not in (0,1): 
            stat["refused",op,re.findall(r"E-[A-Z-]+",done.t)[0] if "E-" in done.t else done.t[:200]]+=1; continue
        def snap(x): return {str(f.relative_to(x.p)):f.read_bytes() for f in sorted(x.p.rglob("*")) if f.is_file() and ".git/" not in str(f)+"/"}
        want=snap(q); before=snap(a)
        for k in list(want):
            if k.startswith(".tessera/") and k!=".tessera/registries.toml": want.pop(k)
        ch=[k for k in want if want[k]!=before.get(k)]; stat["changed",op]+=len(ch)
        for f in ch:   # own scope kept
            if want[f].count(b"priv::")!=before.get(f,b"").count(b"priv::"): bad.append((s,op,f,"scope lost"))
        for how,dd,x in(("stdout",p.stdout,a),("json",None if diff is None else diff.encode(),aj)):
            if dd is None: stat["nojson",op]+=1; continue
            if not ch and how=="stdout": continue
            g=x.sh(["git","apply","-"],data=dd)
            got=snap(x); diffs=[k for k in want if want[k]!=got.get(k)]
            stat["applied" if not g.code and not diffs else "BROKEN",op,how]+=1
            if g.code or diffs: bad.append((s,op,how,g.err[:200],[(k,files.get(k)) for k in diffs][:2] if not g.code else "", dd[:300] if len(bad)<3 else ""))
for k,v in sorted(stat.items(),key=str): print(k,v)
print(len(bad)); [print(x) for x in bad[:12]]
