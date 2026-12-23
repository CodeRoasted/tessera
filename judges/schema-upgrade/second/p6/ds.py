"""Repair 4 and 5: draft stop with/without --plan; never waits when no bump; newer default; init; setup validate."""
from sh import *
IC=("tessr draft stop --plan","tessr draft stop","tessr init","tessr setup validate","tessr setup validate --worktree")
def run(r,tag,cs=IC):
    for c in cs:
        b=r("git status --porcelain; git for-each-ref | grep -Ev 'fetched|snapshot'; git diff HEAD | sha256sum",q=2); r(c,q=2); o=r.o; rc=r.rc; a=r("git status --porcelain; git for-each-ref | grep -Ev 'fetched|snapshot'; git diff HEAD | sha256sum",q=2)
        l=[x.strip() for x in o.splitlines() if 'error[' in x or 'next:' in x] or o.splitlines()[:2]; print(f'{tag:22} {c:34} {rc} {"" if a==b else "CHANGED "}'+' | '.join(x[:210] for x in l))
POL=sys.argv[1:] and [None] or ['all',None]
for remote in (True,False):
  for policy in POL:
    r=R('ds%d%s'%(remote,str(policy).lower()),reg('spec','SPEC','docs/spec'),{'README.md':'# x\n'},remote=remote)
    if policy: r.w(C,r.r(C)+'\n[policy]\ndraft = "all"\n'); r.save('p')
    r('git switch -q -c work; '+('' if policy else 'tessr draft start; ')+'tessr mint spec One; git add -A; git commit -qm draft',q=2); t=f'{"R" if remote else "L"} {policy}'
    r.b='new'; run(r,t+' tree14'); r.bump(); run(r,t+' tree15'); r('git commit -qam bump',q=2); print('   hook on branch',r.rc,r.o[-200:].strip()); run(r,t+' committed')
    r('git switch -q main',q=1); r.bump(); r('git add -A; git commit -qm bump'+('; git push -q origin main' if remote else ''),q=1); run(r,t+' landed on main'); r('git switch -q work; git merge -q --no-edit main',q=2); run(r,t+' merged work',IC[2:]+IC[:1]);
    if remote:
        r('git switch -q main',q=1); r.bump(16); r('git commit -qnam newer; git push -q --no-verify origin main; git switch -q work',q=1); run(r,t+' default 16')
    r.stop()
r=R('dsplain',reg('spec','SPEC','docs/spec'),{'README.md':'# x\n'}); r.b='new'; r.bump(); run(r,'no draft, tree15'); r('git commit -qam b; git push -q origin main',q=1); run(r,'no draft, landed'); r.stop()
