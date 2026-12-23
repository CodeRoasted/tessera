"""usage: sm.py SEED SECONDS -- section moves over random histories; a moved/replaced truth kept beside, every fix applied."""
import random,time,collections,subprocess
from w import *
seed=int(sys.argv[1]);end=time.time()+float(sys.argv[2]);R=random.Random(seed)
st=collections.Counter()
LAB='''[[registries.%s.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
'''
CONF='''schema = 15

[project]
name = "s"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n}-{title}.md"
[registries.dec.document]
kind = "markdown"
'''+LAB%'dec'
trial=0
while time.time()<end:
    trial+=1; w=world(); log=[]
    if only and trial>only: break
    R=random.Random(seed*1000+trial) if not only else R
    # model: entry -> list of (uid,title,body); uid is the meaning
    uid=0
    def new(t=None):
        global uid; uid+=1; return [uid,t or f'Title {uid} {R.choice("abc")}',f'Body words {uid} '+' '.join(R.choice(['x','y','z']) for _ in range(8))]
    E={1:[new() for _ in range(3)],2:[new() for _ in range(3)]}; P={1:'docs/dec/DEC-1-one.md',2:'docs/dec/DEC-2-two.md'}; T={1:'One',2:'Two'}
    def text(e): return f'# {T[e]}\n\n'+''.join(f'## {i}. {s[1]}\n\n{s[2]}\n\n' for i,s in enumerate(E[e],1))
    snap=lambda:{e:[list(s) for s in E[e]] for e in E}
    cites={} # file -> (entry, uid)
    nc=0
    def cite(repo):
        global nc
        for _ in range(R.randint(1,2)):
            e=R.choice([1,2]); i=R.randrange(len(E[e])); nc+=1; f=f'c{nc}.md'; (repo/f).write_text(f'Cites DEC-{e}.{i+1}.\n'); cites[f]=E[e][i][0]
    nc=0
    try:
        bare=w.seeded_remote(CONF,{P[1]:text(1),P[2]:text(2)}); repo=w.clone(bare,'c')
        w.tessr(repo,'setup','converge'); 
        def com(m,push=True):
            w.git(repo,'add','-A'); w.git(repo,'commit','-q','--allow-empty','-m',m)
            if push: w.git(repo,'push','-q','origin','HEAD:main')
        cite(repo); com('c0')
        # side branches citing the state at their fork
        sides=[]
        def fork():
            b=f's{len(sides)}'; w.git(repo,'checkout','-q','-b',b); cite(repo); com(b,False); w.git(repo,'checkout','-q','main'); sides.append(b); log.append('fork '+b)
        fork()
        replaced=set()
        for step in range(R.randint(1,3)):
            e=R.choice([1,2]); before=snap(); rename=R.random()<.6
            ops=[]
            for _ in range(R.randint(1,3)):
                k=R.randrange(6); i=R.randrange(len(E[e]))
                if k==0: E[e].insert(i,new()); ops.append(f'insert@{i+1}')
                elif k==1: E[e][i][1]+=' longer'; ops.append(f'retitle {i+1}')
                elif k==2: E[e][i][2]+=' edited'; ops.append(f'body {i+1}')
                elif k==3: E[e][i][1]+=' both'; E[e][i][2]+=' too'; ops.append(f'both {i+1}')
                elif k==4:
                    dead=E[e][i][0]; E[e][i]=new(); replaced.add(dead); ops.append(f'replace {i+1}')
                elif k==5: R.shuffle(E[e]); ops.append('shuffle')
            if R.random()<.15:
                a,b=R.randrange(len(E[1])),R.randrange(len(E[2])); E[1][a],E[2][b]=E[2][b],E[1][a]; ops.append(f'exchange 1.{a+1} 2.{b+1}')
            if rename:
                T[e]+=' renamed'
                w.git(repo,'rm','-q',P[e]); P[e]=f'docs/dec/DEC-{e}-r{step}.md'
            for q in (1,2): (repo/P[q]).parent.mkdir(parents=True,exist_ok=True); (repo/P[q]).write_text(text(q))
            log.append((e,'rename' if rename else 'keep',ops))
            if rename:
                r=w.tessr(repo,'relink',f'DEC-{e}',P[e]); st['relink exit %d'%r.code]+=1; log.append(('relink',r.code,(r.out+r.err)[:300] if r.code else ''))
            # the person states each move the truth holds, for sections cited anywhere and refused
            where={s[0]:f'DEC-{q}.{i}' for q in E for i,s in enumerate(E[q],1)}
            was={s[0]:f'DEC-{q}.{i}' for q in before for i,s in enumerate(before[q],1)}
            for u,a in was.items():
                if u in where and (where[u]!=a) and R.random()<.9:
                    r=w.tessr(repo,'fix','renumber',f'{a}={where[u]}'); st['renumber exit %d'%r.code]+=1; log.append(('renumber',a,where[u],r.code,(r.out+r.err)[:400] if r.code else ''))
            if R.random()<.5: w.tessr(repo,'fix'); log.append('fix')
            com('step'); w.tessr(repo,'sync'); com('sync')
            if R.random()<.5: fork()
        for b in sides:
            how=R.choice(['merge','squash'])
            if how=='merge': p=subprocess.run(['git','merge','-q','--no-verify','-m','m',b],cwd=repo,env=w.env,capture_output=True)
            else:
                p=subprocess.run(['git','merge','-q','--squash',b],cwd=repo,env=w.env,capture_output=True)
                if not p.returncode: 
                    r=w.tessr(repo,'check','--json')  # squash: the lines are uncommitted
                    # a squash re-affirms: its lines mean what stands now
                    for f in w.git(repo,'diff','--cached','--name-only').splitlines():
                        a=(repo/f).read_text().split()[1].rstrip('.') if f.startswith('c') else None
                        if a:
                            q,i=a[4:].split('.'); q,i=int(q),int(i); cites[f]=E[q][i-1][0] if i<=len(E[q]) else None
                    com('squash')
            if p.returncode: st['merge conflict']+=1; raise StopIteration
            log.append(how+' '+b)
        cold(w,repo)
        r=w.tessr(repo,'check','--json'); es=errs(r); cold(w,repo)
        where={s[0]:f'DEC-{q}.{i}' for q in E for i,s in enumerate(E[q],1)}
        st['histories']+=1
        if trial<3: 0
        if any(c in('E-ENTRY-UNBOUND','E-MOVES-LINE','REFUSED') for c,_,_,_ in es): st['discarded: entry unbound']+=1; print('UNBOUND',es,log); raise StopIteration
        for code,loc,exp,rw in es:
            f=loc.split(':')[0]; st[code]+=1
            u=cites.get(f)
            if code=='E-CITE-STALE':
                w2=where.get(u)
                bad=(w2 is None and exp) or (w2 and exp!=w2)
                if bad: st['STALE WRONG']+=1; print('STALE WRONG',seed,trial,loc,(repo/f).read_text(),'expected',exp,'truth',w2,'uid',u,'\n',log,'\n',(repo/'.tessera/moves').read_text())
            elif code not in('E-CITE-IDENTITY','E-CITE-DROPPED','E-CITE-SECTION'): st['OTHER']+=1; print('OTHER',seed,trial,code,loc,exp,log)
            elif code=='E-CITE-IDENTITY' and u in where: st['identity though it still stands']+=1
        bad={l.split(':')[0] for _,l,_,_ in es}
        for f,u in cites.items():
            if f in bad or not (repo/f).exists(): continue
            a=(repo/f).read_text().split()[1].rstrip('.'); 
            if u is not None and where.get(u)!=a: st['GREEN BUT OTHER SECTION']+=1; print('GREEN OTHER',seed,trial,f,a,'truth',where.get(u),u,log)
            else: st['green right']+=1
        if any(c=='E-CITE-STALE' for c,_,_,_ in es):
            stale={l.split(':')[0]:x for c,l,x,_ in es if c=='E-CITE-STALE'}
            w.tessr(repo,'fix'); com('fixed'); cold(w,repo); a2=errs(w.tessr(repo,'check','--tree','HEAD','--json'))
            for f in stale:
                if any(l.startswith(f+':') for _,l,_,_ in a2): st['STALE STILL RED AFTER FIX']+=1; print('STILL',seed,trial,f,a2,log)
                else: st['stale fixed green']+=1
    except StopIteration: pass
    except AssertionError as x: st['harness']+=1; print('HARNESS',seed,trial,str(x)[:300],log)
    finally: drop(w)
print(seed,trial,dict(st))
