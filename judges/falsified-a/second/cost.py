import subprocess,os,time,statistics as S,shutil,sys
from pathlib import Path
R=Path('/dev/shm/v8-cost'); shutil.rmtree(R,ignore_errors=True); R.mkdir()
def g(*a,cwd=R): return subprocess.run(['git',*a],cwd=cwd,check=True,capture_output=True,text=True).stdout.strip()
shutil.copytree('/home/user/lab/verdict1/time/r-new',R/'c',symlinks=True); c=R/'c'; shutil.rmtree(c/'.git/tessera',ignore_errors=True)
T={'main':'/home/user/lab/verdict8/main','new':'/home/user/wt/verdict8'}
def run(t,*a):
    e={**os.environ,'PYTHONPATH':T[t]+'/src','XDG_CACHE_HOME':str(R/'cache')}; s=time.perf_counter(); p=subprocess.run([sys.executable,'-m','tessr',*a],cwd=c,env=e,capture_output=True,text=True); return time.perf_counter()-s,p
for t in T: x=run(t,'system','fetch'); print(t,run(t,'check')[1].stdout[:200], x[1].stderr[:200]); run(t,'system','engine','stop')
res={}
for i in range(4):
    for t in (list(T) if i%2 else list(T)[::-1]):
        run(t,'system','engine','stop'); shutil.rmtree(c/'.git/tessera/index',ignore_errors=True)
        res.setdefault((t,'first'),[]).append(run(t,'check')[0])
        run(t,'check')
        run(t,'setup','hooks')
        os.makedirs(R/'bin'/t,exist_ok=True); b=R/'bin'/t/'tessr'; b.write_text('#!/bin/sh\nPYTHONPATH=%s/src exec %s -m tessr "$@"\n'%(T[t],sys.executable)); b.chmod(0o755)
        for q in range(4):
            (c/'zz.md').write_text('line %d %s\n'%(q,i)); g('add','zz.md',cwd=c); a=time.perf_counter(); p=subprocess.run(['git','-c','user.name=x','-c','user.email=x@x','commit','-qm','z'],cwd=c,env={**os.environ,'PATH':'%s:%s'%(R/'bin'/t,os.environ['PATH']),'XDG_CACHE_HOME':str(R/'cache')},capture_output=True,text=True); res.setdefault((t,'commit %d'%p.returncode),[]).append(time.perf_counter()-a)
            if p.returncode==0: g('reset','-q','--soft','HEAD~1',cwd=c)
            last=p.stderr[-300:]
        for _ in range(5): res.setdefault((t,'warm'),[]).append(run(t,'check')[0])
print(last)
for k,v in sorted(res.items(),key=str): print(k,'median %.3f s  min %.3f max %.3f n %d'%(S.median(v),min(v),max(v),len(v)))
code='''
import sys,time,glob,statistics as S
from tessr.documents import markdown as M
f=sorted(glob.glob('/home/user/wt/verdict8/docs/**/*.md',recursive=True),key=lambda p:-len(open(p,'rb').read()))[:5]
for p in f:
    d=open(p,'rb').read(); t=[]
    for _ in range(15): a=time.perf_counter(); M.parse(d,tables=True); t.append(time.perf_counter()-a)
    print(p.split('/')[-1][:30],len(d),'%.1f ms'%(1000*S.median(t)))
d=(b"# T\\n\\ntext\\n\\n"*20000)+b"<<<<<<< a\\nx\\n=======\\ny\\n>>>>>>> b\\n"
a=time.perf_counter(); M.parse(d,tables=True); print('big with a conflict %.1f ms'%(1000*(time.perf_counter()-a)))
d=b"~~~\\n<<<<<<< a\\n=======\\n>>>>>>> b\\n~~~\\n\\n"*20000
a=time.perf_counter(); M.parse(d,tables=True); print('20000 shown conflicts %.1f ms'%(1000*(time.perf_counter()-a)))
'''
for t in ('main','new','main','new'): print(t,subprocess.run([sys.executable,'-c',code],env={**os.environ,'PYTHONPATH':T[t]+'/src'},capture_output=True,text=True).stdout)
for t in T: run(t,'system','engine','stop')
shutil.rmtree(R)
