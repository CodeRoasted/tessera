"""(b) a bump on a branch forked before main declared a horizon; also a start moved since."""
from sh import *
first=len(sys.argv)>1
r=R('fork',reg('spec','SPEC','docs/spec')+num('spec'),{'README.md':'# x\n'})
r('tessr mint spec One',q=1); r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Errors\n\nEvery failed call is retried twice by the client.\n'); r.w('README.md','# x\n\nAs SPEC-1.1 says.\n'); r.save('cite'); a=r('git rev-parse HEAD',q=1).strip()
if first: r.w(C,r.r(C)+f'\n[horizon]\nstart = "{a}"\n'); r.save('h0')
r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Colours\n\nThe palette holds blue, green and an unusual orange.\n'); r.save('rewrite',nv=1)
r('git switch -qc work',q=1)
# heal on main: remove the citation, land, then horizon there, then citation again
r('git switch -q main',q=1); r.w('README.md','# x\n'); r.save('drop'); r.w('README.md','# x\n\nAs SPEC-1.1 says.\n'); r.save('cite again'); h=r('git rev-parse HEAD',q=1).strip()
r(f'tessr setup horizon {h}'); r.save('horizon'); r('tessr sync',q=2); r('tessr check --tree default')
r('git switch -q work',q=1); r('tessr check --tree HEAD'); r.b='new'; r.bump(); r('git add -A; tessr check --tree staged'); r('git commit -qm bump'); r('git commit -qm bump --no-verify',q=2); r('tessr check --tree HEAD')
r('git merge -q --no-edit main'); r('tessr check --tree HEAD'); r('git push -q origin HEAD:main'); r('tessr check --tree default'); r.stop()
