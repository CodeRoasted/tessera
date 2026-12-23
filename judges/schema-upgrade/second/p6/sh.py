"""Probe helper: two bins, throwaway repos."""
import os,subprocess,re,shutil,sys
from pathlib import Path
V=Path('/home/user/lab/verdict4'); T=Path('/home/user/lab/trials/verdict4/probes6')
HOME=T/'home'; HOME.mkdir(parents=True,exist_ok=True)
(HOME/'.gitconfig').write_text('[user]\n\tname = p\n\temail = p@example.invalid\n[init]\n\tdefaultBranch = main\n[protocol "file"]\n\tallow = always\n[advice]\n\tdetachedHead = false\n')
BINS={'old':'/home/user/lab/dev6/bin','new':str(V/'fin/bin')}
class R:
    def __init__(s,name,cfg,files,remote=True,bin='old',scope='',proj=''):
        s.d=T/name; shutil.rmtree(s.d,ignore_errors=True); shutil.rmtree(str(s.d)+'.git',ignore_errors=True); s.d.mkdir(parents=True); s.b=bin; s.remote=remote
        s('git init -q',q=1)
        if remote: s(f'git init -q --bare -b main {s.d}.git && git remote add origin file://{s.d}.git',q=1)
        s.w('.tessera/registries.toml','schema = 14\n\n[project]\nname = "%s"\n%s%s%s\n[allocator]\nremote = "%s"\n'%(name,'' if remote else 'default_branch = "main"\n',f'scope = "{scope}"\n' if scope else '',proj,'origin' if remote else '')+cfg)
        for k,v in files.items(): s.w(k,v)
        s('git add -A && git commit -q -m declare',q=1)
        if remote: s('git push -q -u origin main && git remote set-head origin --auto',q=1)
        s('tessr init',q=1)
    def w(s,p,t): (s.d/p).parent.mkdir(parents=True,exist_ok=True); (s.d/p).write_text(t)
    def r(s,p): return (s.d/p).read_text()
    def e(s,p,a,b): t=s.r(p); assert a in t,(p,a); s.w(p,t.replace(a,b,1))
    def bump(s,n=15): s.w(C,re.sub(r'^schema = \d+',f'schema = {n}',s.r(C),count=1))
    def __call__(s,c,q=0,cwd=None):
        env={'HOME':str(HOME),'PATH':BINS[s.b]+':/usr/local/bin:/usr/bin:/bin','LANG':'C.UTF-8','GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0','GIT_EDITOR':'true'}
        p=subprocess.run(['bash','-c',c],cwd=cwd or s.d,env=env,capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=170)
        s.rc=p.returncode; s.o=p.stdout+p.stderr
        if not q: print(f'[{s.b}] $ {c}  -> {p.returncode}\n'+''.join('    '+l+'\n' for l in s.o.splitlines()[:40]),end='')
        elif p.returncode and q==1: raise SystemExit(f'SETUP {c}: {p.returncode}\n{s.o}')
        return s.o
    def save(s,m,nv=0): s(f"git add -A && git commit -q {'--no-verify' if nv else ''} -m '{m}'"+(' && git push -q origin HEAD:main' if s.remote else ''),q=1)
    def stop(s):
        for b in BINS: s.b=b; s('tessr system engine stop',q=2)
C='.tessera/registries.toml'
def reg(k,p,path,kind='directory',extra=''): return f'\n[registries.{k}]\nprefix = "{p}"\ntitle = "{k.title()}"\ncounter_start = 1\n\n[registries.{k}.storage]\nkind = "{kind}"\npath = "{path}"\n{extra}'
def num(k): return f'\n[registries.{k}.document]\nkind = "markdown"\n\n[[registries.{k}.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{{label}}. "\n'
