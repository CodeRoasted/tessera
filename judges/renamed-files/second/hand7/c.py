"""Hand scenarios on cited_from. python3 c.py <name>...  ; TESSR_NEW = build"""
import sys; sys.path.insert(0,"/home/user/lab/verdict7/hand"); import os,json
from w import *
sys.stdout.reconfigure(line_buffering=True)
b="new"
def reg(key,pre,kind,path,extra=""): return f'[registries.{key}]\nprefix = "{pre}"\ntitle = "{key.title()}"\ncounter_start = 1\n\n[registries.{key}.storage]\nkind = "{kind}"\npath = "{path}"\n{extra}\n'
PAGES=reg("pages","PAGE","directory","docs/pages")
JOBS=reg("jobs","JOB","file","docs/jobs.md",'\n[registries.jobs.rows]\non = "heading"\nlevel = 2\n')
ITEMS=reg("items","ITEM","file","docs/items.md",'\n[registries.items.rows]\non = "table"\ncolumn = "ID"\nkey = "id"\ntitle_column = "Title"\n')
def cfg(*regs,cit=""): return CFG.replace("[allocator]","".join(regs)+"[allocator]")+cit
SH='\n[registries.notes.shape]\nenforce = "new"\ncited_from = ["notes"]\n'
def refs(r,label,want,tree="default",cwd=None):
    if tree=="staged": r.x("git add -A",cwd=cwd)
    p=r.t(f"check --tree {tree} --json",show=False,cwd=cwd)
    try: d=json.loads(p.stdout)
    except Exception: print("  CRASH?",label,p.returncode,p.stdout[-600:],p.stderr[-900:]); return
    e=[(x["code"],x["location"]) for x in d.get("errors",[])]
    if "error" in d: e=[d["error"].get("code"),d["error"].get("message","")[:200]]
    got=sorted(x[1].split(":")[0] for x in e if x[0]=="E-CITE-FROM") if e and isinstance(e[0],tuple) else e
    other=[x for x in e if isinstance(x,tuple) and x[0]!="E-CITE-FROM"]
    print(("  ok   " if got==sorted(want) else "  BAD  ")+f"{label} [{tree}] exit {p.returncode} E-CITE-FROM={got} want={sorted(want)}"+(f" other={other}" if other else "")); return d
P_="# Page %s\n\nIt leans on NOTE-1 here, says %s.\n"
def pg(n): return P_%(n,n)
S={}
def sc(f): S[f.__name__]=f; return f
def world(docs,c,shape=SH,adopt=(),pre=None):
    r=R(b,sys._getframe(1).f_code.co_name,verbose=False); d={"NOTE-1":"# One\n",**docs}
    r.start(d,[],cfg=c,shape=None); r.t("sync",show=False)
    for a in adopt:
        p=r.t(f"adopt {a}",show=False); assert p.returncode==0,p.stdout+p.stderr
    r.c("adopt")
    if pre: pre(r)
    r.w(".tessera/registries.toml",c%shape); r.c("shape"); return r
def setcfg(r,c,shape=SH): r.w(".tessera/registries.toml",c%shape); r.c("cfg")
def squash(r,f,label,want):
    r.branch("w"); f(r); refs(r,label+" on the branch",want,"staged"); r.t("sync",show=False); r.c("s",push=False); r.land("w","squash"); refs(r,label+" squashed",want); r.x("git branch -D w")
def onto(a,h):
    def f(r): r.x(f"git rm -q {h}"); r.c("rm",push=False); r.x(f"git mv {a} {h}"); r.c("mv",push=False)
    return f
@sc
def outside():
    "old pages outside docs/, code, a hidden folder, no extension, names with spaces and letters beyond ASCII"
    c=cfg(PAGES)
    d={"guide/a.md":pg("ga"),"docs/top.md":"# Top\n\nx\n","src/x.py":"# see NOTE-1 for x\nX = 1\n",".hid/h.md":pg("hid"),"src/held.py":"Y = 2\n","docs/LICENCE":"text NOTE-1 text\n","docs/naïve page.md":pg("na")}
    r=world(d,c); refs(r,"at B",[])
    squash(r,onto("guide/a.md","docs/top.md"),"guide/a.md onto docs/top.md",[])
    squash(r,onto("src/x.py","src/held.py"),"code onto held code",[])
    r.x("mkdir -p a b; cp .hid/h.md a/h.md; cp docs/LICENCE b/L; cp 'docs/naïve page.md' 'b/ü n.md'"); r.c("copies"); refs(r,"copies",[])
    for q in ("a/h.md","b/L","b/ü n.md","src/held.py"): f=r.d/q; f.write_bytes(f.read_bytes().replace(b"\n",b"\r\n"))
    r.c("crlf"); refs(r,"the copies and the code in CRLF",[]); print("   crlf lines",[(r.d/q).read_bytes().count(b"\r") for q in ("a/h.md","b/L","src/held.py")])
    r.w("a/h.md",pg("hid").replace("here","there")); r.w("b/L","text NOTE-1 texte\n"); r.c("edit copies"); refs(r,"copies with one word changed",["a/h.md","b/L"])
