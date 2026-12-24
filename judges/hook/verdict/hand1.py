from lib import *
import sys
N="# Names\n\n| Name | Meaning |\n|---|---|\n"
def rec(n,*secs): return f"# REC-{n} — D{n}\n"+"".join(f"\n## {i+1}. {t}\n\n{b}\n" for i,(t,b) in enumerate(secs))
ig=lambda *it:"schema = 1\n"+"".join(f'\n[[ignore]]\ncode = "{c}"\npath = "{p}"\n'+(f'address = "{a}"\n' if a else "")+f'count = {n}\nreason = "q"\n' for c,p,a,n in it)
only=sys.argv[1:]
def case(f):
    if __name__!='__main__' or only and f.__name__ not in only: return
    try: f()
    except Exception as e: import traceback; print("!!",f.__name__); traceback.print_exc(limit=3)
@case
def dupline():
    r=Repo("dupline",{".tessera/registries.toml":conf(),"docs/adr/REC-1.md":rec(1),"docs/n1.md":N+"| Engine | x |\n","docs/n2.md":N+"| Valve | x |\n","README.md":"r\n"})
    r.write({"docs/n2.md":N+"| Valve | x |\n| Engine | y |\n"}); r.commit("old dup")
    r.stage({"docs/n1.md":"# Names\n\nIntro.\n\n| Name | Meaning |\n|---|---|\n| Engine | x |\n"}); show(r,"a line added above in n1.md, old E-NAME-DUPLICATE in n2.md"); r.close()
@case
def swap():
    r=Repo("swap",{".tessera/registries.toml":conf(),"docs/adr/REC-1.md":rec(1,("Notes","Alpha body."),("Notes","Beta body.")),"docs/n1.md":N,"docs/n2.md":N,"a.md":"See REC-1.1.\n"})
    r.write({"docs/adr/REC-1.md":rec(1,("Notes","Beta body."),("Notes","Alpha body."))}); r.commit("swap")
    show(r,"state after swap")
    r.write({".tessera/ignore.toml":ig(("E-CITE-STALE","a.md","REC-1.1",1))}); r.commit("ignore")
    r.stage({"docs/adr/REC-1.md":rec(1,("Notes","Alpha body."),("Notes","Beta body."))}); show(r,"swap back: item"); r.git("reset","-q","--hard")
    r.write({".tessera/ignore.toml":None,".tessera/registries.toml":conf(debt='debt = ["a.md"]\n')}); r.commit("debt")
    r.stage({"docs/adr/REC-1.md":rec(1,("Notes","Alpha body."),("Notes","Beta body."))}); show(r,"swap back: debt"); r.close()
@case
def shapecopy():
    sh='[[registries.adr.shape.fields]]\nname = "Status"\nrequired = true\n'
    r=Repo("shapecopy",{".tessera/registries.toml":conf(),"docs/adr/one.md":"# One\n\nBody.\n","docs/n1.md":N,"docs/n2.md":N,"README.md":"x"})
    r.write({".tessera/registries.toml":conf(shape='[registries.adr.shape]\nmax_lines = 2\n')}); r.commit("shape")
    show(r,"with cap"); r.write({"docs/adr/two.md":"# One\n\nBody.\n"}); r.commit("copy")
    r.stage({"docs/adr/one.md":None}); show(r,"the recorded file removed, copy stands"); r.close()
