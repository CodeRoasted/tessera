"""AC-3b2d9d-2: newer; local and remote; baseline declared or not"""
from sh import *
from p2 import base,H
cmds=['tessr check','tessr check --tree staged','tessr check --tree HEAD','tessr check --tree default','tessr check --changed','tessr status','tessr brief SPEC-1','tessr resolve SPEC-1','tessr find spec one','tessr mint spec X','tessr adopt docs/spec','tessr sync','tessr sync --plan','tessr setup converge','tessr system fetch','tessr setup validate','tessr setup validate --worktree','tessr fix','tessr fix confirm --plan SPEC-1.1','tessr explain UC-1','tessr setup hooks','tessr setup agents --plan','tessr draft start','tessr draft stop --plan','tessr retire SPEC-1 --plan --force','tessr relink SPEC-1 docs/spec/SPEC-1.md','tessr setup detect','tessr setup declare docs/n --prefix N --plan','tessr registry move spec docs/z --plan','tessr ledger reset spec --plan','tessr setup horizon HEAD --plan','tessr kb export public --out /tmp/x.zip','tessr setup clear --plan','tessr init','tessr system identity','tessr status --json | head -c 300']
for remote in (True,False):
  for tree in (14,15,16):
    r=base('n',remote); r('git switch -q -c topic'); r.b='new'
    r.bump(16); r('git add -A; git commit --no-verify -qm sixteen',q=1); r('git switch -q main && git merge -q --ff-only topic'+(' && git push -q origin main' if remote else ''),q=2); 
    if r.rc: r('git branch -f main topic'); print(r.o)
    r('git switch -q -c work',q=1); r.bump(tree); 
    if tree!=16: r('git add -A; git commit --no-verify -qm tree',q=1)
    print('######## remote',remote,'default 16, tree',tree)
    before=r('git status --porcelain; git for-each-ref',q=2)
    for c in cmds:
        o=r(c,q=2); n=re.findall(r'^\s*next: (.*)$',o,re.M); codes=re.findall(r'error\[(\S+)\]: (\S+)',o)
        ok=n and all(x=='upgrade tessr to a build that reads schema 16, and leave schema = 16 as it is' for x in n) and len(codes)==1 and r.rc==1
        if not ok or tree==14 and c=='tessr check': print('  ',r.rc,c,'|',codes,'|',n, '' if codes else '| '+' / '.join(o.splitlines()[:3])[:200])
    after=r('git status --porcelain; git for-each-ref',q=2)
    if before!=after: print('CHANGED\n',before,after)
    r('tessr check --tree staged; git add -A; echo z>>README.md; git commit -am hook'); r.stop()