@sc
def excluded():
    "an old page that the citation scope left out at B, moved into it, or the exclusion removed; edited too"
    c0=cfg(PAGES,cit='\n[citations]\nexclude = ["attic/**"]\n'); c1=cfg(PAGES)
    r=world({"attic/a.md":pg("a"),"attic/b.md":pg("b"),"attic/c.md":pg("c"),"docs/held.md":"# H\n\nx\n"},c0); refs(r,"at B",[])
    squash(r,onto("attic/a.md","docs/held.md"),"attic page onto held",[])
    r.w("docs/b.md",pg("b").replace("here","hier")); r.c("copy edited"); refs(r,"attic copy, a word changed",["docs/b.md"])
    r.x("git rm -q docs/b.md"); r.c("rm")
    setcfg(r,c1); refs(r,"exclusion removed",[])
    r.x("git rm -q attic/c.md"); r.c("rm c"); r.w("attic/c.md",pg("c")); r.c("back"); refs(r,"c put back",[])
@sc
def undeclared():
    "B did not declare the citing File registry, nor the citing folder; declared later"
    A="## JOB-1 — one\n\nIt leans on NOTE-1 here.\n"; B="## JOB-2 — two\n\nplain words of two\nand more words\nand yet more words\n"
    I="# Items\n\n| ID | Title |\n|---|---|\n| ITEM-1 | as NOTE-1 says |\n| ITEM-2 | plain two |\n| ITEM-3 | plain three |\n"
    c0=cfg(); c1=cfg(PAGES,JOBS,ITEMS)
    r=world({"docs/jobs.md":"# Jobs\n\n"+A+"\n"+B,"docs/items.md":I,"docs/pages/a.md":pg("a"),"docs/pages/held.md":"# H\n\nx\n"},c0); refs(r,"at B",[])
    setcfg(r,c1); p=r.t("sync",show=False); r.t("adopt docs/pages/a.md",show=False); r.c("ad"); refs(r,"declared later",[])
    r.w("docs/jobs.md","# Jobs\n\n"+B+"\n"+A); r.c("row moved"); refs(r,"heading row moved",[])
    r.w("docs/items.md","# Items\n\n| ID | Title |\n|---|---|\n| ITEM-2 | plain two |\n| ITEM-3 | plain three |\n| ITEM-1 | as NOTE-1 says |\n"); r.c("row moved"); refs(r,"table row moved",[])
    squash(r,onto("docs/pages/a.md","docs/pages/held.md"),"page moved",[])
    r.w("docs/jobs.md","# Jobs\n\n"+B+"\n"+A.replace("here","there")); r.c("row edit"); refs(r,"moved row edited",["docs/jobs.md"])
    r.w("docs/items.md","# Items\n\n| ID | Title |\n|---|---|\n| ITEM-2 | plain two |\n| ITEM-3 | plain three |\n| ITEM-1 | as NOTE-1 tells |\n"); r.c("row edit"); refs(r,"moved table row edited too",["docs/jobs.md","docs/items.md"])
@sc
def rowsmoved():
    "the File registry's file moved since B, its row moved in it; the declared shape of rows changed"
    A="## JOB-1 — one\n\nIt leans on NOTE-1 here.\n"; B="## JOB-2 — two\n\nplain words of two\nand more words\nand yet more words\n"
    c=cfg(JOBS); r=world({"docs/jobs.md":"# Jobs\n\n"+A+"\n"+B},c); refs(r,"at B",[])
    c2=c.replace("docs/jobs.md","docs/work.md"); r.x("git mv docs/jobs.md docs/work.md"); r.w(".tessera/registries.toml",c2%SH); r.w("docs/work.md","# Work\n\n"+B+"\n"+A); r.c("moved"); refs(r,"storage and row moved in one commit",[])
    r.w("docs/work.md","# Work\n\n"+B+"\n"+A.replace("\n","\r\n")+"\n\n"); r.c("crlf"); refs(r,"row in CRLF",[])
    r.w("docs/work.md","# Work\n\n"+B+"\nIt leans on NOTE-1 here.\n"); r.c("line alone"); refs(r,"its line alone under another row",["docs/work.md"])
