from common import *

NEW=lambda n: text("nw",n)
def big(tag,n): return text(tag,n,n>450)
@sc
def copy_restore():
    "a copy; adopted; edited. delete and restore, edited, under a.md (name states no number) and other name"
    r=base("cr"); r.w("cp",text("aa",600,True)); r.c("copy"); r.t("adopt docs/notes/cp.md",show=False); r.c("ad"); codes(r,"default","copy adopted"); r.w("cp",text("aa",600,True).replace("w1","W1")); codes(r,label="copy edited 600"); r.w("cp",text("aa",601,True)); codes(r,label="copy 601"); r.x("git checkout -q HEAD -- docs"); 
    r.x("git rm -q docs/notes/a.md"); r.c("rm"); codes(r,"default","deleted"); r.w("a",text("aa",600,True)); r.c("back"); codes(r,"default","restored")
    r.x("git rm -q docs/notes/a.md"); r.c("rm"); r.w("a",text("aa",600,True).replace("w1","W1")); r.c("back"); codes(r,"default","restored edited"); r.w("a",text("aa",601,True)); codes(r,label="601")
@sc
def storage_prefix():
    "storage moved with git mv and config; prefix changed; then edited"
    r=base("sp"); r.x("mkdir -p docs/x; git mv docs/notes docs/x/n"); r.cfg=r.cfg.replace("docs/notes","docs/x/n"); r.w(".tessera/registries.toml",r.cfg%SHAPE); codes(r,label="storage moved staged"); r.c("st"); codes(r,"default","storage moved"); r.t("sync"); r.c("s"); codes(r,"default")
    r.F="docs/x/n/"; r.w("a",text("aa",600,True).replace("w1","W1")); codes(r,label="a edited 600"); r.w("a",text("aa",601,True)); codes(r,label="a 601"); r.x("git checkout -q HEAD -- docs")
    r.x("git mv docs/x/n/loose.md docs/x/n/l2.md"); r.c("l2"); r.t("adopt docs/x/n/l2.md",show=False); r.c("ad"); codes(r,"default","loose moved, adopted")
    r.cfg=r.cfg.replace('prefix = "NOTE"','prefix = "MEMO"'); r.w(".tessera/registries.toml",r.cfg%SHAPE); codes(r,label="prefix staged"); r.c("p"); r.t("sync"); r.c("s"); codes(r,"default","prefix changed"); r.w("a",text("aa",600,True).replace("w1","W1")); codes(r,label="a edited 600"); r.w("a",text("aa",601,True)); codes(r,label="a 601")
@sc
def chain():
    "a chain of renames over landings, squash each, no sync between; then sync; rename back"
    r=base("ch")
    for k,(x,y) in enumerate((("a","c"),("c","d"),("d","e"),("e","a"),("a","f"))):
        r.branch(f"w{k}"); r.mv(x,y); codes(r); r.land(f"w{k}","squash"); codes(r,"default",f"{x}->{y}"); 
    r.w("f",text("aa",600,True).replace("w1","W1")); codes(r,label="edited 600"); r.w("f",text("aa",601,True)); codes(r,label="601"); r.x("git checkout -q HEAD -- docs"); r.t("sync"); r.c("s"); r.w("f",text("aa",600,True).replace("w1","W1")); codes(r,label="edited 600"); r.w("f",text("aa",601,True)); codes(r,label="601")
@sc
def two_branches():
    "two branches rename one file: to the same name, to two names"
    for y in ("c","d"):
        r=base("tb"); r.branch("w1"); r.mv("a","c"); r.x("git checkout -q main"); r.branch("w2"); r.mv("a",y); r.x("git checkout -q main"); r.land("w1","squash"); codes(r,"default")
        p=r.x("git merge --no-ff -m m w2",ok=True); print("   merge exit",p.returncode, r.x("git status --porcelain").stdout.split("\n"))
        if p.returncode: r.x("git rm -q --cached docs/notes/a.md",ok=True); r.x("git add -A"); codes(r,label="both kept"); r.v=1; r.t("check --tree staged"); r.v=0
        r.x("git add -A; git commit -q --allow-empty -m m"); codes(r,"default" if 0 else "staged"); print("  ",r.list("staged",0))
