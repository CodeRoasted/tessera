"""B: python3 draft_stop_plan.py [bin folder of the build]. Exit 1 while `tessr draft stop --plan` answers, instead of waiting
for the landing (RUL-208.4), on a branch that holds a draft, while a bump waits. dev6's own plan is the control."""
from sh import *
if len(sys.argv)>1: BINS['new']=str(Path(sys.argv[1]).resolve())
r=R('repro4',reg('spec','SPEC','docs/spec'),{'README.md':'# x\n'}); r.w(C,r.r(C)+'\n[policy]\ndraft = "all"\n'); r.save('every branch drafts')
r('git switch -q -c work; tessr mint spec One; git add -A; git commit -qm draft',q=1)
o=r('tessr draft stop --plan'); assert 'would grant' in o, 'the control: dev6 plans the grant'
r.b='new'; bad=0
for tree in (14,15):
    r.bump(tree); r('tessr draft stop --plan'); bad|=not(r.rc==1 and 'E-CONFIG-SCHEMA' in r.o)
r.stop(); print('DEFECT' if bad else 'waits, as RUL-208.4 says'); sys.exit(bad)
