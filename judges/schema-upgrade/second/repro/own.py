from sh import *
which=sys.argv[1]; B=sys.argv[2]
def lines(): return [l.strip()[:420] for l in r.o.splitlines() if 'error[' in l or 'next:' in l]
def do(c,q=0): r(c,q=2); print(f'[{r.b}] $ {c} -> {r.rc}'); [print('     ',l) for l in lines()]
r=R('c2o-'+which+B,reg('spec','SPEC','docs/spec')+num('spec'),{'README.md':'# x\n','docs/note/NOTE-1.md':'# NOTE-1 — One\n\nThe first document speaks of retries and clients.\n'})
r('tessr mint spec One',q=1); r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Errors\n\nEvery failed call is retried twice by the client.\n'); r.w('README.md','# x\n\nAs SPEC-1.1 says.\n'); r.save('cite'); w=r('git rev-parse HEAD',q=1).strip()
if which=='baseline': r.w(C,r.r(C)+f'\n[identity]\nbaseline = "{w}"\n'); r.save('baseline')
if which=='own15': r.b=B; (r.bump() if B=='new' else None); r.save('bump') if B=='new' else None
r('git rm -q docs/note/NOTE-1.md',q=1); r.w('docs/note/NOTE-2.md','# NOTE-2 — Two\n\nT.\n'); 
if which=='own15': r.w('docs/note/loose.md','# Loose\n\nT.\n'); r.w(C,r.r(C)+reg('note','NOTE','docs/note'))
r.save('gone',nv=1)
r.w('docs/note/NOTE-1.md','# NOTE-1 — Palette\n\nAnother document, on colours, orange and blue shades entirely.\n'); r.save('again',nv=1)
if which=='own15': r('git rm -q docs/note/loose.md',q=1); r.save('loose gone',nv=1)
if which=='identity': r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Colours\n\nThe palette holds blue, green and an unusual orange.\n'); r.save('rw',nv=1)
if which!='own15': r.b='new'; r.bump(); do('git add -A; git commit -qm bump; git push -q origin HEAD:main'); r.w(C,r.r(C)+reg('note','NOTE','docs/note')); do('git add -A; git commit -qm declare')
else: do('tessr check --tree default')
conf=r.r(C)
for i in range(6):
    m=None if 'identity] baseline = ' in r.o else re.search(r'tessr setup horizon (\w{40})',r.o)
    if not m:
        if 'identity] baseline = ' in r.o:
            s=re.search(r'baseline = (\w{40})',r.o)[1]; r('git checkout -q HEAD -- .tessera',q=2); r.w(C,re.sub(r'baseline = "\w+"',f'baseline = "{s}"',r.r(C))); do('git add -A; git commit -qm baseline; git push -q origin HEAD:main'); r.o=f'tessr setup horizon {s}'; continue
        break
    if which!='own15': r('git checkout -q HEAD -- .tessera',q=2)
    do(m[0])
    if r.rc==0: do('git add -A; git commit -qm horizon'); 
    if r.rc==0: r('git push -q origin HEAD:main',q=2); break
if which=='identity':
    r('git checkout -q HEAD -- .',q=2); do('tessr fix confirm SPEC-1.1'); do('git add -A; git commit -qm confirm; git push -q origin HEAD:main'); s=r('git rev-parse HEAD',q=1).strip(); do('tessr setup horizon '+s); do('git add -A; git commit -qm horizon; git push -q origin HEAD:main')
if which!='own15': r.w(C,r.r(C)+reg('note','NOTE','docs/note')); do('git add -A; git commit -qm declare; git push -q origin HEAD:main'); do('tessr setup converge')
do('tessr check --tree default'); do('tessr setup converge'); r.stop()