@sc
def foreign():
    "the citing page's registry has its own, later or earlier, baseline"
    PS='\n[registries.pages.shape]\nenforce = "new"\n\n[[registries.pages.shape.fields]]\nname = "Owner"\n'
    c=cfg(PAGES); r=world({"docs/pages/a.md":pg("a"),"docs/pages/held.md":"# H\n\nx\n"},c,adopt=["docs/pages/a.md"]); refs(r,"at B",[])
    r.w("docs/pages/late.md",pg("late")); r.c("late"); refs(r,"late, before pages declares its shape",["docs/pages/late.md"])
    setcfg(r,c,SH+PS); refs(r,"pages declares new: late is old for pages, new for notes",["docs/pages/late.md"])
    squash(r,onto("docs/pages/a.md","docs/pages/held.md"),"a moved",["docs/pages/late.md"])
    r=world({"docs/pages/a.md":pg("a"),"docs/pages/held.md":"# H\n\nx\n","docs/pages/b.md":pg("b")},c,shape=PS); r.w("docs/pages/mid.md",pg("mid")); r.c("mid"); setcfg(r,c,SH+PS); refs(r,"notes' baseline after pages', mid old for notes",[])
    r.x("git rm -q docs/pages/mid.md"); r.c("rm"); r.w("docs/pages/mid.md",pg("mid")); r.c("back"); refs(r,"mid put back",[])
@sc
def horizon():
    "never behind the Horizon: a page of B gone before the Horizon and put back after; one written between"
    c=cfg(PAGES); r=world({"docs/pages/a.md":pg("a"),"docs/keep.md":pg("k"),"docs/held.md":"# H\n\nx\n"},c); refs(r,"at B",[])
    r.w("docs/mid.md",pg("mid")); r.x("git rm -q docs/pages/a.md"); r.c("a gone, mid written"); refs(r,"before the Horizon",["docs/mid.md"])
    h=r.x("git rev-parse HEAD").stdout.strip(); r.x(f"git push -q origin {h}^:refs/tags/behind")
    c2=c+f'\n[horizon]\nstart = "{h}"\n'; setcfg(r,c2); refs(r,"Horizon set",[])
    r.x("git rm -q docs/mid.md"); r.c("rm mid"); r.w("docs/mid2.md",pg("mid")); r.c("mid back"); refs(r,"mid back under another name",[])
    squash(r,onto("docs/keep.md","docs/held.md"),"keep moved",[])
    r.w("docs/pages/a.md",pg("a")); r.c("a back"); refs(r,"a, gone at the Horizon, put back",["docs/pages/a.md"])
    r.x(f"git clone -q --shallow-exclude=behind --no-tags file://{r.root}/remote.git shallow",cwd=r.root); refs(r,"shallow clone",["docs/pages/a.md"],cwd=r.root/"shallow")
@sc
def odd():
    "a submodule, a symlink, latin-1 and binary files in B's tree; a citing file that is not UTF-8"
    c=cfg(PAGES); r=R(b,"odd",verbose=False)
    def pre(r):
        r.x("git clone -q ../remote.git ../sub",ok=True); r.x("git -c protocol.file.allow=always submodule add -q ../remote.git vendor/sub"); r.x("ln -s nowhere link; ln -s docs/a.md link2"); (r.d/"bin").write_bytes(bytes(range(256))*4000); (r.d/"docs/lat.md").write_bytes(b"# Caf\xe9\n\nsee NOTE-1 \xe9\xe8.\n"); (r.d/"empty").write_bytes(b""); (r.d/"docs/bom.md").write_bytes(b"\xef\xbb\xbf# Bom\n\nsee NOTE-1.\n"); r.c("odd")
    r=world({"docs/a.md":pg("a"),"docs/held.md":"# H\n\nx\n"},c,pre=pre); refs(r,"at B",[])
    r.x("git rm -q docs/held.md; git commit -qm x; git mv docs/lat.md docs/held.md"); r.c("mv"); refs(r,"latin-1 moved",[])
    r.x("git rm -q docs/bom.md; git commit -qm x"); (r.d/"docs/bom.md").write_bytes(b"\xef\xbb\xbf# Bom\r\n\r\nsee NOTE-1.\r\n"); r.c("bom"); refs(r,"bom back in CRLF",[])
    (r.d/"docs/lat2.md").write_bytes(b"# Caf\xe8\n\nsee NOTE-1 \xe9\xe8.\n"); r.c("x"); refs(r,"latin-1 copy, one byte changed",["docs/lat2.md"])
    r.x("git rm -q docs/a.md; git commit -qm x; ln -s ../docs/held.md docs/s.md"); r.c("sym"); refs(r,"symlink to a citing file",["docs/lat2.md"])
