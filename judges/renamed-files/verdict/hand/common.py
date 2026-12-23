import sys; from w import *
b=sys.argv[1]; only=sys.argv[2:]
sys.stdout.reconfigure(line_buffering=True)
def codes(r,tree="staged",label="",cwd=None):
    if tree=="staged": r.x("git add -A",cwd=cwd)
    p=r.t(f"check --tree {tree} --json",show=False,cwd=cwd); d=json.loads(p.stdout)
    e=[(x["code"],x["location"]) for x in d.get("errors",[])] or (d.get("error",{}).get("code") or [])
    print(f"  {label or tree}: exit {p.returncode} {e}"+(f" unfollowed={d['unfollowed']} default_branch={d.get('default_branch')}" if d.get("unfollowed") else "")); return e
S={}
def sc(f): S[f.__name__]=f; return f
def base(name,docs=None,adopt=None,**k):
    r=R(b,name,verbose=False); r.start(docs or {"a":text("aa",600,True),"b":text("bb",550,True),"loose":text("lo",600,True)},adopt if adopt is not None else ["a","b"],**k); return r
