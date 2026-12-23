"""Never-converged registry while the bump waits: python3 nc.py <case> <remote 0/1>. Follows printed lines."""
from sh import *
case,remote=sys.argv[1],bool(int(sys.argv[2]))
BASE={'README.md':'# x\n','docs/note/NOTE-1.md':'# NOTE-1 — One\n\nText.\n'}
def mk(files,kind='directory',cfg=''):
    global r
    import sh
    # like R but nothing converged: no tessr init after the landing
    r=R.__new__(R); name=f'nc-{case}-{int(remote)}'; r.d=T/name; shutil.rmtree(r.d,ignore_errors=True); shutil.rmtree(str(r.d)+'.git',ignore_errors=True); r.d.mkdir(parents=True); r.b='old'; r.remote=remote
    r('git init -q',q=1)
    if remote: r(f'git init -q --bare -b main {r.d}.git && git remote add origin file://{r.d}.git',q=1)
    r.w(C,'schema = 14\n\n[project]\nname = "nc"\n%s\n[allocator]\nremote = "%s"\n'%('' if remote else 'default_branch = "main"\n','origin' if remote else '')+reg('note','NOTE','docs/note' if kind=='directory' else 'docs/note.md',kind)+cfg)
    for k,v in files.items(): r.w(k,v)
    r('git add -A && git commit -q -m declare',q=1)
    if remote: r('git push -q -u origin main && git remote set-head origin --auto',q=1)
    r('tessr setup hooks',q=2)
    return r
ROWT='\n[registries.note.rows]\non = "table"\ncolumn = "Title"\nkey = "Id"\n'
ROWH='\n[registries.note.rows]\non = "heading"\nlevel = 2\n'
F=dict(BASE)
if case=='loose': F['docs/note/auth.md']='# Auth\n\nT.\n'
if case=='twoloose': F['docs/note/auth.md']='# Auth\n\nT.\n'; F['docs/note/b c.md']='# B\n\nT.\n'
if case=='foreign': F['docs/note/ADR-7.md']='# ADR-7 — Foreign\n\nT.\n'
if case=='cite': F['README.md']='# x\n\nAs NOTE-9 says.\n'
if case=='linked': F['docs/note/auth.md']='# Auth\n\nT.\n'; F['README.md']='# x\n\n[a](docs/note/auth.md)\n'
if case=='dup': F['docs/note/NOTE-1-b.md']='# NOTE-1 — Two\n\nT.\n'
if case=='file':
    F={'README.md':'# x\n','docs/note.md':'# Notes\n\n| Id | Title |\n|---|---|\n| NOTE-1 | One |\n| | Loose |\n'}; mk(F,'file',ROWT)
elif case=='filecite':
    F={'README.md':'# x\n\nAs NOTE-9 says.\n','docs/note.md':'# Notes\n\n## NOTE-1 — One\n\nT.\n'}; mk(F,'file',ROWH)
elif case=='fileloose':
    F={'README.md':'# x\n','docs/note.md':'# Notes\n\n## NOTE-1 — One\n\nT.\n\n## Loose\n\nT.\n'}; mk(F,'file',ROWH)
else: mk(F)
r('tessr check --tree default'); 
r.b='new'; r.bump(); r('git add -A; tessr check --tree staged'); r('tessr check --tree staged --changed'); r('git commit -qm bump'); print('NEXT',re.findall('next: (.*)',r.o))
def land(): r('git push -q origin HEAD:main' if remote else 'true')
if case in('loose','foreign','linked','twoloose','dup'):
    names=[f for f in F if f.startswith('docs/note/') and f!='docs/note/NOTE-1.md']
    for f in names[:1]: r(f'mv "{f}" "../{Path(f).name}.kept"'); 
    r('git add -A; git commit -qm bump'); print('NEXT',re.findall('next: (.*)',r.o))
    if r.rc and len(names)>1: r(f'mv "{names[1]}" "../{Path(names[1]).name}.kept"'); r('git add -A; git commit -qm bump'); names=names[:2]
    if r.rc and case=='linked': r.w('README.md','# x\n'); r('git add -A; git commit -qm bump')
    land(); r('tessr check --tree default')
    for f in names: r(f'mv "../{Path(f).name}.kept" "{f}"'); r(f'tessr setup converge && tessr adopt "{f}" --plan'); r(f'tessr adopt "{f}"')
elif 'file' in case and 'cite' not in case:
    t=r.r('docs/note.md'); r.w('docs/note.md','\n'.join(l for l in t.split('\n') if 'Loose' not in l)); r('git add -A; git commit -qm bump'); land(); r('tessr check --tree default'); r.w('docs/note.md',t); r('tessr setup converge && tessr adopt docs/note.md --plan'); r('tessr adopt docs/note.md')
elif 'cite' in case:
    r.w('README.md','# x\n\nAs NOTE-1 says.\n'); r('git add -A; git commit -qm bump'); land(); r('tessr check --tree default'); r('tessr setup converge')
r('git add -A; git commit -qm after'); land(); r('tessr check --tree default'); r.stop()
