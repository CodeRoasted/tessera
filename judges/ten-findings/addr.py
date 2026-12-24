"""Finding 8: an `addresses` field, every spelling, against a reading of ADR-21.2 written apart."""
from lib import *
import itertools
b=sys.argv[1] if len(sys.argv)>1 else "build"
def cfg(pj,pd,cites): return f'''schema = 15

[project]
name = "landed"
scope = "priv"

[allocator]
remote = "origin"

[registries.dec]
prefix = "DEC"
title = "D"
counter_start = 1
{pd}[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.jobs]
prefix = "JOB"
title = "J"
counter_start = 1
{pj}[registries.jobs.storage]
kind = "directory"
path = "docs/jobs"
[[registries.jobs.shape.fields]]
name = "After"
value = "addresses"
{cites}'''
T=["JOB-1","JOB-01","JOB-0002","DEC-1","DEC-001","JOB-0","JOB-draft-3f9a1c-1","`JOB-1`"]
vals=[(a,) for a in T]+list(itertools.product(T[:7],repeat=2)); SEPS=[", ",",",",  "," ",";"]
V=[(v,", ") for v in vals]+[(v,s) for v in vals[8:20] for s in SEPS[1:]]
extra=["JOB-1.","JOB-01.","JOB-01, JOB-2.","JOB-01, JOB-2 and","JOB-01x","x JOB-01","JOB-1, JOB-1","JOB-01, JOB-1","JOB-1,\nJOB-02.","priv::JOB-1","priv::JOB-01","JOB-1, priv::JOB-02"]
texts=[s.join(v) for v,s in V]+extra
st={}
for pj,pd,ci in itertools.product(["",'cite_policy = "strict"\n'],["",'cite_policy = "strict"\n'],["",'cites = ["jobs"]\n','cites = ["jobs", "dec"]\n']):
    F={".tessera/registries.toml":cfg(pj,pd,ci),"docs/dec/DEC-1.md":"# DEC-1\n"}
    for i,t in enumerate(texts): F[f"docs/jobs/JOB-{i+1}.md"]=f"# JOB-{i+1}\n\n**After:** {t}\n"
    r=fresh("addr-"+b,F,b); r.t("setup","converge",ok=True); r.land(); d=r.check()
    bad={}; import collections; print(collections.Counter(e["code"] for e in d.j["errors"]), collections.Counter(e["code"] for e in d.j.get("unfinished",[])),d.t[:200] if not d.j["errors"] else "")
    for e in d.j["errors"]+(d.j.get("unfinished") or []):
        if e["code"].startswith("E-SHAPE"): bad.setdefault(int(re.search(r"JOB-(\d+)\.md",e["location"])[1]) if "JOB-" in e["location"] else 0,[]).append((e["code"],e["found"]))
    n=0
    for i,t in enumerate(texts):
        v=" ".join(t.split("\n")); v=v[:-1] if v.endswith(".") else v
        def ok1(x):
            m=re.fullmatch(r"(DEC|JOB)-(0*)([1-9]\d*)",x)
            if not m:
                m2=re.fullmatch(r"(DEC|JOB)-draft-[0-9a-f]{6}-[1-9]\d*",x)
                return bool(m2) and (not ci or m2[1]=="JOB" or "dec" in ci)
            if m[2] and (pj if m[1]=="JOB" else pd): return False
            return not ci or m[1]=="JOB" or '"dec"' in ci
        want=all(ok1(x) for x in v.split(", ")); got=(i+1) not in bad; n+=1
        if want!=got: st.setdefault((t,"want",want),[]).append((pj[:6],pd[:6],ci,bad.get(i+1)))
        elif not got and i<3+0: pass
    print("policy",pj.strip() or "-",pd.strip() or "-",ci.strip(),"values",n,"refused",len(bad))
    if ci=='cites = ["jobs"]\n' and not pd: print([bad.get(i+1) for i,t in enumerate(texts) if t in("DEC-001","DEC-1")])
print("disagreements",len(st)); [print(k,len(v),v[0]) for k,v in st.items()]
