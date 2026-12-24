from h1 import *
SH='lifetime = "temporary"\n'
def tmp(**k): return conf(**k).replace('title = "D"\n','title = "D"\n'+SH)
@case
def count_in_changed():
    cap='[registries.adr.shape]\nmax_entries = 2\n'
    r=Repo("cc",{".tessera/registries.toml":tmp(glob=False),**{f"docs/adr/REC-{i}.md":rec(i,A) for i in (1,2,3,4)}}); r.write({".tessera/registries.toml":tmp(glob=False,shape=cap)}); r.commit("cap")
    r.stage({"docs/adr/REC-3.md":rec(3,A,X)}); show(r,"the file where the count stands is edited")
    r.stage({".tessera/registries.toml":tmp(glob=False,shape=cap.replace("2","1"))}); show(r,"and the cap lowered, HEAD over it"); r.close()
@case
def amend():
    r=mk("am",{"docs/adr/REC-1.md":rec(1,A),"a.md":"See REC-1.1.\n","x.md":"x\n"}); r.write({"docs/adr/REC-1.md":rec(1,("Q","Else."))}); r.commit("breaks a.md, no hook"); show(r,"amend with nothing staged"); r.stage({"docs/adr/REC-1.md":rec(1,("Q","Else.")) +"\nmore\n"}); show(r,"amend with the same file again"); r.close()
@case
def drafted_row():
    f='[registries.rules]\nprefix = "RUL"\ntitle = "Rules"\ncounter_start = 1\n[registries.rules.storage]\nkind = "file"\npath = "docs/rules.md"\n[registries.rules.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n[registries.rules.document]\nkind = "markdown"\n[[registries.rules.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
    r=mk("dr",{"docs/adr/REC-1.md":rec(1,A),"docs/rules.md":"# Rules\n\n## RUL-1 — A\n\nx\n","x.md":"x\n"},extra=f); r.git("checkout","-qb","t"); r.tessr("draft","start")
    row="# Rules\n\n## RUL-1 — A\n\nx\n\n## RUL-7 — B\n\n### 1. One\n\nx\n"; two=row+"\n### 2. Two\n\ny\n"
    r.write({"docs/rules.md":two}); r.git("add","-A"); q=r.tessr("adopt","docs/rules.md#RUL-7"); print(q.stdout,q.stderr); r.write({"a.md":"See RUL-7.2.\n"}); r.commit("cited"); show(r,"HEAD"); r.stage({"docs/rules.md":row}); show(r,"section 2 of the row removed"); r.close()
@case
def drafted_ignored():
    pass
