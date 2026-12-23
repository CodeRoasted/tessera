from sh import *
r=R('dcap',reg('specs','SPEC','docs/specs')+num('specs'),{'README.md':'# x\n'}); r.w(C,r.r(C)+'\n[registries.specs.shape]\nenforce = "new"\nmax_lines = 6\n'); r.save('shape')
r('git switch -qc work; tessr draft start; tessr mint specs New',q=2); p=[l for l in r('git ls-files -o --exclude-standard docs; git diff --name-only HEAD -- docs; git diff --cached --name-only -- docs',q=2).split()][0]; r.w(p,r.r(p)+'\n'+'line\n'*9); r('git add -A; git commit -qnm d',q=2); r('tessr check --tree HEAD')
r.b='new'; r.bump(); r('git add -A; tessr check --tree staged'); r('tessr check --tree staged --json | grep -o "shorten[^\\"]*"'); r.stop()
