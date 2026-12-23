"""A purged registry declared again, never converged, a file at or below the floor, then the bump."""
from sh import *
r=R('floor',reg('spec','SPEC','docs/spec')+reg('note','NOTE','docs/note'),{'README.md':'# x\n'}); base=r.r(C)
for t in 'One Two Three'.split(): r(f'tessr mint note {t}',q=1)
r.save('n'); keep={p:r.r(p) for p in r('git ls-files docs/note',q=1).split()}
r(f'tessr ledger purge note --plan')
r.w(C,base.replace(reg('note','NOTE','docs/note'),'')); r('git rm -rq docs/note',q=1); r.save('undeclare',nv=1); o=r('tessr ledger purge note --plan')
d=re.search(r'digest (\w+)',o)[1]; r(f'tessr ledger purge note --confirm note --digest {d}')
r.w(C,base); p='docs/note/NOTE-2.md'; r.w(p,'# NOTE-2 — Two\n\nT.\n'); r.save('again',nv=1); r('tessr check --tree default')
r.b='new'; r.bump(); 
r('git add -A; git commit -qm bump')
print('clone fresh'); r(f'rm -rf ../fl2; git clone -q {r.d}.git ../fl2; cd ../fl2; tessr setup hooks; tessr system fetch; sed -i "s/^schema = 14/schema = 15/" .tessera/registries.toml; git add -A; git commit -qm bump')
r('git mv docs/note/NOTE-2.md docs/note/two.md; sed -i "s/NOTE-2 — //" docs/note/two.md; git add -A; git commit -qm bump')
r('mv docs/note/two.md ..; git add -A; git commit -qm bump; git push -q origin HEAD:main'); r('tessr check --tree default'); r('mv ../two.md docs/note/ || (mkdir -p docs/note; mv ../two.md docs/note/); tessr setup converge && tessr adopt docs/note/two.md --plan'); r('tessr adopt docs/note/two.md'); r('git add -A; git commit -qm after; git push -q origin HEAD:main'); r('tessr check --tree default'); r.stop()
