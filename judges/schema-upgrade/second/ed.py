"""gate=False readers during a bump: does any other place say 'nothing' for 'not judged'? debt growth, ignored list, sync plan, shape ratchet, over base at 14."""
from sh import *
import json
r=R('ed',reg('spec','SPEC','docs/spec')+num('spec')+'\n[citations]\ndebt = ["old.md"]\n',{'README.md':'# x\n','old.md':'# old\n\nSee SPEC-7.\n'})
r('tessr mint spec One',q=1); r.save('one'); r('tessr check --tree default')
r.b='new'; r.bump(); r.w('old.md','# old\n\nSee SPEC-7 and SPEC-8.\n'); r('git add -A; tessr check --tree staged'); r('git commit -qm bump'); r('git push -q origin HEAD:main'); r('tessr check --tree default')
r('git switch -qc b HEAD~1',q=1); r.w('old.md','# old\n\nSee SPEC-7 and SPEC-9.\n'); r('git add -A; git commit -qnm branch-at-14'); r('tessr check --tree HEAD'); r('git merge -q main || (git checkout --ours old.md; git add -A; git commit -qnm merged)'); r('tessr check --tree HEAD'); r('tessr check --tree HEAD --changed'); r('tessr status'); r.stop()
