from hand1 import *
def case(f):
    if __name__!='__main__' or only and f.__name__ not in only: return
    print("####",f.__name__)
    try: f()
    except Exception as e: import traceback; print("!!",f.__name__); traceback.print_exc(limit=3)
def base(name,secs,cite="See REC-1.1.\n",**k):
    return Repo(name,{".tessera/registries.toml":conf(**k),"docs/adr/REC-1.md":rec(1,*secs),"docs/n1.md":N,"docs/n2.md":N,"a.md":cite})
A,B,X=("Notes","Alpha body."),("Notes","Beta body."),("Other","Beta body.")
@case
def swaptitles():
    r=base("st",(A,X)); r.write({"docs/adr/REC-1.md":rec(1,X,A)}); r.commit("swap"); show(r,"distinct titles swapped"); r.close()
@case
def swapsame():
    r=base("ss",(A,B)); r.stage({"docs/adr/REC-1.md":rec(1,B,A)}); show(r,"same titles swapped, staged"); r.commit("s"); show(r,"committed"); r.close()
@case
def shape2():
    r=Repo("shape2",{".tessera/registries.toml":conf(),"docs/adr/REC-1.md":"# One\n\nBody.\n","docs/n1.md":N,"docs/n2.md":N,"README.md":"x"})
    r.write({".tessera/registries.toml":conf(shape='[registries.adr.shape]\nmax_lines = 2\n')}); r.commit("shape")
    show(r,"with cap"); r.write({"docs/adr/two.md":"# One\n\nBody.\n"}); r.commit("copy")
    r.stage({"docs/adr/REC-1.md":None}); show(r,"the recorded file removed, copy stands"); r.close()
