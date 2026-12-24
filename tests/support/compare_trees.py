"""every tree of four names, and trees with edited documents: what check says, dumped for a comparison of two products"""
import itertools, json, os, random, string
from support.world import local_repo_with, write_lf
from tessr.engine.service import Service
NAMES=("old","other","last","third"); HOME=dict(a="old",b="other",c="last"); SUB=dict(a="Cold store",b="Night shift",c="Harbour gate")
KEYS=["".join(p) for p in itertools.product(string.ascii_lowercase,repeat=2)][:100]
def text(key,t,name):
    if t=="n": return f"# New page {name} {key}\n\nWhat {key} says of new {name}.\n"
    if t=="e": return ""
    base=f"# {SUB[t.lower()]} {key}\n\nWhat {key} says of {SUB[t.lower()].lower()}, in one line.\n"
    return base+("\nOne more line, an edit.\n" if t.isupper() else "")
def test_compare(world):
    decl="".join(f'\n[registries.t{k}]\nprefix = "T{k.upper()}"\ntitle = "Trees {k}"\ncounter_start = 1\n\n[registries.t{k}.storage]\nkind = "directory"\npath = "docs/{k}"\n' for k in KEYS)
    repo=local_repo_with(world,{f"docs/{k}/{h}.md":text(k,t,h) for k in KEYS for t,h in HOME.items()},registries=f'schema = 15\n\n[project]\nname = "trees"\n{decl}')
    def svc():
        s=Service(repo); s.begin_operation(); return s
    for t in "abc": svc().adopt([f"docs/{k}/{HOME[t]}.md" for k in KEYS],False)
    world.git(repo,"checkout","-q","-b","work")
    trees=list(itertools.product("abcn-",repeat=4)); rnd=random.Random(5)
    ex=[t for t in itertools.product("abcABCn-",repeat=4) if any(x.isupper() for x in t)]
    trees+=rnd.sample(ex,575)
    out={}
    for start in range(0,len(trees),len(KEYS)):
        world.git(repo,"reset","-q","--hard","main"); world.git(repo,"clean","-qfd")
        planted=dict(zip(KEYS,trees[start:start+len(KEYS)]))
        for k,tree in planted.items():
            for name,t in zip(NAMES,tree):
                p=repo/f"docs/{k}/{name}.md"; p.parent.mkdir(exist_ok=True,parents=True)
                p.unlink(missing_ok=True) if t=="-" else write_lf(p,text(k,t,name))
        world.git(repo,"add","-A")
        ans=svc().check("staged",False,None)
        try: plan=svc().adopt([f"docs/{k}" for k in KEYS if (repo/f"docs/{k}").exists()],True)
        except Exception as e: plan={"refused":str(e)[:300]}
        for k,tree in planted.items():
            def mine(x): return f'docs/{k}/' in json.dumps(x) or f'T{k.upper()}-' in json.dumps(x)
            norm=lambda x: json.loads(json.dumps(x).replace(f"docs/{k}/","").replace(f"T{k.upper()}-","ID-"))
            ns=[{kk:vv for kk,vv in x.items()} for x in ans["errors"]+(ans.get("notices") or []) if isinstance(x,dict) and mine(x)]
            mv=[x for x in ans.get("moves",[]) or [] if mine(x)]
            wh=[x for x in plan.get("withheld",[]) if mine(x)]
            out["".join(tree)]=norm([ns,mv,wh])
        if start==0: out["#keys"]=sorted(ans)
    json.dump(out,open(os.environ["OUT"],"w"),indent=0,sort_keys=True)
