from sh import *
from p2 import base,H
H('A: landed retire line not synced')
r=base('pa'); r("tessr retire SPEC-2 --by SPEC-1 --reason 'x'"); r('git status --short; cat .tessera/moves'); r('git rm -q docs/spec/SPEC-2.md; git add -A; git commit -m retire; git push -q origin main'); r('tessr check')
r.b='new'; r.bump(); r('tessr check'); r('tessr sync --plan'); r('git add -A; git commit -m bump'); r('git push -q origin main'); r('tessr sync --plan'); r('tessr check --tree default'); r.stop()
H('B: drafts on a branch, upgrade')
r=base('pb'); r.w(C,r.r(C)+'\n[policy]\ndraft = "all"\n'); r.save('drafts'); r('git switch -q -c work'); r('tessr mint spec Three; tessr mint spec Four; git add -A; git commit -qm d; cat .tessera/moves; tessr draft stop --plan')
r.b='new'; r('tessr draft stop --plan'); r('tessr draft stop'); r.bump(); r('tessr draft stop --plan'); r('tessr draft start'); r('tessr check'); r('git status --short'); r.stop()
