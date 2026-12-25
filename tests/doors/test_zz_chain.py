"""Scratch campaign: one branch written again several times in a row, by any operation, the hooks run by git.
Meaning is carried by a tagged twin that lives the same git commands; the text is edited as an author edits it."""
import json, os, random, re, sys, traceback
from collections import Counter
from pathlib import Path
import pytest
from support.rewritten import *
from support.world import write_lf

TAG = re.compile(r" ?<!--(.*?)-->"); ADDR = re.compile(r"DEC-1\.\d+")
CITING_FILES = ["rows.md", "said.md", "table.md"]
XT=os.environ.get('XT')
class Skip(Exception): pass

class Chain:
    def __init__(s, here):
        s.h = here; s.t = here.repo.parent/"twin"
        here.must("init","-q","-b","main",str(s.t), cwd=here.repo.parent); write_lf(s.t/"x","x\n")
        here.must("add","-A",cwd=s.t); here.must("commit","-qm","x",cwd=s.t)
        s.do("tag","zero")
    def roots(s): return (s.h.repo, s.t)
    def both(s,*a,hooked=False):
        return s.h.git(*(() if hooked else UNHOOKED),*a), s.h.git(*UNHOOKED,*a,cwd=s.t)
    def do(s,*a):
        for d in s.both(*a): assert d.returncode==0, (a,d.stdout,d.stderr)
    def may(s,*a):
        if XT and (a[0]=="rebase" or a[:2]==("merge","--squash")): a=(a[0],"-X","theirs",*a[1:])
        s.log.append("git "+" ".join(a))
        r,t = s.both(*a,hooked=True)
        out = said(r.stdout+"\n"+r.stderr)
        if "Traceback" in r.stdout+r.stderr: raise AssertionError(r.stderr)
        if r.returncode or t.returncode:
            raise Skip("conflict" if "CONFLICT" in r.stdout+r.stderr+t.stdout+t.stderr else "stopped: "+(r.stderr+t.stderr)[-80:])
        return out
    def fresh(s, seed):
        s.d = random.Random(f"chain {seed}"); s.log=[]; s.n=0
        for a in (("rebase","--abort"),("merge","--abort")): s.both(*a)
        for a in (("reset","-q","--hard"),("switch","-q","-f","--detach","zero"),("clean","-qfd"),("branch","-f","main","zero"),("switch","-q","main")): s.do(*a)
        s.both("branch","-D","topic"); s.both("branch","-D","other")
        s.h.env.pop("GIT_SEQUENCE_EDITOR",None); s.h.env["GIT_EDITOR"]="true"
    def new(s,p): s.n+=1; return f"{p}{s.n}"
    # text
    def read(s,p): return [ (r/p).read_text().split("\n") for r in s.roots()]
    def put(s,p,real,twin):
        write_lf(s.h.repo/p,"\n".join(real)); write_lf(s.t/p,"\n".join(twin))
    def items(s):
        return [l[2:] for l in (s.h.repo/DEC_1).read_text().split("\n") if l.startswith("- ")]
    def addr(s):
        out={}
        for i,l in enumerate(s.items(),1):
            k=l.split()[1]
            if k in out: raise Skip("item twice")
            out[k]=f"DEC-1.{i}"
        return out
    def setitems(s,items):
        for r in s.roots(): (r/DEC_1).parent.mkdir(parents=True, exist_ok=True); write_lf(r/DEC_1, listing(*items))
    def edit(s,who,insert=.7):
        it=s.items(); a=s.d.random(); at=s.d.randrange(len(it))
        if a<insert or len(it)<4: it.insert(s.d.choice((0,at,at)),f"Rule {s.new(who)} holds.")
        elif a<insert+.1: it.pop(at)
        elif a<insert+.22:
            b=s.d.randrange(len(it)); it[at],it[b]=it[b],it[at]
        else: it[at]=f"Rule {it[at].split()[1]} binds {s.new('w')}."
        s.setitems(it)
    def cite(s,who):
        p=s.d.choice(CITING_FILES); real,twin=s.read(p); a=s.addr(); item=s.d.choice(list(a))
        line={"rows.md":f"- {a[item]}","said.md":f"Word {s.new(who)} is {a[item]}.","table.md":f"| {a[item]} |"}[p]
        mark=real.index("Of the branch, a paragraph.")
        lo,hi=(2,mark-1) if who=="m" else (mark+(4 if p=="table.md" else 2),len(real)-1)
        lo=4 if who=="m" and p=="table.md" else lo
        at=s.d.choice((hi,s.d.randint(lo,hi)))
        real.insert(at,line); twin.insert(at,f"{line} <!--{item}-->"); s.put(p,real,twin)
    def uncite(s):
        p=s.d.choice(CITING_FILES); real,twin=s.read(p); mark=real.index("Of the branch, a paragraph.")
        own=[i for i in range(mark,len(real)) if ADDR.search(real[i])]
        if own:
            i=s.d.choice(own); real.pop(i); twin.pop(i); s.put(p,real,twin)
    def lines(s):
        a=s.addr(); out=[]
        for p in CITING_FILES:
            real,twin=s.read(p)
            if real!=[TAG.sub("",l) for l in twin]: raise Skip("twin differs")
            for i,(r,t) in enumerate(zip(real,twin)):
                m=TAG.search(t)
                if m: out.append((p,i,ADDR.search(r)[0],m[1],a.get(m[1])))
        return out
    def repair(s):
        """the author, whole: every line written with the address of what it means; one of an item gone is removed."""
        for p in CITING_FILES:
            real,twin=s.read(p); a=s.addr(); R,T=[],[]
            for r,t in zip(real,twin):
                m=TAG.search(t)
                if m:
                    if m[1] not in a: continue
                    r=ADDR.sub(a[m[1]],r); t=ADDR.sub(a[m[1]],t,count=1)
                R.append(r);T.append(t)
            s.put(p,R,T)
    def commit(s,m=None):
        s.do("add","-A"); s.do("commit","-q","--allow-empty","-m",m or s.new("work "))
    def tip(s,r="HEAD"): return s.h.at(r)
    def work(s,who,k,edits=.4):
        for _ in range(k):
            if s.d.random()<(edits if who=="t" else .85): s.edit(who); s.repair()
            for _ in range(s.d.randint(1,3) if who=="t" else s.d.randint(0,1)): s.cite(who)
            if who=="t" and s.d.random()<.12: s.uncite()
            s.commit()
    def published(s): s.h.must("update-ref","refs/remotes/origin/main","main")
    def main_moves(s):
        s.do("switch","-q","main"); s.work("m",s.d.randint(1,2)); s.published(); s.do("switch","-q","topic"); s.log.append("main moves")

