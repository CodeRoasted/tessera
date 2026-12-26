from citations.test_j3_two import *
del test_two
def raw(t): return Step(files={A:"# @-1 — Engine\n\n"+t})
def form(syntax,unl=""): return configures(lambda s:s.replace('syntax = "{label}. "',f'syntax = "{syntax}"').replace('[registries.adr.document]\nkind = "markdown"','[registries.adr.document]\nkind = "markdown"\n'+unl))
def anch(s): return s[:s.index("[registries.adr.document]")]+s[s.index('syntax = "{label}. "')+len('syntax = "{label}. "\n'):]
def h(e,n,ti): return f"## {e}.{n} {ti}\n\nThe body of {ti}.\n"
def sec(ti,n=2): return S(n,ti,f"The body of {ti}.")
TB={"another entry's label":([configures(lambda s:s.replace('syntax = "{label}. "','syntax = "{id}.{label} "'),files={A:"# @-1 — Engine\n\n"+h("@-1",2,"Second")}),raw(h("@-7",2,"First")),raw(h("@-1",2,"Second")),Step(files={A:"# @-1 — Engine\n\n"+h("@-1",3,"Second")},lines=[goes(sec("Second"),3)])],"@-1.2"),
"two anchors on a heading":([configures(anch,files={A:"# @-1 — Engine\n\n## Second {#two}\n\nThe body of Second.\n"}),raw("## First {#two} {#x}\n\nThe body of First.\n"),raw("## Second {#two}\n\nThe body of Second.\n"),Step(files={A:"# @-1 — Engine\n\n## Second {#three}\n\nThe body of Second.\n"},lines=["\t".join(["section","@-1.two","Second","@-1.three","Second",body_hash(sec("Second"))])+"\n"])],"@-1.two"),
"two anchors on an item":([configures(anch,files={A:"# @-1 — Engine\n\n- {#two} Second\n"}),raw("- {#two} {#x} First\n"),raw("- {#two} Second\n"),Step(files={A:"# @-1 — Engine\n\n- {#three} Second\n"},lines=["\t".join(["section","@-1.two","Second","@-1.three","Second",body_hash(S(2,"",""))])+"\n"])],"@-1.two")}
@pytest.mark.parametrize("case",TB.values(),ids=TB)
def test_lab(world,case):
    steps,e=case
    sc=followed(world,steps,e)
    er=world.tessr(sc.priv,"check","--json").json()["errors"]
    r=world.tessr(sc.priv,"fix")
    print("RESULT",("WROTE" if r.code==0 else "LEFT"),"|",[x["code"] for x in er],fh.notes_of(sc).strip(),"|",r.err[:420])