@sc
def partial():
    "a clone without the blobs (--filter=blob:none), online then with its remote gone; a shallow clone of depth 1"
    c=cfg(PAGES); r=world({"docs/a.md":pg("a"),"docs/x.md":"# X\n\nx\n","docs/y.md":"# Y\n\ny\n"},c)
    r.x("git rm -q docs/x.md; git commit -qm x"); r.w("docs/copy.md",pg("a")+"\n\n"); r.w("docs/new.md",pg("new")); r.c("copy, new")
    r.x("git -C ../remote.git config uploadpack.allowFilter true"); refs(r,"full",["docs/new.md"])
    r.x(f"git clone -q --filter=blob:none file://{r.root}/remote.git part",cwd=r.root); refs(r,"partial",["docs/new.md"],cwd=r.root/"part")
    r.x(f"git clone -q --filter=blob:none file://{r.root}/remote.git part2; mv remote.git gone.git",cwd=r.root); refs(r,"partial, remote gone",["docs/new.md"],cwd=r.root/"part2")
    r.x("mv gone.git remote.git",cwd=r.root); r.x(f"git clone -q --depth 1 file://{r.root}/remote.git d1",cwd=r.root); refs(r,"depth 1",["docs/new.md"],cwd=r.root/"d1")
@sc
def trees():
    "the working tree, the index and CRLF checkouts; an edited line; status"
    c=cfg(PAGES); r=world({"docs/a.md":pg("a"),"docs/b.md":pg("b"),"docs/held.md":"# H\n\nx\n"},c)
    r.x("git mv -f docs/a.md docs/held.md"); refs(r,"onto held, staged",[],"staged"); refs(r,"onto held",[],"worktree"); r.w("docs/held.md",pg("a").replace("here","her")); refs(r,"edited in the working tree",["docs/held.md"],"worktree"); refs(r,"index still old",[],"index") if 0 else None
    r.x("git add -A"); refs(r,"edited staged",["docs/held.md"],"staged"); r.x("git reset -q --hard")
    r.w("docs/b.md","new first line\n"+pg("b")); r.c("b edited beside the line"); refs(r,"blame spares it",[])
    r.w("docs/b.md","new first line\n"+pg("b").replace("here","now")); r.c("b edited on the line"); d=refs(r,"line edited",["docs/b.md"])
    p=r.t("status",show=False); print("   ", [l for l in p.stdout.splitlines() if "shape" in l])
@sc
def lexicon():
    "a row of the Global registry that cites NOTE-1, moved in its declaring file; two cited registries with two baselines; an attic page twice"
    g='[global]\nkey = "lexicon"\nprefix = "TERM"\ntitle = "Names"\nfiles = ["docs/lexicon.md"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Aliases"\n\n'
    c=cfg().replace("[registries.notes]",g+"[registries.notes]",1); rows=["| Aldebaran |  | as NOTE-1 says |","| Betelgeuse |  | plain |","| Cassiopeia |  | plain too |"]; L=lambda x: "# Lexicon\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"+"\n".join(x)+"\n"
    r=world({"docs/lexicon.md":L(rows)},c); refs(r,"at B",[])
    r.w("docs/lexicon.md",L([rows[1],rows[2],rows[0]])); r.c("row moved"); refs(r,"lexicon row moved in its file",[])
@sc
def two():
    "two cited registries with two baselines, one page citing both; a page of the first's tree, one written between"
    D=reg("decs","DEC","directory","docs/decs"); c=cfg(D); SD='\n[registries.decs.shape]\nenforce = "new"\ncited_from = ["decs"]\n'
    both=lambda t: f"# {t}\n\nsee NOTE-1 for {t}\n\nsee DEC-1 for {t}\n"
    r=world({"docs/decs/DEC-1.md":"# D\n","docs/old.md":both("old"),"docs/h.md":"# h\n"},c); refs(r,"at the first baseline",[])
    r.w("docs/mid.md",both("mid")); r.c("mid"); refs(r,"mid, DEC free yet",["docs/mid.md"]); setcfg(r,c,SH+SD); refs(r,"two shapes: mid is old for DEC alone",["docs/mid.md"])
    r.x("git rm -q docs/mid.md; git commit -qm rm; git rm -q docs/h.md; git commit -qm rm2; git mv docs/old.md docs/h.md"); r.c("old onto h"); refs(r,"old moved onto a deleted name",[]); r.w("docs/mid.md",both("mid")); r.c("back"); d=refs(r,"mid put back: NOTE alone refused",["docs/mid.md"]); print("   ",[(e["location"],e["message"][:60]) for e in d["errors"] if e["code"]=="E-CITE-FROM"])
for k,f in S.items():
    if len(sys.argv)<2 or k in sys.argv[1:]:
        print("######",k,":",f.__doc__)
        try: f()
        except (SystemExit,AssertionError) as e: print("  SCRIPT",e)