def begin(c):
    c.setitems([f"Rule s{i} holds." for i in range(c.d.randint(4,6))])
    for p in CITING_FILES:
        head=["","| R |","|---|"] if p=="table.md" else [""]
        t=["# "+p,*head,"","Of the branch, a paragraph.",*head,""]
        c.put(p,t,list(t))
    for _ in range(c.d.randrange(3)): c.cite("m")
    c.commit("base"); c.published(); c.do("switch","-q","-C","topic"); c.do("tag","-f","fork"); c.work("t",c.d.randint(1,3))

def own(c): return len(c.h.must("rev-list","--first-parent","main..topic").split())

KEEP=float(os.environ.get("KEEP","0")); OPS=os.environ["OPS"].split(",") if os.environ.get("OPS") else ["rebase","onto","i-squash","i-reorder","i-drop","amend","pull","other","merge","reset","reset","resetsplit","squash"]
def neighbour(c,p,base=("O","H")):
    """git's blame of `p`, in O or a commit of its own, or in the judged commit, names another commit than the twin's does."""
    for tag in base:
        subj=[{s:h for h,s in (l.split(" ",1) for l in c.h.must("log","--format=%H %s",tag,cwd=r).splitlines())} for r in (None,c.t)]
        inv=[{h:s for s,h in m.items()} for m in subj]
        revs=c.h.must("rev-list","--full-history","O","^H","--",p).split() if tag=="O" else [c.h.at("H")]
        for h in revs:
            s=inv[0].get(h)
            if s not in subj[1]: continue
            if tag=="H" and False: continue
            b=[[inv[k].get(l.split()[0].lstrip("^")) for l in c.h.git("blame","-s","-l","--root",x,"--",p,cwd=r).stdout.splitlines()] for k,(x,r) in enumerate(((h,None),(subj[1][s],c.t)))]
            if b[0]!=b[1]: return tag
    return None
def held(c,rev,p,line):
    return c.h.git("show",f"{rev}:{p}").stdout.split("\n").count(line)
