from common import *
def cfgof(cand=None,excl=None,incl=None,path="docs/notes",fn=None):
    x=f'path = "{path}"\n'+(f'candidates = "{cand}"\n' if cand else "")+(f'exclude = {json.dumps(excl)}\n' if excl else "")+(f'include = {json.dumps(incl)}\n' if incl else "")+(f'file_name = "{fn}"\n' if fn else "")
    return CFG.replace('path = "docs/notes"\n',x)
def run(label,docs,before,after,mv,adopt,shape=SHAPE):
    try:
        r=base("nb",docs,[],cfg=before)
        if after: r.cfg=after; r.w(".tessera/registries.toml",after%SHAPE)
        if mv: r.x("mkdir -p "+os.path.dirname(mv[1])); r.x(f"git mv {mv[0]} {mv[1]}") if mv[0]!=mv[1] else None
        codes(r,label=label+" (staged)"); r.c("change"); 
        if adopt:
            p=r.t(f"adopt {adopt}",show=False)
            if p.returncode: print("   adopt:",(p.stdout+p.stderr)[:260])
            r.t("sync",show=False); r.c("ad")
        codes(r,"default",label)
    except SystemExit as e: print(label,"SETUP",str(e)[:500])
D={"docs/notes/arch/old.md":text("ar",600,True)}
N="docs/notes/NOTE-50.md"; O="docs/notes/arch/old.md"
@sc
def inc():
    "include under named"
    run("named include old.md, moved",D,cfgof("named",None,["arch/old.md"]),cfgof("named"),(O,N),N)
    run("named, include added later at its place",D,cfgof("named"),cfgof("named",None,["arch/old.md"]),None,O)
@sc
def excl():
    "excluded at B by a pattern since removed"
    run("all, exclude removed, in place",D,cfgof("all",["arch/**"]),cfgof("all"),None,O)
    run("named, exclude removed, moved",D,cfgof("named",["arch/**"]),cfgof("named"),(O,N),N)
    run("named+exclude at B, all now, in place",D,cfgof("named",["arch/**"]),cfgof("all"),None,O)
    run("named+exclude at B, include now",D,cfgof("named",["arch/**"]),cfgof("named",None,["arch/old.md"]),None,O)
    run("all+excl at B, named+excl now, moved",D,cfgof("all",["arch/**"]),cfgof("named",["arch/**"]),(O,N),N)
    run("all+NO excl at B, named+excl now, moved",D,cfgof("all"),cfgof("named",["arch/**"]),(O,N),N)
@sc
def cand():
    "candidates changed"
    run("named at B, all now, in place",D,cfgof("named"),cfgof("all"),None,O)
    run("all at B, named now, moved",D,cfgof("all"),cfgof("named"),(O,N),N)
@sc
def storage():
    "storage widened, narrowed, moved over the document"
    E={"docs/other/x.md":text("ar",600,True),"docs/notes/k.md":text("kk",300)}
    run("widened docs/notes->docs (doc was outside at B)",E,cfgof(),cfgof(path="docs"),None,"docs/other/x.md")
    run("narrowed docs->docs/other",E,cfgof(path="docs"),cfgof(path="docs/other"),None,"docs/other/x.md")
    run("moved to other folder with its files",{"docs/notes/x.md":text("ar",600,True)},cfgof(),cfgof(path="docs/rec"),("docs/notes","docs/rec"),"docs/rec/x.md")
@sc
def tmpl():
    "file name template changed"
    run("template changed",{"docs/notes/NOTE-1-x.md":text("ar",600,True)},cfgof("named",fn="{PREFIX}-{n}-{title}.md"),cfgof("named",fn="{PREFIX}-{n:03}-{title}.md"),("docs/notes/NOTE-1-x.md","docs/notes/NOTE-001-x.md"),"docs/notes/NOTE-001-x.md")
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
