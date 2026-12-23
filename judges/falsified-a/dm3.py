"""Directed section moves: each history run with the Entry's file kept and with it moved at each step; the side branch's citations judged, then fixed."""
from w import *; import subprocess
LAB='[[registries.dec.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n[registries.dec.document]\nkind = "markdown"\n'+LAB
Z={k:(t,b) for k,t,b in (('f','First','Text one aaa.'),('s','Second','Text two bbb.'),('t','Third','Text three ccc.'),('s1','Second longer','Text two edited once.'),('s2','Second longest','Text two edited twice, more.'),('n','Fresh','Brand new words.'),('m','Newer','Other brand new.'),('f1','First again','Text one changed.'),('x','Two A','Words of entry two.'),('x1','Two A moved','Words of entry two, moved.'),('dup','Second longer','A wholly other body.'))}
def doc(title,secs): return f'# {title}\n\n'+''.join(f'## {i}. {Z[k][0]}\n\n{Z[k][1]}\n\n' for i,k in enumerate(secs,1))
# scenario: start sections of DEC-1, DEC-2; steps [(sections1, sections2, [renumber pairs])]; what side's citations expect: {address: truth}
SC={
'one move':(['f','s'],['x'],[(['f1','n','s1'],['x'],['DEC-1.2=DEC-1.3'])],{'DEC-1.2':'DEC-1.3'}),
'line, then the file moves with nothing else said':(['f','s'],['x'],[(['f','n','s1'],['x'],['DEC-1.2=DEC-1.3']),(['f1','m','s1'],['x'],[])],{'DEC-1.2':'DEC-1.3'}),
'two moves, chained':(['f','s'],['x'],[(['f1','n','s1'],['x'],['DEC-1.2=DEC-1.3']),(['f1','n','m','s2'],['x'],['DEC-1.3=DEC-1.4'])],{'DEC-1.2':'DEC-1.4'}),
'there and back':(['f','s'],['x'],[(['f1','n','s1'],['x'],['DEC-1.2=DEC-1.3']),(['f1','s2','n'],['x'],['DEC-1.3=DEC-1.2'])],{'DEC-1.2':'green'}),
'replaced, nothing said':(['f','s'],['x'],[(['f1','n'],['x'],[])],{'DEC-1.2':'IDENTITY'}),
'neighbour moved onto the replaced one':(['f','s'],['x'],[(['n','f1'],['x'],['DEC-1.1=DEC-1.2'])],{'DEC-1.2':'IDENTITY','DEC-1.1':'DEC-1.2'}),
'exchange between two entries':(['f','s'],['f','x'],[(['f1','x1'],['f1','s1'],['DEC-1.2=DEC-2.2','DEC-2.2=DEC-1.2'])],{'DEC-1.2':'DEC-2.2','DEC-2.2':'DEC-1.2'}),
'dropped':(['f','s'],['x'],[(['f1','n'],['x'],['DEC-1.2=-'])],{'DEC-1.2':'DROPPED'}),
'to the entry itself':(['f','s'],['x'],[(['f1','n'],['x'],['DEC-1.2=DEC-1'])],{'DEC-1.2':'DEC-1'}),
'moved, then what it became is replaced':(['f','s'],['x'],[(['f1','n','s1'],['x'],['DEC-1.2=DEC-1.3']),(['f1','n','m'],['x'],[])],{'DEC-1.2':'IDENTITY'}),
'moved, then swapped by an exact move':(['f','s'],['x'],[(['f1','n','s1'],['x'],['DEC-1.2=DEC-1.3']),(['f1','s1','n'],['x'],[])],{'DEC-1.2':'green'}),
}
import sys
only=sys.argv[1:]
for name,(a,b,steps,want) in SC.items():
    if only and not any(o in name for o in only): continue
    for moves in [(),(0,)]:
      for how in ('merge',):
        w=world()
        try:
            P={1:'docs/dec/DEC-1-one.md',2:'docs/dec/DEC-2-two.md'}
            bare=w.seeded_remote(CONF,{P[1]:doc('One',a),P[2]:doc('Two',b),'main.md':''.join(f'Main {k}.\n' for k in want)}); repo=w.clone(bare,'c'); w.tessr(repo,'setup','converge')
            def com(m,push=True):
                w.git(repo,'add','-A'); w.git(repo,'commit','-q','--allow-empty','-m',m)
                if push: w.git(repo,'push','-q','origin','HEAD:main')
            com('conv')
            w.git(repo,'checkout','-q','-b','side'); (repo/'side.md').write_text(''.join(f'Side {k}.\n\n' for k in want)); com('side',False); w.git(repo,'checkout','-q','main')
            notes=[]
            for i,(x,y,ren) in enumerate(steps):
                if i in moves:
                    w.git(repo,'rm','-q',P[1]); P[1]=f'docs/dec/DEC-1-re{i}.md'
                (repo/'docs/dec').mkdir(parents=True,exist_ok=True)
                (repo/P[1]).write_text(doc(f'One v{i}' ,x)); (repo/P[2]).write_text(doc('Two',y))
                if i in moves: r=w.tessr(repo,'relink','DEC-1',P[1]); notes.append(r.code) if r.code else None
                for p in ren:
                    r=w.tessr(repo,'fix','renumber',p); 
                    if 'section\t'+p.split('=')[0] not in (repo/'.tessera/moves').read_text() if (repo/'.tessera/moves').exists() else True: notes.append((p,r.code,(r.out+r.err)[:300]))
                w.tessr(repo,'fix'); com(f'step{i}')
                w.tessr(repo,'sync'); com(f'sync{i}')
            if how=='merge': w.git(repo,'merge','-q','--no-verify','-m','m','side')
            else: w.git(repo,'checkout','-q','side'); w.git(repo,'merge','-q','--no-verify','-m','m','main')
            cold(w,repo); r=w.tessr(repo,'check','--json'); es={e[1]:e for e in errs(r)}
            got={}
            for n,k in enumerate(want):
                e=es.get(f'side.md:{2*n+1}:6'); got[k]='green' if e is None else e[2] if e[0]=='E-CITE-STALE' else e[0].replace('E-CITE-','')
            f=''
            if any(e[0]=='E-CITE-STALE' for e in es.values()):
                r1=w.tessr(repo,'fix'); print('worktree check after fix',errs(w.tessr(repo,'check','--json'))); com('fix',False); cold(w,repo); w.tessr(repo,'fix'); f='after two fixes: '+str([(e[0],e[1]) for e in errs(w.tessr(repo,'check','--json')) if e[1].startswith('side')]) + (repo/'side.md').read_text().replace('\n',' ')
            print('ok  ' if got==want else 'FAIL',name,'| file moved at',moves,how,'|',got,'want',want,f, 'NOTES',notes if notes else ''); 
            print(w.git(repo,'blame','side.md'),errs(w.tessr(repo,'check','--json')))
            if got!=want: print('    ',[ (e['location'],e['message']) for e in r.json()['errors'] if e['location'].startswith('side')] if 1 else '', (repo/'.tessera/moves').read_text() if (repo/'.tessera/moves').exists() else 'no moves')
        except AssertionError as x: print('HARNESS',name,moves,str(x)[:400])
        finally: drop(w); sys.stdout.flush()