def shape(l): return ADDR.sub("@",l)
def cause(c,p,op,old,i=None):
    out=[]
    if i is not None:
        real,twin=c.read(p); line=real[i]
        if op.startswith("reset") and held(c,"R",p,line)>=real.count(line): out.append("L:correction taken back (HEAD held it)")
        t=next((x for x in c.h.must("log","-g","--format=%H",cwd=c.t).split() if c.h.must("log","-1","--format=%s",x,cwd=c.t)==c.h.must("log","-1","--format=%s","O")),None)
        if t:
            o=[l for l in c.h.git("show",f"{t}:{p}",cwd=c.t).stdout.split("\n") if TAG.search(l) and shape(TAG.sub("",l))==shape(line)]
            n=[l for l in twin if TAG.search(l) and shape(TAG.sub("",l))==shape(line)]
            a=Counter(TAG.search(l)[1] for l in o); b=Counter(TAG.search(l)[1] for l in n)
            if len(o)>1 or len(n)>1: out.append("rows alike, "+("same items" if a==b else "as many, other items" if len(o)==len(n) else "another number"))
            if b[TAG.search(twin[i])[1]]>a[TAG.search(twin[i])[1]]: out.append("not in O")
    k=0
    for l in c.log: k=k+1 if l.startswith("reset") else k if not l.startswith("git ") or "amend" in l else 0
    if k>1: out.append("several resets")
    x=cause1(c,p,op,old)
    return "; ".join(out+([x] if x!="two resets" else []))
def cause1(c,p,op,old):
    c.do("tag","-f","H")
    if op=="squash": c.sq=1
    n=neighbour(c,p)
    if n: return "neighbour in "+n
    if op.startswith("reset"):
        k=[l for l in c.log]; back=0
        for l in reversed(k):
            if l.startswith("git ") and "amend" not in l: break
            back+=l.startswith("reset")
        if back>1: return "two resets"
    if op=="i-drop" and any("SETTLED" in l for l in c.log): return "a repair can be dropped"
    return "?"
def step(c,op):
    c.do("tag","-f","O")
    """does the operation; returns (old tips named, what was printed, tree judged 'HEAD'|'staged')"""
    old=c.tip()
    if op in ("rebase","onto","i-squash","i-reorder","i-drop"):
        c.main_moves()
        if op=="rebase": out=c.may("rebase",*(["--force-rebase"] if c.d.random()<.5 else []),"main")
        elif op=="onto": out=c.may("rebase","--onto","main",c.h.must("merge-base","main","topic")) if False else c.may("rebase","--onto","main","main")
        else:
            n=len(c.h.must("rev-list","--no-merges","main..topic").split())
            if n<2: raise Skip("one commit")
            i=c.d.randrange(1,n+1)
            sc={"i-squash":"2,$s/^pick/squash/","i-reorder":f"{n-1}{{h;d;}};{n}{{G;}}","i-drop":f"{i}s/^pick/drop/"}[op]
            c.h.env["GIT_SEQUENCE_EDITOR"]=f"sed -i.bak -e '/^#/d' -e '/^$/d' -e '{sc}'"
            out=c.may("rebase","-i","--empty=drop","main")
        return old,out
    if op=="amend":
        if c.d.random()<.8: c.edit("t",.85)
        if c.d.random()<.4: c.cite("t") if False else None
        c.do("add","-A"); return old,c.may("commit","-q","--amend","--no-verify","--allow-empty","--no-edit")
    if op in ("pull","other"):
        # a colleague's branch from the fork point: his insertion; the branch goes over it
        c.do("switch","-q","-C","other","fork" if op=="other" else "main"); c.edit("m",.85); c.repair(); c.commit(); c.do("switch","-q","topic")
        return old,c.may("rebase","other")
    if op=="merge":
        c.main_moves(); 
        c.log.append("merge main, lines repaired in it")
        r,t=c.both("merge","-q","--no-ff","--no-commit","main")
        if r.returncode or t.returncode: raise Skip("conflict")
        c.lines(); c.repair(); c.do("add","-A"); c.do("commit","-q","--allow-empty","--no-edit"); c.work("t",c.d.randint(0,1)); return None,None
    if op in ("reset","resetsplit"):
        n=own(c)
        if n<1: raise Skip("nothing to reset")
        k=c.d.randint(1,min(n,3)); mode=c.d.choice(["--soft","--mixed"])
        c.log.append(f"reset {mode} {k}"); c.do("reset","-q",mode,f"HEAD~{k}"); c.do("tag","-f","R")
        c.edit("t",.9)
        if op=="reset": c.do("add","-A"); return old,c.precommit("again")
        c.do("reset","-q"); files=[DEC_1,*CITING_FILES]; c.d.shuffle(files); out=[]
        cut=c.d.randint(1,3)
        for part in (files[:cut],files[cut:]):
            c.do("add","--",*part)
            if c.h.git("diff","--cached","--quiet").returncode==0: continue
            out+=c.precommit("part")
        return old,out
    raise AssertionError(op)