@sc
def split():
    "text of a split over a and a new entry; the cap for the new one"
    r=base("sl"); r.w("a","# Subject aa\n\nshort\n"); r.w("part","# Part\n\n"+"\n".join(text("aa",600,True).split("\n")[1:])); r.c("split"); r.t("adopt docs/notes/part.md",show=False); r.c("ad"); codes(r,"default")
@sc
def case():
    "case-only rename"
    r=base("cs"); r.mv("a","A"); codes(r,"default"); r.t("sync"); r.c("s"); codes(r,"default"); r.w("A",text("aa",600,True).replace("w1","W1")); codes(r,label="600"); r.w("A",text("aa",601,True)); codes(r,label="601")
@sc
def draft():
    "loose at its place edited and drafted; at m edited; validated"
    for mv in (0,1):
      for n in (600,601):
        r=base("dr"); r.branch("w"); r.t("draft start",show=False)
        if mv: r.x("git mv docs/notes/loose.md docs/notes/m.md")
        nm="m" if mv else "loose"; r.w(nm,text("lo",n,True).replace("w1","W1")); r.t(f"adopt docs/notes/{nm}.md",show=False); r.c("d",push=False); codes(r,label=f"mv={mv} {n} drafted")
        p=r.t("draft stop --plan --json",show=False); print("    plan exit",p.returncode,re.findall(r"E-[A-Z-]+",p.stdout+p.stderr)[:4])
        m=re.search(r'"digest": ?"([^"]+)"',p.stdout)
        if m: r.t(f"draft stop --digest {m[1]}",show=False); r.c("v",push=False); codes(r,label="validated")
@sc
def gain():
    "a contributor who wants room"
    r=base("gn",{"a":text("aa",900,True),"b":text("bb",550,True),"loose":text("lo",600,True)})
    r.w("n",NEW(380)+""); r.w("n",(r.d/"docs/notes/n.md").read_text().replace("# Subject nw","# Subject nw",1)); r.c("n"); r.t("adopt docs/notes/n.md",show=False); r.c("ad"); print("  ",r.list("default",0)); codes(r,"default","new fits but Owner missing?")
    r.w("n","# Subject nw\n\n**Owner:** x\n"); r.c("own"); codes(r,"default","new fits")
    # 1 rename b away and n over b, unsynced
    r.branch("g1"); r.x("git rm -q docs/notes/a.md"); r.c("rm",push=False); r.mv("n","a"); r.w("a",big("zz",900)); r.c("grow",push=False); codes(r,label="new moved to old big's name then 900, unrecorded"); r.t("sync",show=False); r.c("s",push=False); codes(r,label="after sync on branch"); r.x("git checkout -q main")
    # 2 relink n's number to a held file on a branch
    r.branch("g2"); r.x("git rm -q docs/notes/n.md docs/notes/b.md"); r.c("rm",push=False); r.t("relink NOTE-3 docs/notes/loose.md",show=False); r.w("loose",big("zz",600)); r.c("x",push=False); codes(r,label="new relinked to loose, edited, unrecorded"); r.x("git checkout -q main")
    # 3 name NOTE-3.md for number? file named NOTE-1.md for NOTE-3
    r.branch("g3"); r.mv("n","NOTE-1"); codes(r,label="new named NOTE-1.md"); r.x("git checkout -q main")
    # 4 loose line endings/trailing: old doc padded with blanks at its end: unlimited
    r.branch("g4"); r.w("a",text("aa",900,True)+"\n"*5000); codes(r,label="5000 blank lines"); r.x("git checkout -q -f main")
    # 5 text hidden above the title
    r.branch("g5"); r.w("a","<!-- "+"x"*5000+" -->\n"+text("aa",900,True)); codes(r,label="5000 bytes above the title of an old Entry"); r.x("git checkout -q -f main")
    # 6 config change with entry in one commit: raise caps?  B moved in one branch of two commits
    r.branch("g6"); r.w("n",big("zz",900)); r.w(".tessera/registries.toml",r.cfg%""); codes(r,label="shape removed + big new"); r.c("rmshape",push=False); r.w(".tessera/registries.toml",r.cfg%SHAPE); codes(r,label="shape back, branch"); r.c("back",push=False)
    for how in ("squash",): r.land("g6",how); codes(r,"default","landed "+how)
for k,f in S.items():
    if not only or k in only: print("######",k,":",f.__doc__,f"[{b}]"); f()
