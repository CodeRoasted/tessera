from sh import *
ROW='\n[registries.note.rows]\non = "heading"\nlevel = 2\n'
N=reg('note','NOTE','docs/note.md','file')+ROW
r=R('floorf',reg('spec','SPEC','docs/spec')+N,{'README.md':'# x\n','docs/note.md':'# Notes\n\n## NOTE-1 — A\n\nT.\n\n## NOTE-2 — B\n\nT.\n'}); base=r.r(C)
r.w(C,base.replace(N,'')); r('git rm -q docs/note.md',q=1); r.save('undeclare',nv=1); o=r('tessr ledger purge note --plan')
d=re.search(r'digest (\w+)',o)[1]; r(f'tessr ledger purge note --confirm note --digest {d}')
r.w(C,base); r.w('docs/note.md','# Notes\n\n## NOTE-2 — B\n\nT.\n'); r.save('again',nv=1); r('tessr check --tree default')
r.b='new'; r.bump(); r('git add -A; git commit -qm bump'); r.w('docs/note.md','# Notes\n\n## B\n\nT.\n'); r('git add -A; git commit -qm bump'); r.w('docs/note.md','# Notes\n'); r('git add -A; git commit -qm bump; git push -q origin HEAD:main'); r('tessr check --tree default')
r.w('docs/note.md','# Notes\n\n## B\n\nT.\n'); r('tessr setup converge && tessr adopt docs/note.md --plan'); r('tessr adopt docs/note.md'); r('git add -A; git commit -qm after'); r.stop()
