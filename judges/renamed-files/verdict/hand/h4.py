from common import *
def run(cand,excl,frm,to,cut_excl=False,label=""):
    cfg=CFG.replace('path = "docs/notes"\n',f'path = "docs/notes"\ncandidates = "{cand}"\n'+(f'exclude = ["{excl}"]\n' if excl else ""))
    r=base("ex",{"docs/notes/"+frm:text("ar",600,True)},[],cfg=cfg)
    print(cand,excl,frm,"->",to); r.x(f"git mv docs/notes/{frm} docs/notes/{to}"); r.c("mv"); p=r.t(f"adopt docs/notes/{to}",show=False); assert p.returncode==0,p.stderr; r.c("ad"); codes(r,"default")
    return r
run("all","archive/**","archive/old.md","NOTE-50.md")
run("named","archive/**","archive/NOTE-50.md","NOTE-50.md")
r=run("named","archive/**","archive/old.md","NOTE-50.md"); r.v=1; r.t("check --tree default")
run("named","","archive/old.md","NOTE-50.md")
run("all","","sub/deep/old.md","NOTE-50.md")
run("all","","README.md","NOTE-50.md")
