from common import *

ROWS=CFG.replace('kind = "directory"\npath = "docs/notes"\n','kind = "file"\npath = "docs/notes.md"\n\n[registries.notes.rows]\non = "heading"\nlevel = 2\n')
def rowof(t,n): return re.sub(r"(?m)^#",'##',t).replace("## Subject",f"## NOTE-{n} — Subject",1)
def unrow(t): return re.sub(r"(?m)^##",'#',t)
@sc
def kind():
    "file registry at B, folder now; and back"
    a,b2=rowof(text("aa",600,True),1),rowof(text("bb",550,True),2)
    r=base("kd",{"docs/notes.md":"# Notes\n\n"+a+"\n"+b2},[],cfg=ROWS); r.t("sync",show=False); print(r.list("default",0)); codes(r,"default")
    r.x("git rm -q docs/notes.md"); r.w("NOTE-1",unrow(a)); r.w("NOTE-2",unrow(b2)); r.w(".tessera/registries.toml",CFG%SHAPE); codes(r,label="to files"); r.w("NOTE-1",a); r.w("NOTE-2",b2); codes(r,label="to files, row bytes kept"); r.w("NOTE-1",a+"x"*30+"\n"); codes(r,label="over its size")
@sc
def edges():
    "text edges on a document adopted under a new name"
    t=text("aa",600,True)
    for lab,u in {"spaces at end":t.rstrip("\n")+"   \n","tab blank lines":t+"\t\n \n","no final newline":t.rstrip("\n"),"lone CR":t.replace("\n","\r"),"BOM":"\ufeff"+t,"form feed":t+"\f\n","blank first line":"\n"+t,"trailing space inside":t.replace("w1 ","w1  ",1),"nbsp end":t+"\u00a0\n"}.items():
        r=base("eg",{"a":t},[]); r.x("git mv docs/notes/a.md docs/notes/z.md"); r.w("z",u); r.c("m"); r.t("adopt docs/notes/z.md",show=False); r.c("ad"); codes(r,"default",lab)
@sc
def setext():
    "B's own document has odd endings; the plain one passes; symlink, nested, non-ASCII name"
    t=text("aa",600,True)
    for lab,u in {"crlf at B":t.replace("\n","\r\n"),"mixed at B":t.replace("\n","\r\n",3),"cr at B":t.replace("\n","\r")}.items():
        r=base("se",{"docs/notes/dossier été/ä b.md":u},["'dossier été/ä b'"] if 0 else []); r.x("git mv 'docs/notes/dossier été/ä b.md' docs/notes/z.md"); r.w("z",t); r.c("m"); r.t("adopt docs/notes/z.md",show=False); r.c("ad"); codes(r,"default",lab); r.w("z",t.replace("w1","W1")); codes(r,label=lab+" then edited 600"); r.w("z",text("aa",601,True)); codes(r,label=lab+" 601")
@sc
def readers():
    "full, fresh, shallow at depth 1..n, blobless, changed-only and propose answer alike"
    r=base("rd"); r.mv("a","c"); r.t("sync",show=False); r.c("s"); r.mv("c","d"); r.x("git rm -q docs/notes/loose.md"); r.c("rm"); r.w("d",text("aa",601,True)); r.c("over"); r.w("b",text("bb",540,True).replace("w1","W1")); r.c("b")
    outs={}
    r.t("sync",show=False); outs["full"]=r.t("check --tree default --json",show=False).stdout
    for lab,c in {"fresh":"git clone -q ../remote.git","shallow1":"git clone -q --depth 1 file://%s"%(r.root/"remote.git"),"shallow3":"git clone -q --depth 3 file://%s"%(r.root/"remote.git"),"blobless":"git clone -q --filter=blob:none file://%s"%(r.root/"remote.git")}.items():
        r.x(f"{c} ../{lab}",ok=True); d=r.root/lab; q=r.t("sync",show=False,cwd=d); outs[lab]=r.t("check --tree default --json",show=False,cwd=d).stdout
    for k,o in outs.items():
        d=json.loads(o); print("  ",k,o==outs["full"],[e["code"]+" "+e["location"] for e in d.get("errors",[])] or str(d.get("error"))[:400])
    r.w("d",text("aa",602,True)); r.x("git add -A"); codes(r); p=r.t("check --tree staged --changed --json",show=False); print("   changed",[e["code"]+e["location"] for e in json.loads(p.stdout)["errors"]]); 
    p=subprocess.run("python3 -m tessr check --propose docs/notes/d.md --json",shell=True,cwd=r.d,env=r.env,capture_output=True,text=True,input=text("aa",600,True)); print("   propose 600",p.returncode,p.stdout[:200])
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