def keep(c,out,op,seen):
    """the author answers some notices by leaving the line: it means what it cites now, from that commit on."""
    if not KEEP or op=="squash": return
    named,_=places(out); a={v:k for k,v in c.addr().items()}; done=0
    for p in CITING_FILES:
        real,twin=c.read(p)
        for i,(r,t) in enumerate(zip(real,twin)):
            m=TAG.search(t)
            if m and (p,i+1) in named and named[(p,i+1)][0]=="left" and c.d.random()<KEEP:
                ad=ADDR.search(r)[0]
                if ad in a: twin[i]=r+f" <!--{a[ad]}-->"; done+=1
        write_lf(c.t/p,"\n".join(twin))
    if done: c.log.append(f"kept {done}"); seen["lines kept"]+=done; c.h.must("add","-A",cwd=c.t); c.do_twin("commit","-q","--amend","--no-edit")
Chain.keep=keep
def precommit(c,m):
    c.log.append("commit "+m)
    r=c.h.git("commit","-q","-m",m); out=said(r.stdout+"\n"+r.stderr)
    if "Traceback" in r.stdout+r.stderr: raise AssertionError(r.stderr)
    if r.returncode:
        assert "error[" in "\n".join(out),(r.stdout,r.stderr)
        c.refusals+=1
        c.h.must("commit","-q","--no-verify","-m",m)
    c.do_twin("commit","-q","-m",m); return out
Chain.precommit=precommit
Chain.do_twin=lambda s,*a: s.h.must(*UNHOOKED,*a,cwd=s.t)

def places(out):
    """what the printed lines name: path:line -> kind"""
    named,alikes={},{}
    for l in out:
        m=re.match(r"tessr: error\[(E-[A-Z-]+)\]: (\S+?):(\d+):\d+: (.*)",l)
        if m: named[(m[2],int(m[3]))]=(m[1],(re.search(r"expected (DEC-1\.\d+)",m[4]) or [None,None])[1])
        m=re.match(r"tessr: notice\[rewrite\]: (\S+?):(\d+):\d+: \S+ cited",l)
        if m: named[(m[1],int(m[2]))]=("left",None); last=(m[1],int(m[2]))
        m2=re.search(r"write (DEC-1\.\d+)",l)
        if m2 and l.startswith("  next") and named and list(named)[-1:]==[last]: named[last]=("left",m2[1])
        m=re.match(r"tessr: notice\[rewrite\]: (\S+?): \d+ lines? ",l)
        if m: alikes[m[1]]=l
        m=re.match(r"tessr: notice\[rewrite\]: (\S+?):(\d+):\d+: \S+ still names",l)
        if m: named[(m[1],int(m[2]))]=("right",None)
    return named,alikes

def judge(c,op,old,out,seen,bad,seed,tree="HEAD"):
    ls=c.lines(); named,alikes=places(out)
    before=set()
    wrong=[l for l in ls if l[2]!=l[4]]
    moved=bool(wrong)
    need=[l for l in wrong if (l[0],l[1]+1) not in named]
    plain={}
    if need or named:
        r=c.h.tessr("check","--tree",tree,"--json",*(("--was","main") if tree=="staged" else ())).json()
        plain={tuple(e["location"].split(":")[:2]):(e["code"],e["expected"]) for e in r["errors"]}
    for p,i,a,item,right in ls:
        n=named.get((p,i+1)); pl=plain.get((p,str(i+1)))
        if a!=right:
            if n and n[0]!="right":
                exp=n[1]
                if right and exp and exp!=right and n[0] in("left","E-CITE-STALE"): k=("late" if op=="resetsplit" and n[0]=="left" else "plain gives it too" if pl and pl[1]==exp else "WRONG TARGET"); bad.append((seed,op,"TARGET "+k+" "+cause(c,p,op,old),p,i+1,a,right,n,list(c.log),old)); seen[op,"told another address: "+k]+=1
                else: seen[op,"wrong, told"]+=1
            elif pl: 
                if right and pl[0]=="E-CITE-STALE" and pl[1]!=right: seen[op,"wrong, plain check gives another target"]+=1; bad.append((seed,op,"PLAIN other target "+cause(c,p,op,old),p,i+1,a,right,pl,list(c.log),old))
                else: seen[op,"wrong, refused by every check"]+=1
            elif p in alikes: seen[op,"wrong, notice not checked"]+=1
            else: bad.append((seed,op,"SILENT "+cause(c,p,op,old,i),p,i+1,a,right,item,list(c.log),old)); seen[op,"WRONG SILENT: "+bad[-1][2]]+=1
        else:
            if n and n[0]!="right":
                w=[x for x in c.items() if x.split()[1]==item]
                if "binds" in w[0]: seen[op,"right, its item reworded, asked"]+=1
                else: seen[op,"RIGHT, asked/refused"]+=1; bad.append((seed,op,"RIGHT ASKED "+cause(c,p,op,old),p,i+1,a,right,n,list(c.log),old))
            else: seen[op,"right, quiet"]+=1
    for p in alikes:
        if not any(l[0]==p and l[2]!=l[4] for l in ls): seen[op,"file notice, all its lines right"]+=1

