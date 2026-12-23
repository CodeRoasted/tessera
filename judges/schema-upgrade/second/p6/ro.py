"""python3 reused.py <case>: follow E-HISTORY-NUMBER's printed line beside the bump to a converged registry."""
from sh import *
which,remote=sys.argv[1],len(sys.argv)<3
def do(c,q=0):
    r(c,q=2); print(f'[{r.b}] $ {c} -> {r.rc}'); [print('     ',l.strip()[:20000] if 'next' in l else l.strip()[-330:]) for l in r.o.splitlines() if 'error[' in l or 'next:' in l or 'history:' in l or 'adopted' in l or 'notice' in l]
r=R('ro-'+which+str(int(remote)),reg('spec','SPEC','docs/spec'),{'README.md':'# x\n'},remote=remote)
T1=['The first document speaks of retries and clients.','Another one, on colours, orange and blue shades entirely.','A third about ships, sails and the northern sea routes.']
def put(n,i): r.w(f'docs/note/NOTE-{n}.md',f'# NOTE-{n} — Doc {n}{i}\n\n{T1[i]} Number {n}.\n'); r.save(f'put {n} {i}',nv=1)
def rm(n): r(f'git rm -q docs/note/NOTE-{n}.md',q=1); r.save(f'rm {n}',nv=1)
r.w('docs/note/NOTE-5.md','# NOTE-5 — Five\n\nT.\n'); r.save('five',nv=1)
if which=='thrice': put(1,0); rm(1); put(1,1); rm(1); put(1,2)
if which=='two': put(1,0); rm(1); put(1,1); put(2,0); rm(2); put(2,1)
if which=='many': [ (put(n,0),rm(n),put(n,1)) for n in range(1,5)]
if which=='gone': put(1,0); rm(1); put(1,1); rm(1)
if which=='loose': put(1,0); rm(1); put(1,1); r.w('docs/note/loose.md','# L\n\nT.\n'); r.save('l',nv=1)
if which=='cited': put(1,0); r.w('README.md','# x\n\nAs NOTE-1 says.\n'); r.save('c',nv=1); rm(1); put(1,1)
r.w(C,r.r(C)+reg('note','NOTE','docs/note')); r.save('declare',nv=1); do('tessr check --tree default')
d=re.search(r'horizon (\w{40})',r.o)[1]; r.w(C,r.r(C)+f'\n[registries.note.reused]\n1 = "{d}"\n'); do('git add -A; git commit -qm key; git push -q origin HEAD:main'); do('tessr check --tree default'); do('tessr setup converge'); do('tessr check --tree default')
