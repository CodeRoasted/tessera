"""1: the choice printed for two chained moves merged at once, taken. 2: File registry whose file is relocated and a row's section moved. 3: Provisional id in the line's title."""
from w import *; import subprocess
LAB='[[registries.%s.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n[registries.dec.document]\nkind = "markdown"\n'+LAB%'dec'+'\n[registries.job]\nprefix = "JOB"\ntitle = "J"\ncounter_start = 1\n[registries.job.storage]\nkind = "file"\npath = "docs/tasks.md"\n[registries.job.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n[registries.job.document]\nkind = "markdown"\n'+LAB%'job'
def start(files):
    global w,repo
    w=world(); bare=w.seeded_remote(CONF,files); repo=w.clone(bare,'c'); r=w.tessr(repo,'setup','converge'); print('converge',r.code,(r.out+r.err)[:300] if r.code else ''); com('conv')
def com(m,push=True):
    w.git(repo,'add','-A'); w.git(repo,'commit','-q','--no-verify','--allow-empty','-m',m)
    if push: w.git(repo,'push','-q','origin','HEAD:main')
def T(*a,n=500): r=w.tessr(repo,*a); print('$ tessr',*a,'->',r.code,'\n',(r.out+r.err)[:n]); return r
def put(p,t): (repo/p).parent.mkdir(parents=True,exist_ok=True); (repo/p).write_text(t)
def side(t): w.git(repo,'checkout','-q','-b','side'); put('side.md',t); com('side',False); w.git(repo,'checkout','-q','main')
def merge(): w.git(repo,'merge','-q','--no-verify','-m','m','side')
D='docs/dec/DEC-1-one.md'
print('=== 3'); start({D:'# One\n\n## 1. First\n\naa\n\n## 2. Second\n\nbb\n','main.md':'M DEC-1.2.\n','docs/tasks.md':'# J\n'})
side('S DEC-1.2.\n')
w.git(repo,'switch','-q','-c','dr'); T('draft','start',n=300); r=T('mint','dec','New thing',n=200); P=r.out.split()[0]
w.git(repo,'rm','-q',D); put('docs/dec/DEC-1-re.md',f'# One v\n\n## 1. First x\n\naa c\n\n## 2. Fresh\n\nnn\n\n## 3. Second after {P}\n\nbb e\n'); T('relink','DEC-1','docs/dec/DEC-1-re.md',n=200)
T('fix','renumber','DEC-1.2=DEC-1.3',n=300); w.git(repo,'add','-A'); print(w.git(repo,'branch','--show-current')); com('drafted',False); w.git(repo,'push','-q','-u','origin','dr')
w.git(repo,'checkout','-q','-b','try'); merge(); T('check',n=900); w.git(repo,'checkout','-q','dr')
r=T('draft','stop','--plan','--json',n=300); 
try: print(r.out[-300:]); import re; dig=re.search('--digest (\w+)',r.out).group(1); T('draft','stop','--digest',dig,n=600)
except Exception as x: print(x)
print((repo/'.tessera/moves').read_text()); print(w.git(repo,'status','--short'), w.git(repo,'log','--oneline','--all','--graph')[:600])
b=w.git(repo,'branch','--show-current'); com('after',False); print((repo/'.tessera/moves').read_text())
if b!='main': w.git(repo,'checkout','-q','main'); w.git(repo,'merge','-q','--no-verify','-m','land',b)
w.git(repo,'push','-q','origin','HEAD:main'); merge(); cold(w,repo); T('check',n=900); T('fix',n=200); T('check',n=300); drop(w)
