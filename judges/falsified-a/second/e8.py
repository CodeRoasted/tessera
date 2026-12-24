"""AC-draft-afeeb4-3's cases through the command line, three trees and the hook, with citations before, inside and after"""
from w import *; import subprocess,os
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n'
O,I,X='<<<<<<< HEAD\n','=======\n','>>>>>>> side\n'
A={ # body, refused line or None, is the prose after outside code
'fence each':(O+'```js\nIn DEC-71.\n'+I+'```ts\n'+X+'x DEC-72\n```\n',5,1),'fence one':(O+'```js\nx\n'+I+'Text DEC-71.\n'+X,5,0),
'indented':(O+'\n    ours\n\n'+I+'\n    theirs\n\n'+X,5,1),'comment':(O+'<!-- ours\n'+I+'<!-- theirs\n'+X+'-->\n',5,1),
'closes on each':('```js\nx\n'+O+'```\n'+I+'```\n\nMore DEC-71.\n'+X,7,0),
'closes one, opens another':('```js\nx\n'+O+'```\nA DEC-71.\n~~~\n'+I+'y\n'+X+'~~~\n',7,None),
'shown on one side':(O+'```\n<<<<<<< a\nx\n=======\ny\n>>>>>>> b\n```\n'+I+'Text DEC-71.\n'+X,5,1),
'text fence':('```\n'+O+'a\n'+I+'b\n'+X+'```\n',None,1),'text fence to the end':('```\n'+O+'a\n'+I+'b\n'+X,None,0),'text pre':('<pre>\n'+O+'a\n'+I+'b\n'+X+'</pre>\n',None,1),'text comment':('<!--\n'+O+'a\n'+I+'b\n'+X+'-->\n',None,1),
'shown then real':('```\n'+O+'a\n'+I+'b\n'+X+'```\n\n'+O+'a DEC-71\n'+I+'b\n'+X,13,1),
'two and one':('```\n'+O+I+'```\n\n```\n'+X+'```\n',6,1),'three blocks':('```\n'+O+'```\n\n```\n'+I+'```\n\n```\n'+X+'```\n',6,1),'by a space':('```\n '+O+' '+I+'```\n\n```\n '+X+'```\n',None,1)}
w=world(); bare=w.seeded_remote(CONF,{'docs/dec/DEC-1.md':'# One\n'}); repo=w.clone(bare,'c'); w.tessr(repo,'setup','converge'); w.tessr(repo,'setup','hooks'); w.git(repo,'add','-A'); w.git(repo,'commit','-q','--no-verify','--allow-empty','-m','c')
fails=0
names={}
for eol in ('\n','\r\n'):
    for n,(b,line,after) in A.items():
        f=n.replace(' ','_').replace(',','')+('_crlf' if eol!='\n' else '')+'.md'; names[f]=(line,after,b)
        (repo/f).write_bytes(('# T\n\nBefore DEC-70.\n\n'+b+'\nAfter DEC-79.\n').replace('\n',eol).encode())
fm='front.md'; names[fm]=(2,1,None); (repo/fm).write_text('---\n'+O+'title: a\n'+I+'title: b\n'+X+'---\n\nBefore DEC-70.\n\nAfter DEC-79.\n')
w.git(repo,'config','core.autocrlf','false'); w.git(repo,'add','-A')
def judge(*a):
    global fails
    r=w.tessr(repo,'check',*a,'--json'); by={}
    for e in r.json()['errors']:
        p,l,_=e['location'].rsplit(':',2); by.setdefault(p,[]).append((e['code'],int(l),e['next'],e.get('found') if e['code']=='E-CHECK-CONFLICT' else e['found']))
    for f,(line,after,b) in names.items():
        es=by.get(f,[]); c=[l for k,l,_,_ in es if k=='E-CHECK-CONFLICT']; other=[k for k,*_ in es if k not in('E-CHECK-CONFLICT','E-CITE-UNKNOWN')]
        cited={x[3] for x in es if x[0]=='E-CITE-UNKNOWN'}; bad=[]
        if c!=([line] if line else []): bad.append(('conflict',c,line))
        if other: bad.append(other)
        t=str(es)
        if 'DEC-70' not in t: bad.append('before not judged')
        if after is not None and ('DEC-79' in t)!=bool(after): bad.append(('after',after))
        for k,l,nx,_ in es:
            if k=='E-CHECK-CONFLICT' and not nx.endswith('then stage the file: git add '+f): bad.append(nx)
            if k=='E-CHECK-CONFLICT' and nx.startswith('if the markers')!=(f.split('_crlf')[0].replace('.md','') in ('fence_each','fence_one','closes_on_each','closes_one_opens_another','two_and_one','three_blocks')): bad.append(nx[:60])
        if bad: fails+=1; print('FAIL',a,f,bad)
judge('--tree','worktree'); judge('--tree','staged')
p=subprocess.run(['git','commit','-m','x'],cwd=repo,env=w.env,capture_output=True,text=True); print('hook',p.returncode,(p.stdout+p.stderr).count('E-CHECK-CONFLICT'))
w.git(repo,'commit','-q','--no-verify','-m','x'); judge('--tree','HEAD'); print('files',len(names),'trees 3 fails',fails)
drop(w)
