from w import *; import subprocess
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n'
w=world(); bare=w.seeded_remote(CONF,{}); repo=w.clone(bare,'c')
print(w.tessr(repo,'setup','converge').code, w.tessr(repo,'setup','hooks').code)
if w.git(repo,'status','--porcelain'): w.git(repo,'add','-A'); w.git(repo,'commit','-qm','conv')
h='# Merging\n\nA conflict looks like this:\n\n```text\n<<<<<<< HEAD\nport = 80\n=======\n%s\n>>>>>>> feature\n```\n%s\n'
def c(a,b,m): (repo/'merging.md').write_text(h%(a,b)); w.git(repo,'add','-A'); w.git(repo,'commit','-qm',m); print(m, w.tessr(repo,'check').out.strip().splitlines()[0])
c('port = 81','Keep one side.','base'); w.git(repo,'checkout','-qb','side'); c('port = 9090','Keep what each side means.','side'); w.git(repo,'checkout','-q','main'); c('port = 8081','Keep one side, delete the markers.','main')
def g(*a): p=subprocess.run(['git',*a],cwd=repo,env=w.env,capture_output=True,text=True); print('$ git',*a,'->',p.returncode); print(p.stdout+p.stderr)
g('merge','side'); g('add','merging.md'); r=w.tessr(repo,'check','--tree','staged'); print('check staged exit',r.code,r.out,r.err)
g('commit','--no-edit'); g('show','HEAD:merging.md')
r=w.tessr(repo,'check','--tree','HEAD'); print('check HEAD exit',r.code,r.out,r.err)
(repo/'guide.md').write_text('# G\n\n````\n<<<<<<< a\nx\n=======\n```\n<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> side\n```\n>>>>>>> b\n````\n')
w.git(repo,'add','-A'); r=w.tessr(repo,'check'); print('nested shown whole in one fence: exit',r.code,r.out,r.err)
drop(w)
