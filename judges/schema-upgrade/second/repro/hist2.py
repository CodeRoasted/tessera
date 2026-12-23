from sh import *
r=R('hist3',reg('spec','SPEC','docs/spec'),{'README.md':'# x\n','docs/note/NOTE-1.md':'# NOTE-1 — One\n\nThe first document speaks of retries and clients.\n'})
r('git rm -q docs/note/NOTE-1.md',q=1); r.w('docs/note/NOTE-2.md','# NOTE-2 — Two\n\nT.\n'); r.save('gone',nv=1); h=r('git rev-parse HEAD',q=1).strip()
r.w('docs/note/NOTE-1.md','# NOTE-1 — Palette\n\nAnother document, on colours, orange and blue shades entirely.\n'); r.save('again',nv=1)
r.w(C,r.r(C)+reg('note','NOTE','docs/note')); r.save('declare',nv=1)
r.b='new'; r.bump(); t=r.r(C)
def tr(what,text): r.w(C,text); r('git add -A; git commit -qm x',q=2); print('##',what,'-> rc',r.rc); [print('   ',l.strip()[:330]) for l in r.o.splitlines() if 'error[' in l or 'next:' in l]
tr('bump alone',t); tr('bump + horizon',t+f'\n[horizon]\nstart = "{h}"\n'); tr('bump without the registry',t.replace(reg('note','NOTE','docs/note'),'')); tr('bump + exclude',t.replace('path = "docs/note"\n','path = "docs/note"\nexclude = ["docs/note/**"]\n')); tr('bump + reused',t.replace('prefix = "NOTE"','prefix = "NOTE"\nreused = ["NOTE-1@%s"]'%h))
r.w(C,t.replace('schema = 15','schema = 14')+f'\n[horizon]\nstart = "{h}"\n'); r('git add -A; git commit -qm horizon-at-14')
r.b='old'; r('git add -A; git commit -qm horizon-at-14-with-dev6'); r('git push -q origin HEAD:main; tessr check --tree default'); r.b='new'; r.bump(); r('git add -A; git commit -qm bump'); r.stop()
r=R('pfx',reg('note','NOTE','docs/note'),{'README.md':'# x\n'}); r('tessr mint note One',q=1); r.save('n')
r.w(C,r.r(C).replace('registries.note]','registries.notes]').replace('registries.note.','registries.notes.')); r('git add -A; git commit -qm rename'); r.save('rename',nv=1); r('tessr check --tree default'); r.b='new'; r.bump(); r('git add -A; git commit -qm bump'); 
r.w(C,r.r(C).replace('registries.notes','registries.note')); r('git add -A; git commit -qm both'); r.stop()
