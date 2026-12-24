from lib import *
import sys, traceback, multiprocessing
N="# Names\n\n| Name | Meaning |\n|---|---|\n"
def rec(n,*secs): return f"# REC-{n} — D{n}\n"+"".join(f"\n## {i+1}. {t}\n\n{b}\n" for i,(t,b) in enumerate(secs))
ig=lambda *it:"schema = 1\n"+"".join(f'\n[[ignore]]\ncode = "{c}"\npath = "{p}"\n'+(f'address = "{a}"\n' if a else "")+f'count = {n}\nreason = "q"\n' for c,p,a,n in it)
only=sys.argv[1:]
A,X=("Notes","Alpha body."),("Other","Beta body.")
def case(f):
    if f.__module__!='__main__' or only and f.__name__ not in only: return
    print("####",f.__name__)
    try: f()
    except Exception as e: traceback.print_exc(limit=3)
def nested(*secs):
    out="# REC-1 — D1\n"
    for i,(t,subs) in enumerate(secs):
        out+=f"\n## {i+1}. {t}\n"
        for j,(st,b) in enumerate(subs): out+=f"\n### {i+1}.{j+1}. {st}\n\n{b}\n"
    return out
def mk(name,files,**k): return Repo(name,{".tessera/registries.toml":conf(**k),"docs/n1.md":N,"docs/n2.md":N,**files})
