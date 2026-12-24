from h1 import *
@case
def nested_swap():
    S=("Setup",[("Notes","Same body.")]); U=("Run",[("Notes","Same body.")])
    r=mk("ns",{"docs/adr/REC-1.md":nested(S,U),"a.md":"See REC-1.1.1.\n"}); r.stage({"docs/adr/REC-1.md":nested(U,S)}); show(r,"parents swapped, twin children"); r.close()
@case
def nested_parent():
    r=mk("np",{"docs/adr/REC-1.md":nested(("Setup",[("Notes","B.")])),"a.md":"See REC-1.1.1.\n"}); r.stage({"docs/adr/REC-1.md":nested(("Totally else",[("Notes","B.")]))}); show(r,"parent retitled"); r.close()
@case
def moved_and_rewritten():
    r=mk("mr",{"docs/adr/REC-1.md":rec(1,A,X),"a.md":"See REC-1.1.\n"}); r.git("mv","docs/adr/REC-1.md","docs/adr/zz.md"); r.stage({"docs/adr/zz.md":rec(1,A,("Z","Totally other text."),("Q","more"))}); show(r,"file moved and .2 rewritten"); 
    print(r.tessr("check","--tree","staged").stdout); r.close()
@case
def reason_unused():
    r=mk("ru",{"docs/adr/REC-1.md":rec(1,A),"a.md":"The Engine runs. <!-- tessr:ignore -->\n"}); show(r,"base")
    r.stage({"docs/n1.md":N+"| Engine | x |\n"}); show(r,"name declared"); print(r.tessr("adopt","docs/n1.md#Engine").stdout); r.git("add","-A"); show(r,"name declared and adopted"); r.close()
@case
def dup_to_unregistered():
    r=mk("du",{"docs/adr/REC-1.md":rec(1,A),"a.md":"x\n"}); r.write({"docs/n1.md":N+"| Engine | x |\n","docs/n2.md":N+"| Engine | x |\n"}); r.commit("two rows"); r.stage({"docs/n1.md":N}); show(r,"first row removed"); r.close()
@case
def case_twins():
    r=mk("ct",{"docs/adr/REC-1.md":rec(1,A),"a.md":"x\n"}); r.write({"docs/adr/foo.md":"# Foo\n","docs/adr/FOO.md":"# Foo2\n"}); r.commit("twins"); r.git("rm","-q","docs/adr/FOO.md"); show(r,"one twin removed"); r.close()
@case
def dup_alias():
    al='[global]\nfiles = ["docs/n1.md", "docs/n2.md"]\nprefix = "TERM"\ntitle = "Names"\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Also"\n'
    M="# Names\n\n| Name | Also | Meaning |\n|---|---|---|\n"
    c=conf(glob=False,extra=al)
    r=Repo("da",{".tessera/registries.toml":c,"docs/adr/REC-1.md":rec(1,A),"docs/n1.md":M+"| Engine | | x |\n","docs/n2.md":M+"| Valve | Tap | x |\n"})
    show(r,"base ok"); r.write({"docs/n1.md":M+"| Engine | | x |\n| Valve | | y |\n"}); r.commit("dup"); r.stage({"docs/n1.md":M+"| Engine | | x |\n| Valve | | y |\n| Tap | | y |\n"}); show(r,"second alias duplicated too"); r.close()
@case
def name_unbound_two():
    al='[global]\nfiles = ["docs/n1.md", "docs/n2.md"]\nprefix = "TERM"\ntitle = "Names"\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Also"\n'
    M="# Names\n\n| Name | Also | Meaning |\n|---|---|---|\n"
    c=conf(glob=False,extra=al)
    r=Repo("nu",{".tessera/registries.toml":c,"docs/adr/REC-1.md":rec(1,A),"docs/n1.md":M+"| Engine | Motor | x |\n| Valve | Tap | x |\n","docs/n2.md":M})
    show(r,"base ok"); r.write({"docs/n1.md":M+"| Valve | Tap | x |\n","docs/n2.md":M+"| Engine | | x |\n"}); r.commit("moved, alias lost"); show(r,"moved with an alias lost"); 
    r.stage({"docs/n2.md":M}); show(r,"then n2's row removed"); r.close()
