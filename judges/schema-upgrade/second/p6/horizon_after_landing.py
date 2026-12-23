"""After a landed bump: may the horizon move to a schema-14 commit whose check gives a lineage verdict? dev6 control."""
from sh import *
def go(up):
    r=R('h1'+str(up),reg('spec','SPEC','docs/spec')+num('spec'),{'README.md':'# x\n'})
    r('tessr mint spec One',q=1); r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 1. Errors\n\nEvery failed call is retried twice by the client.\n\n## 2. Limits\n\nTen.\n'); r.save('docs')
    r.w('README.md','# x\n\nAs SPEC-1.1 says.\n'); r.save('cite'); 
    r.e('docs/spec/SPEC-1.md','## 1. Errors\n\nEvery failed call is retried twice by the client.','## 1. Colours\n\nThe palette holds blue, green and an unusual orange.'); r.save('rewrite',nv=1)
    x=r('git rev-parse HEAD',q=1).strip()
    r('tessr check --tree default')
    if up:
        r.b='new'; r.bump(); r('git add -A; tessr check --tree staged'); r('git commit -qm bump && git push -q origin HEAD:main'); r('tessr check --tree default')
    r(f'tessr setup horizon {x}'); r('git diff'); 
    if 'start' not in r.r(C): r.w(C,r.r(C)+f'\n[horizon]\nstart = "{x}"\n')
    r('git add -A; tessr check --tree staged'); r('git commit -qm horizon'); rc=r.rc; r('git push -q origin HEAD:main; tessr check --tree default'); r.stop(); return rc
if len(sys.argv)>1: BINS['new']=str(Path(sys.argv[1]).resolve())
a=go(0);b=go(1);print('hook on the horizon move: dev6',a,'after the bump',b,'DEFECT' if a and not b else 'ok'); sys.exit(bool(a and not b))
