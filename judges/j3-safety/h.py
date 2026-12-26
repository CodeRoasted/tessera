import sys, os, time, shutil, subprocess, threading, json, hashlib
from pathlib import Path
J=Path('/tmp/claude-0/s/575538055764/scratchpad/j3-safety'); R=Path(os.environ.get('TREE','/tmp/claude-0/s/575538055764/scratchpad/wt-j3-safety'))
sys.path[:0]=[str(R/'tests'),str(R/'src'),str(J)]
from support.world import World, write_lf, path_first, run_bounded
from support.scopes import *
from support.view import ok
from support import foreign_history as fh
from support.foreign_history import *
NAME=os.environ.get('W','w')
def new(name=NAME):
    root=J/name; shutil.rmtree(root,ignore_errors=True); (root/'r').mkdir(parents=True); (root/'t').mkdir()
    return World(root/'r',root/'t')
def fast(world,scopes,stream):
    r=run_bounded(["git","fast-import","--quiet"],cwd=scopes.pub_remote,env=world.env,input=stream,capture_output=True)
    assert r.returncode==0,r.stderr[-2000:].decode()
def spawn(world,s,*a):
    p=subprocess.Popen([sys.executable,"-m","tessr",*a],cwd=s.priv,env=world.env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True); world.doors.append(p); return p
def procs(world):
    out=[]
    for e in os.listdir('/proc'):
        if e.isdigit():
            try:
                c=open(f'/proc/{e}/cmdline','rb').read().replace(b'\0',b' ').decode('utf8','replace')
                if str(world.root) in c+os.readlink(f'/proc/{e}/cwd'): out.append((int(e),c))
            except OSError: pass
    return out
def rss(pid,key='VmRSS'):
    try:
        for l in open(f'/proc/{pid}/status'):
            if l.startswith(key): return int(l.split()[1])//1024
    except OSError: pass
    return 0
class Sampler:
    def __init__(self,world): self.w=world; self.on=True; self.engine=self.git=self.sum=0; self.who=''; self.killed=''; self.by={}; self.pids=set()
    def __enter__(self): self.t=threading.Thread(target=self.go); self.t0=time.time(); self.t.start(); return self
    def go(self):
        while self.on:
            tot=0
            for pid,c in procs(self.w):
                r=rss(pid); tot+=r
                if 'tessr' in c and 'engine' in c and 'git ' not in c[:20]: self.engine=max(self.engine,rss(pid,'VmHWM')); (os.kill(pid,9),setattr(self,'killed','ENGINE killed past 3500MB')) if self.engine>3500 else None
                elif '/git' in c.split(' ')[0] or c.startswith('git'):
                    h=rss(pid,'VmHWM')
                    if h>5000 and str(self.w.root) in c+os.readlink(f'/proc/{pid}/cwd') if os.path.exists(f'/proc/{pid}/cwd') else False: os.kill(pid,9); self.killed='killed by the judge past 5000MB'
                    q=[x for x in ('index-pack','unpack-objects','rev-list',' log ','cat-file --batch-check','cat-file --batch-all','cat-file --batch','upload-pack','pack-objects',' fetch ',) if x in c]; q=q[0].strip() if q else 'other'; self.by[q]=max(self.by.get(q,0),h); self.pids.add(pid)
                    if h>self.git and q not in('upload-pack','pack-objects'): self.git=h; self.who=c[:200].replace(str(self.w.root),'')
            self.sum=max(self.sum,tot); time.sleep(0.03)
    def __exit__(self,*a): self.on=False; self.t.join(); self.s=time.time()-self.t0
    def __str__(self): return f'{self.s:.1f}s engine {self.engine}MB biggest git {self.git}MB [{self.who[-110:]}] sum {self.sum}MB {self.killed} by {self.by} gits seen {len(self.pids)}'
class Mints:
    def __init__(self,w,s): self.w,self.s=w,s; self.on=True; self.l=[]; self.go_=os.environ.get('MINT')
    def __enter__(self):
        self.t=threading.Thread(target=self.go)
        if self.go_: self.t.start()
        return self
    def go(self):
        time.sleep(1)
        while self.on:
            t=time.time(); p=subprocess.run([sys.executable,'-m','tessr','mint','adr','N'],cwd=self.s.priv,env=self.w.env,capture_output=True,text=True,stdin=subprocess.DEVNULL); self.l.append((round(time.time()-t,1),p.returncode)); 
            if p.returncode: self.l.append(p.stderr[:200])
            time.sleep(1)
    def __exit__(self,*a):
        self.on=False
        if self.go_: self.t.join()
    def __str__(self): return f'mints {self.l}' if self.go_ else ''
def fix(world,s,*a,label=''):
    world.tessr(s.priv,'system','engine','stop'); world.tessr(s.priv,'check')
    with Sampler(world) as m, Mints(world,s) as mm: r=run_bounded([sys.executable,'-m','tessr','fix',*a],cwd=s.priv,env=world.env,capture_output=True,text=True,timeout=170) if False else D(world,s,*a)
    d=fh.git_dir(world,s.priv)/HISTORIES
    print('##',label,m,mm,'exit',r.code,'| left', [p.name for p in d.iterdir()] if d.exists() else 'none','\n    ',r.out[:200].strip(),'\n    ',r.err[:420].strip(),flush=True)
    return r
def log(world,s): return (fh.git_dir(world,s.priv)/'tessera/engine.log').read_text()
class D:
    def __init__(self,w,s,*a):
        p=subprocess.run([sys.executable,'-m','tessr','fix',*a],cwd=s.priv,env=w.env,capture_output=True,text=True,stdin=subprocess.DEVNULL); self.code,self.out,self.err=p.returncode,p.stdout,p.stderr; print('   stderr bytes',len(p.stderr))
