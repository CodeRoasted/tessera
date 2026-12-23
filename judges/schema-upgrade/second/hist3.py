from sh import *
r=R('hist3',reg('spec','SPEC','docs/spec'),{'README.md':'# x\n','docs/note/NOTE-1.md':'# NOTE-1 — One\n\nThe first document speaks of retries and clients.\n'})
r('git rm -q docs/note/NOTE-1.md',q=1); r.w('docs/note/NOTE-2.md','# NOTE-2 — Two\n\nT.\n'); r.save('gone',nv=1); h=r('git rev-parse HEAD',q=1).strip()
r.w('docs/note/NOTE-1.md','# NOTE-1 — Palette\n\nAnother document, on colours, orange and blue shades entirely.\n'); r.save('again',nv=1)
r.w(C,r.r(C)+reg('note','NOTE','docs/note')); r.save('declare',nv=1)
r.b='new'; r.bump(); t=r.r(C)
def tr(what,text): r.w(C,text); r('git add -A; git commit -qm x',q=2); print('##',what,'-> rc',r.rc); [print('   ',l.strip()[:330]) for l in r.o.splitlines() if 'error[' in l or 'next:' in l]

tr('bump + reused',t.replace('\n[registries.note.storage]','\n[registries.note.reused]\n1 = "%s"\n\n[registries.note.storage]'%h)); r.stop()
