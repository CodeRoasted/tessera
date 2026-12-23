"""dev6's default branch holds a defect at schema 14 (landed past the hook); the user upgrades. Also: bump over file edits while broken."""
from sh import *
for kind,bad in (('unknown','counter_start = 1\nbogus = 2'),('semantic','counter_start = 0')):
    r=R('brk'+kind,reg('spec','SPEC','docs/spec')+num('spec')+'\n[citations]\nexclude = ["fix/**"]\n',{'README.md':'# x\n'})
    r('tessr mint spec One',q=1); r.w('fix/a.md','As SPEC-9 says.\n'); r.save('one'); good=r.r(C); r.w(C,good.replace('counter_start = 1',bad)); r.save('broken',nv=1); r('tessr check --tree default')
    r.b='new'; r('tessr check'); r.bump(); r('git add -A; git commit -qm bump-alone'); r.w(C,good); r.bump(); r('git add -A; git commit -qm bump-and-repair'); r('git push -q origin HEAD:main'); r('tessr check --tree default'); r.stop()
