from h1 import *
F='''[registries.adr]
'''
@case
def scope():
    r=mk("sc",{"docs/adr/REC-1.md":rec(1,A),"x.md":"x\n"},extra='[scopes.lib]\nurl = "/nowhere/lib.git"\nbranch = "main"\n'); r.write({"a.md":"See lib::ADR-1 here.\n"}); r.commit("scope")
    show(r,"HEAD"); r.stage({"x.md":"y\n"}); h,f,c=show(r,"another file edited"); 
    for a in ([],["--changed"]): q=r.tessr("check","--tree","staged",*a); print(a,q.returncode,q.stdout[-900:],q.stderr[-300:])
    r.close()
@case
def negated():
    r=mk("neg",{"docs/adr/REC-1.md":rec(1,A),"old/a.md":"See REC-9.\n","x.md":"x\n"},debt='exclude = ["old/**"]\n'); show(r,"HEAD")
    r.stage({".tessera/registries.toml":conf(debt='exclude = ["old/**", "!old/a.md"]\n')}); show(r,"a negated pattern added"); r.stage({"x.md":"y\n"}); show(r,"beside another file"); r.close()
@case
def unborn():
    import tempfile
    r=mk("ub",{"docs/adr/REC-1.md":rec(1,A),"a.md":"See REC-9.\n"}); r.git("checkout","-q","--orphan","fresh"); r.git("add","-A")
    for a in ([],["--changed"]): q=r.tessr("check","--tree","staged",*a); print(a,q.returncode,q.stdout[-700:],q.stderr[-300:])
    r.close()
@case
def no_config_base():
    r=Repo("nc",{"docs/adr/REC-1.md":rec(1,A),"a.md":"A [l](gone.md).\n"},converge=False); r.stage({".tessera/registries.toml":conf(glob=False)})
    for a in ([],["--changed"]): q=r.tessr("check","--tree","staged",*a); print(a,q.returncode,q.stdout[-900:],q.stderr[-300:])
    r.close()
@case
def folder_debt():
    r=mk("fd",{"docs/adr/REC-1.md":rec(1,A),"k/a.md":"See REC-9.\n","x.md":"x\n"},debt='debt = ["k"]\n'); show(r,"HEAD: a folder"); r.stage({"x.md":"y\n"}); show(r,"other file"); r.stage({"k/b.md":"See REC-1.\n"}); show(r,"a file in the folder"); r.close()
@case
def pattern_removed():
    r=mk("pr",{"docs/adr/REC-1.md":rec(1,A),"docs/adr/notes.md":"# N\n","x.md":"x\n"},top='exclude = ["notes.md"]\n'); show(r,"HEAD"); r.stage({".tessera/registries.toml":conf()}); show(r,"the exclude pattern removed alone")
    q=r.tessr("check","--tree","staged"); print(q.returncode,q.stdout); r.close()
