import random, sys, pytest, collections, os
sys.path.insert(0,"/tmp/claude-0/s/575538055764/scratchpad/judge-rule")
from oracle import proved
from citations.test_judge_rule import *
from support import foreign_rule as rule
from typing import NamedTuple
class H(NamedTuple):
    parents: object; held: list; lines: list
TT,BB=("One","Two"),("aa bb.","cc dd.","")
def gen(rng,parents,dups):
    def s(n): return S(n,rng.choice(TT),rng.choice(BB))
    held=[(s(2),)]
    for own in parents[1:-1]:
        base=held[rng.choice(own)]; r=rng.random()
        if r<.3: v=base
        elif r<.38: v=rng.choice(held)
        else:
            d={x.number:x for x in base}
            for n in (2,3,4):
                q=rng.random()
                if q<.25: d[n]=s(n)
                elif q<.33: d.pop(n,None)
            if rng.random()<.2 and 3 in d: d[2]=d.pop(3)._replace(number=2)
            v=tuple(d[n] for n in sorted(d)) or base
            if dups and rng.random()<.3: v=(*v,s(3),s(3))[-6:]
            elif rng.random()<.03: v=(*v,s(2))
        held.append(v)
    last=held[parents[-1][0]]; h=[x for x in last if x.number==2] or [s(2)]
    lines=[]; keys={}
    def add(sec,to,title,rec):
        k=(sec.title,sec.body)
        if any(l.section[1:]==sec[1:] for l in lines): return
        lines.append(rule.Line(sec,to,title,rec))
    add(h[0],7,h[0].title,rng.random()<.8)
    for _ in range(rng.choice((0,0,1,2))):
        x=s(2)
        if rng.random()<.6: add(x,None,[t for t in TT if t!=x.title][0],True)
        else: add(x,7,x.title,True) if x.title==h[0].title else None
    held.append((h[0]._replace(number=7),*(x for x in last if x.number!=2)))
    return H(parents,held,lines)
def mine(h):
    docs=[]
    for v in h.held:
        d=collections.defaultdict(list)
        for x in v: d[x.number].append((x.title,x.words))
        docs.append(dict(d))
    # same bytes: order matters, kept by sorting in gen
    return proved(2,docs,h.parents,[('section',l.to,l.section.title,l.section.words if l.recorded else None) if l.to else ('confirm',l.section.title,l.title,l.section.words) for l in h.lines])
@pytest.mark.parametrize("dups",[False,True])
@pytest.mark.parametrize("seed",[21,22,23])
def test_random(world,seed,dups):
    rng=random.Random(seed); parents=rule.graph(rng,8)
    hs={n:gen(rng,parents,dups) for n in range(3,403)}
    sc=fh.many(world,parents,{f"@-{n}":h for n,h in hs.items()})
    errs=world.tessr(sc.priv,"check","--json").json()["errors"]
    off={e["found"] for e in errs if e["code"]=="E-CITE-STALE"}
    world.tessr(sc.priv,"fix"); after=fh.notes_of(sc)
    P=lambda n: f"pub::{spelled('@')}-{n}.2"
    wrote={n for n in hs if P(n)+"." not in after}; exp={n for n in hs if P(n) in off and mine(hs[n])}
    print(f"RESULT seed {seed} dups {dups}: {len(off)} offered, {len(exp)} proved by oracle, {len(wrote)} written, wrong {len(wrote-exp)}, lost {len(exp-wrote)}")
    for n in sorted(wrote^exp)[:3]: print(n, n in wrote, hs[n].lines, *enumerate(zip(parents,hs[n].held)),sep="\n   ")
    assert wrote==exp

def psync(world,pub):
    world.git(pub,"push","-q","origin","main"); ok(world.tessr(pub,"sync"),"sync")
    if world.git(pub,"status","--porcelain"): world.commit_all(pub,"s")
@pytest.mark.parametrize("stranger",[False,True])
def test_book_prefix(world, stranger):
    steps=[*([Step(files=book(row(FIRST),BESIDE)),Step(files=MINE)] if stranger else []), configures(tome, files=TR(SECOND)), psync,
           Step(files=TR(SECOND._replace(number=3)), lines=[goes(SECOND,3,entry="TOME-1")])]
    sc=followed(world, steps, "TOME-1.2")
    print("ENTRIES",world.ledger_file(sc.pub_remote,"refs/tessera/alloc/book","entries"), world.ledger_file(sc.pub_remote,"refs/tessera/alloc/book","prefixes"))
    judged(world, sc, several("First","Second",at="TOME-1.2") if stranger else None,"TOME-1.2","TOME-1.3")
