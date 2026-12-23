from sh import *
r=R('rd',reg('spec','SPEC','docs/spec'),{'README.md':'# x\n','docs/note/NOTE-1.md':'# NOTE-1 — One\n\nT.\n','docs/note/auth.md':'# A\n\nT.\n'}); r.w(C,r.r(C)+reg('note','NOTE','docs/note')); r.save('d',nv=1); r.b='new'; r.bump()
for c in ('tessr brief NOTE-1','tessr resolve NOTE-1','tessr find One'): r(c)
r.stop()
