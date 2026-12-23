"""The horizon named by E-HISTORY-NUMBER may lie before Tessera's configuration, or in the schema-14 era: is it accepted?"""
from sh import *
if len(sys.argv)>1: BINS['new']=str(Path(sys.argv[1]).resolve())
for b,up in (('old',0),('new',0),('new',1)):
    n=f'hpre{b}{up}'; d=T/n; shutil.rmtree(d,ignore_errors=True); shutil.rmtree(str(d)+'.git',ignore_errors=True)
    r=R.__new__(R); r.d=d; d.mkdir(parents=True); r.b='old' if b=='old' or up else 'new'; r.remote=True
    r(f'git init -q && git init -q --bare -b main {d}.git && git remote add origin file://{d}.git',q=1)
    r.w('docs/note/NOTE-1.md','# NOTE-1 — One\n\nThe first document speaks of retries and clients.\n'); r('git add -A; git commit -qm a',q=1); r('git rm -q docs/note/NOTE-1.md',q=1); r.w('docs/note/NOTE-2.md','# NOTE-2 — Two\n\nT.\n'); r('git add -A; git commit -qm gone',q=1)
    r.w('docs/note/NOTE-1.md','# NOTE-1 — Palette\n\nAnother document, on colours, orange and blue shades entirely.\n'); r('git add -A; git commit -qm again; git push -qu origin main; git remote set-head origin --auto',q=1)
    s=15 if r.b=='new' else 14; r.w(C,f'schema = {s}\n\n[project]\nname = "h"\n\n[allocator]\nremote = "origin"\n'+reg('spec','SPEC','docs/spec')); r.save('conf'); r('tessr init',q=2); r('tessr check --tree default',q=2); print(n,'default',r.rc)
    if up: r.b='new'; r.bump(); r.save('bump')
    r.w(C,r.r(C)+reg('note','NOTE','docs/note')); r('git add -A; git commit -qm declare',q=2); m=re.search(r'tessr setup horizon (\w+)',r.o); print('  declare',r.rc,m and m[0]); r('git checkout -q HEAD -- .',q=2)
    r(m[0]); r('git add -A; git commit -qm horizon'); r('git push -q origin HEAD:main',q=2); r.stop()
