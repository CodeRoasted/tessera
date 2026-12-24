"""files git left (dump-*.json) through check --tree staged and the commit hook, each file's conflict lines against the independent reading's yes or no; then UTF-16 commits through the hook"""
from w import *; import subprocess,sys
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n'
w=world(); bare=w.seeded_remote(CONF,{}); repo=w.clone(bare,'c'); w.git(repo,'config','core.autocrlf','false')
w.tessr(repo,'setup','converge'); w.tessr(repo,'setup','hooks'); w.git(repo,'add','-A'); w.git(repo,'commit','-q','--no-verify','--allow-empty','-m','c')
exp={}
for s in sys.argv[1:]:
    for i,(t,want,got) in enumerate(json.load(open(f'dump-{s}.json'))): p=f'g/{s}-{i}.md'; exp[p]=(want,got); (repo/'g').mkdir(exist_ok=True); (repo/p).write_bytes(t.encode())
w.git(repo,'add','-A'); r=w.tessr(repo,'check','--tree','staged','--json').json(); f={}
for e in r['errors']:
    if e['code']=='E-CHECK-CONFLICT': p,l,_=e['location'].rsplit(':',2); f.setdefault(p,[]).append(int(l))
bad=[p for p in exp if sorted(f.get(p,[]))!=exp[p][1] or bool(f.get(p))!=exp[p][0]]
print('files',len(exp),'refused',len(f),'against parse or the oracle',len(bad),bad[:3])
p=subprocess.run(['git','commit','-m','x'],cwd=repo,env=w.env,capture_output=True,text=True); o=p.stdout+p.stderr
print('hook exit',p.returncode,'files named',len({l.split(': ')[1].split(':')[0] for l in o.splitlines() if 'error[E-CHECK-CONFLICT]' in l}), o[-200:])
# one by one: 25 files, each its own commit
n=k=0; w.git(repo,'reset','-q')
for p_ in list(exp)[:25]:
    w.git(repo,'add',p_); p=subprocess.run(['git','commit','-m','x','--',p_],cwd=repo,env=w.env,capture_output=True,text=True); n+=1; k+=('E-CHECK-CONFLICT' in p.stdout+p.stderr)==exp[p_][0]; w.git(repo,'reset','-q')
print('one by one',n,'as the oracle',k)
drop(w)
