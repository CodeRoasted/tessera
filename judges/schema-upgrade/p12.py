from sh import *
from p2 import base,H
H('E-SHAPE-LINES beside the bump: its second route')
r=R('v',reg('specs','SPEC','docs/specs'),{'README.md':'# x\n'}); r("tessr mint specs Old",q=1)
r.w('docs/specs/SPEC-1.md','# SPEC-1 — Old\n\n'+''.join(f'L{i}.\n' for i in range(20))); r.save('d')
r.w(C,r.r(C)+'\n[registries.specs.shape]\nenforce = "new"\nmax_lines = 12\n'); r.save('shape')
r.w('docs/specs/SPEC-1.md',r.r('docs/specs/SPEC-1.md')+'more\nmore\n'); r.save('grow'); r('tessr check --tree default')
r.b='new'; r.bump(); r('git add -A; tessr check --tree staged'); r.e(C,'max_lines = 12','max_lines = 40'); r('git add -A; tessr check --tree staged'); 
r.e(C,'max_lines = 40','max_lines = 12'); r('git add -A; git commit --no-verify -qm bump; git push -q origin main'); r('tessr check'); r.e(C,'max_lines = 12','max_lines = 40'); r('tessr check'); r('git add -A; git commit -m raise'); r.stop()
