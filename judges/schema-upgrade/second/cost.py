"""cost.py <repo> [runs]: medians, interleaved; build main=origin/main 0e2b4969, new=f14a5a71."""
import subprocess,os,sys,time,statistics as st,shutil
from pathlib import Path
V=Path('/home/user/lab/verdict4'); kind=sys.argv[1]; n=int(sys.argv[2])
P='/home/user/lab/trials/verdict4/probes/'
src={'tessera':str(V/'time/r-new'),'long15':P+'long15','long14':P+'long14'}[kind]
bins={'main':V/'mainenv/bin','new':V/'new/bin'}; repo={}
def run(b,c,ok=None):
    e={'HOME':P+'home','PATH':f'{bins[b]}:/usr/local/bin:/usr/bin:/bin','LANG':'C.UTF-8','GIT_CONFIG_NOSYSTEM':'1'}
    t=time.perf_counter(); p=subprocess.run(['bash','-c',c],cwd=repo[b],env=e,capture_output=True,text=True,stdin=subprocess.DEVNULL); return time.perf_counter()-t,p
for b in bins:
    repo[b]=V/'time'/f'c-{kind}-{b}'; shutil.rmtree(repo[b],ignore_errors=True); shutil.copytree(src,repo[b],symlinks=True); shutil.rmtree(repo[b]/'.git/tessera',ignore_errors=True); run(b,'tessr setup hooks; tessr system fetch')
doc={'tessera':'docs/user-guide/001-start-here.md'}.get(kind,'docs/spec/SPEC-3.md')
res={}
def rec(k,b,t,p): res.setdefault((k,b),[]).append((t,p.returncode))
for b in bins: t,p=run(b,'tessr check --tree default'); print('first, empty index',b,round(t,2),p.returncode,p.stdout.splitlines()[:1]); 
for i in range(n):
    for b in (list(bins) if i%2 else list(bins)[::-1]):
        run(b,'tessr system engine stop'); 
        rec('check, engine cold',b,*run(b,'tessr check')); rec('check, warm',b,*run(b,'tessr check'))
        f=repo[b]/doc; f.write_text(f.read_text()+f'\nA plain line {i}.\n')
        rec('check, one file edited',b,*run(b,'tessr check')); rec('check --changed',b,*run(b,'tessr check --changed'))
        rec('commit through the hook',b,*run(b,f'git commit -qam x{i}')); 
for b in bins: run(b,'tessr system engine stop')
print(kind,'commits',subprocess.run(['git','rev-list','--count','HEAD'],cwd=src,capture_output=True,text=True).stdout.strip(),'load',os.getloadavg())
for k in dict.fromkeys(k for k,_ in res):
    a,b=res[(k,'main')],res[(k,'new')]; f=lambda x:f'{st.median(t for t,_ in x):.2f} [{min(t for t,_ in x):.2f}-{max(t for t,_ in x):.2f}] rc{sorted({r for _,r in x})}'
    print(f'{k:26} main {f(a)}  new {f(b)}')
