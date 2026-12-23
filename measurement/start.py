"""Start cost, idle machine: git, python, a tessr command with and without a running engine. Throwaway repo, bare local remote."""
import os,subprocess,sys,time,statistics as st,shutil
D=sys.argv[1]; src=D+'/base/src'; w=D+'/st/start'; shutil.rmtree(w,ignore_errors=True); os.makedirs(w)
env={**os.environ,'HOME':w,'GIT_CONFIG_GLOBAL':w+'/gc','GIT_CONFIG_NOSYSTEM':'1','PYTHONPATH':src}
open(w+'/gc','w').write('[user]\nname=T\nemail=t@example.invalid\n[init]\ndefaultBranch=main\n')
def run(*a,cwd=w):
    t=time.perf_counter(); r=subprocess.run(a,cwd=cwd,env=env,capture_output=True,text=True); d=time.perf_counter()-t
    if r.returncode: print(a,r.stdout[-300:],r.stderr[-300:])
    return d*1000
r=w+'/r'; run('git','init','-q','--bare',w+'/o.git'); run('git','init','-q',r)
T=[sys.executable,'-m','tessr']
sys.path[:0]=[src,D+'/base/tests']
from support.world import EXAMPLE_REGISTRIES,configured
os.makedirs(r+'/.tessera'); open(r+'/.tessera/registries.toml','w').write(configured(EXAMPLE_REGISTRIES,'origin'))
for a in (['add','-A'],['commit','-qm','c'],['remote','add','origin',w+'/o.git'],['push','-q','origin','main'],['remote','set-head','origin','main']): run('git',*a,cwd=r)
run(*T,'setup','converge',cwd=r)
def many(n,f): x=[f() for _ in range(n)]; return f'median {st.median(x):.1f} ms, max {max(x):.1f}'
print('git --version',many(50,lambda:run('git','--version')))
print('git rev-parse HEAD',many(50,lambda:run('git','rev-parse','HEAD',cwd=r)))
print('python -c pass',many(20,lambda:run(sys.executable,'-c','pass')))
print('tessr status, engine running',many(15,lambda:run(*T,'status',cwd=r)))
def cold(): run(*T,'system','engine','stop',cwd=r); return run(*T,'status',cwd=r)
print('tessr status, engine started by it',many(10,cold))
print('tessr system engine stop',many(5,lambda:(run(*T,'status',cwd=r),run(*T,'system','engine','stop',cwd=r))[1]))
