"""This project's own history as a Scope: a last commit renumbers every section of every directory Registry's documents, with its line."""
import re, collections, json, time, os
from pathlib import Path
from support import foreign_history as fh
from support.foreign_history import *
from support.world import run_bounded
from tessr.documents.forms import node_table
from tessr.citations import identity
from tessr.config import config
from tessr.foundation.gitio import Git
SRC="/tmp/claude-0/s/575538055764/scratchpad/wt-j3-rule"; BASE="b29b85ad"
OUT=Path("/tmp/claude-0/s/575538055764/scratchpad/j3-rule/self.json")
def test_self(world):
    sc=begun(world)
    bare=world.root/"self.git"; g=lambda *a,cwd=bare: world.git(cwd,*a)
    world.git(world.root,"init","-q","--bare","-b","main",str(bare))
    keys="acceptance adr cases examples kb-guide lexicon rulings user-guide user-guide-depth".split()
    import subprocess as sp; base=sp.run(["git","-C",SRC,"rev-parse",BASE],capture_output=True,text=True).stdout.strip()
    g("config","uploadpack.allowAnySHA1InWant","true"); g("-c","protocol.file.allow=always","fetch","-q","--no-tags","--upload-pack","git -c uploadpack.allowAnySHA1InWant=true upload-pack",SRC,f"{base}:refs/heads/main",*(f"refs/tessera/fetched/origin/{k}:refs/tessera/alloc/{k}" for k in keys))
    text=(sc.priv/CONFIGURATION).read_text(); old=re.search(r'\[scopes.pub\]\nurl = "([^"]+)"',text).group(1)
    write_lf(sc.priv/CONFIGURATION,text.replace(old,bare.as_posix())); world.commit_all(sc.priv,"url"); world.git(sc.priv,"push","-q","origin","main")
    write_lf(sc.priv/CITING,"none\n"); ok(world.tessr(sc.priv,"system","fetch"),"fetch 1")
    wt=world.root/"self"; world.git(world.root,"clone","-q",str(bare),str(wt)); world.git(wt,"config","core.hooksPath",os.devnull)
    git=Git(wt); state=config.validate_worktree(git)
    lines=[];cites=[]
    for key in ("adr","cases","examples","kb-guide","user-guide","user-guide-depth"):
        reg=state.registries[key]
        for p in sorted((wt/reg.path).glob("*.md")):
            m=reg.template.number(p.name) if hasattr(reg.template,"number") else None
            data=p.read_bytes()
            head=re.match(rb"# ([A-Z]+-\d+)",data)
            n=head.group(1).decode() if head else None
            if n is None:
                m=re.match(r"(?:ADR-)?(\d+)",p.name); n=f"{reg.prefix}-{int(m.group(1))}" if m else None
            if n is None: print("skipped",p.name); continue
            nodes=node_table(data,n,reg.form,reg.slugs).nodes
            facts={f.address:f for f in identity.node_facts(git,data,n,reg)}
            cuts=[]
            for node in nodes:
                if "." not in node.address: continue
                mm=re.compile(rb"#{2,6} (\d+)").match(data,node.start)
                if not mm: continue
                first=node.address[len(n)+1:].split(".")
                new=f"{n}."+".".join([str(int(first[0])+900),*first[1:]]) if first[0].isdigit() else None
                if new is None: continue
                cuts.append(mm.span(1)); f=facts[node.address]
                if "\t" in f.title: continue
                lines.append(f"section\t{node.address}\t{f.title}\t{new}\t{f.title}\t{f.body}\n"); cites.append(node.address)
            for a,b in sorted(cuts,reverse=True): data=data[:a]+str(int(data[a:b])+900).encode()+data[b:]
            p.write_bytes(data)
    mv=wt/MOVES; write_lf(mv,mv.read_text()+"".join(lines)); world.commit_all(wt,"renumber all"); world.git(wt,"push","-q","origin","main")
    step=150; files=[]
    for n in range(0,len(cites),step):
        f=f"docs/notes{n//step:02}.md"; files.append(f); write_lf(sc.priv/f,"".join(f"See pub::{a}.\n\n" for a in cites[n:n+step]))
    world.commit_all(sc.priv,"cites")
    ok(world.tessr(sc.priv,"system","fetch"),"fetch 2")
    errs=world.tessr(sc.priv,"check","--json").json()["errors"]; off=[e for e in errs if e["code"]=="E-CITE-STALE"]
    codes=collections.Counter(e['code'] for e in errs); print("RESULT cited",len(cites),"check",codes, "commits", world.git(bare,"rev-list","--count","main"))
    un=[]; total=0; times=[]
    for f in files:
        t=time.time(); r=world.tessr(sc.priv,"fix","--json",f); times.append(round(time.time()-t,1)); j=r.json()
        if "unproved" not in j: print("RESULT",f,times[-1],json.dumps(j)[:600]); continue
        un+=j["unproved"]; total+=j["fix_plan"]["planned"]
    why=collections.Counter(re.sub(r".*?, and (.*), in scope.*",r"\1",u["message"],flags=re.S)[:40] for u in un)
    print(f"RESULT {len(off)} offered, {total} rewritten, {len(un)} unproved, runs {times} s",why)
    OUT.write_text(json.dumps([(u["found"],u["message"]) for u in un],indent=1))
    for f in files:
        i=files.index(f); write_lf(sc.priv/f,"".join(f"See pub::{a}.\n\n" for a in cites[i*step:(i+1)*step]))
    t=time.time(); r=world.tessr(sc.priv,"fix","--json"); print(f"RESULT whole {time.time()-t:.1f} s exit {r.code}", r.out[:700], r.err[:700])