def history(c,seed,seen,bad):
    c.fresh(seed); c.refusals=0; begin(c); done=0
    for _ in range(c.d.randint(2,4)):
        op=c.d.choice(OPS)
        try:
            if op=="squash":
                c.do("tag","-f","O"); old=c.tip(); c.main_moves(); c.do("switch","-q","main")
                out=c.may("merge","--squash","topic"); judge(c,op,old,out,seen,bad,seed,"staged")
                r=c.h.git("commit","-q","--no-edit"); w=[l for l in c.lines() if l[2]!=l[4]]
                c.repair(); 
                if r.returncode==0: seen[op,"commit passed"]+=1; c.do_twin("commit","-q","--allow-empty","--no-edit"); c.commit("repair")
                else: seen[op,"commit refused"]+=1; c.do("add","-A"); c.do("commit","-q","--allow-empty","--no-edit")
                c.published(); done+=1; seen["histories"]+=0
                if not XT: break
                c.log.append("squash landed; the branch goes on"); c.do("switch","-q","topic"); c.work("t",1); continue
            old,out=step(c,op)
            if out is None: continue
            judge(c,op,old,out,seen,bad,seed); done+=1
            # the author settles it all: sometimes by the printed command first, twice
            if c.d.random()<.4 and any("tessr fix --was" in l for l in out) :
                was=next(m[1] for l in out if (m:=re.search(r"tessr fix --was (\w+)",l)))
                want={(l[0],l[1]):(l[2],l[4]) for l in c.lines()}
                c.h.tessr("fix","--was",was); one=[(c.h.repo/p).read_text() for p in CITING_FILES]
                c.h.tessr("fix","--was",was); two=[(c.h.repo/p).read_text() for p in CITING_FILES]
                if one!=two: bad.append((seed,op,"FIX TWICE DIFFERS",was,list(c.log))); seen[op,"FIX TWICE DIFFERS"]+=1
                for p in CITING_FILES:
                    now=(c.h.repo/p).read_text().split("\n")
                    for (q,i),(a,right) in want.items():
                        if q==p:
                            g=ADDR.search(now[i])[0]
                            if a==right and g!=right: seen[op,"FIX HARMED A RIGHT LINE"]+=1; bad.append((seed,op,"FIX HARM "+cause(c,p,op,old),p,i+1,a,right,g,list(c.log),old))
                            if a!=right and g==right: seen[op,"fix repaired"]+=1
                            if a!=right and g!=right and g!=a: seen[op,"FIX TO A WRONG ONE"]+=1; bad.append((seed,op,"FIX WRONG "+cause(c,p,op,old),p,i+1,a,right,g,list(c.log),old))
                for p in CITING_FILES: c.h.must("checkout","-q","--",p)
            c.keep(out,op,seen); c.repair(); c.log.append("SETTLED"); c.commit(c.new("settled "))
            if c.d.random()<.4: c.work("t",1)
        except Skip as e:
            seen["skipped",op,str(e)[:20]]+=1
            for a in (("rebase","--abort"),("merge","--abort")): c.both(*a)
            break
    seen["histories with an operation judged" if done else "histories with none"]+=1; seen["operations judged"]+=done

RANGE=[int(x) for x in os.environ.get("SEEDS","0:6").split(":")]
@pytest.mark.parametrize("part",range(int(os.environ.get("PARTS","2"))))
def test_chain(world,part):
    c=Chain(desk(world)); seen,bad=Counter(),[]
    out=Path(os.environ["OUT"]+f".{part}"); 
    for seed in list(range(*RANGE))[part::int(os.environ.get("PARTS","2"))]:
        try: history(c,seed,seen,bad)
        except AssertionError as e: seen["CRASH"]+=1; bad.append((seed,"CRASH",str(e)[-1500:],list(c.log)))
        out.write_text(json.dumps({"seen":[[str(k),v] for k,v in seen.items()],"bad":bad},indent=0))