@pytest.mark.parametrize("stranger",[False,True])
def test_book_prefix_key_kept_by_moves(world, stranger):
    """the key changes and the prefix after: first a stranger under book-1, then Motor."""
    r=[Step(files=book(row(FIRST),BESIDE)),Step(files=MINE)] if stranger else []
    steps=[*r,*RENAMED,psync,configures(tome,files={BOOK_FILE:"# Book\n\n"+row(SECOND,entry="Motor")+row(S(2,"Another"),entry="TOME-2 — Beside")}),psync,
      Step(files={BOOK_FILE:"# Book\n\n"+row(SECOND._replace(number=3),entry="Motor")+row(S(2,"Another"),entry="TOME-2 — Beside")},lines=[goes(SECOND,3,entry="TOME-1")])]
    sc=followed(world, steps, "TOME-1.2")
    judged(world, sc, several("First","Second",at="TOME-1.2") if stranger else None,"TOME-1.2","TOME-1.3")

def side_move(second_parent, stranger):
    """An exact move seen only against one parent: a branch moves the document; the stranger stood at the moved path."""
    b=place("b"); c=place("c")
    def act(world,pub):
        g=lambda *a: world.git(pub,*a)
        g("switch","-q","-c","side")
        land(world,pub,Step(files={ENGINE_FILE:None,b:document(SECOND)}),"to b")
        if stranger:
            land(world,pub,Step(files={b:document(FIRST)}),"stranger"); land(world,pub,Step(files={b:document(SECOND)}),"back")
        g("switch","-q","main"); land(world,pub,Step(files={"docs/z.md":"z\n"}),"beside")
        land(world,pub,Step(lines=[f"relink\t@-1\t{c}\n"]),"line")
        # the merge puts it at c: exact against main (a->c) and against side (b->c)
        g("merge","-q","--no-ff","--no-commit","-s","ours","side")
        land(world,pub,Step(files={ENGINE_FILE:None,c:document(SECOND)}),"merge")
        assert len(g("rev-parse","HEAD^@").split())==2
        land(world,pub,Step(files={c:document(SECOND._replace(number=3))},lines=[goes(SECOND,3)]),"mv")
    return act
@pytest.mark.parametrize("stranger",[False,True])
def test_exact_move_against_the_second_parent(world,stranger):
    judged(world,followed(world,[side_move(True,stranger)]),several("First","Second") if stranger else None)

def test_an_old_path_given_to_another_entry(world):
    """@-1 moved to b/ with its line; another Entry's document then stands at the path it left."""
    b=place("b")
    def other(world,pub):
        (pub/spelled(ENGINE_FILE)).write_text("# Aside\n\n## 2. Alien\n\nNot @-1.\n"); world.commit_all(pub,"other")
    sc=followed(world,[relinks(ENGINE_FILE,b,SECOND,FOURTH),synced,other,Step(files={b:document(SECOND._replace(number=3),FOURTH)},lines=[goes(SECOND,3)])])
    r=world.tessr(sc.priv,"fix"); print("RESULT reuse",r.out,r.err)

@pytest.mark.parametrize("stranger",[False,True])
def test_default_form(world,stranger):
    nod=lambda t: t.replace(t[t.index(DOCUMENT):t.index("[registries.book]")],"")
    def e(*x): return "# @-1 — Engine\n"+"".join(f"\n## {t}\n\n{b}\n" for t,b in x)
    s2=S(2,"2. Second","The second section.")
    steps=[configures(nod,files={ENGINE_FILE:None}),Step(files={ENGINE_FILE:e(("Second","S."))}),
      *([Step(files={ENGINE_FILE:e(("SECOND","Alien."))}),Step(files={ENGINE_FILE:e(("Second","S."))})] if stranger else []),
      Step(files={ENGINE_FILE:e(("Deux","S."))},lines=[line("@-1.second","Second",body("S."),"@-1.deux","Deux")])]
    sc=followed(world,steps,"@-1.second")
    judged(world,sc,several("SECOND","Second",at="@-1.second") if stranger else None,"@-1.second","@-1.deux")
