import subprocess,os,sys,time,statistics as st,json,shutil
D=open('/dev/shm/p5-judge2/costdir').read().strip()
P='/opt/numbers/venv/bin/python'
B={'n':'/dev/shm/p5-judge2/w5/src','o':'/dev/shm/p5-judge2/m/src'}
shim=D+'/shim'; os.makedirs(shim,exist_ok=True); os.makedirs(D+'/run',mode=0o700,exist_ok=True)
open(shim+'/git','w').write('#!/bin/sh\n[ -n "$GITLOG" ] && echo "$*" >> "$GITLOG"\nexec /usr/bin/git "$@"\n'); os.chmod(shim+'/git',0o755)
def env(x,c):
    e=dict(os.environ,PATH=shim+':/opt/numbers/venv/bin:'+os.environ['PATH'],PYTHONPATH=B[x],HOME=D+'/home',GIT_CONFIG_GLOBAL=D+'/gc',XDG_RUNTIME_DIR=D+'/run',GITLOG=f'{D}/{x}-{c}.log'); return e
def cwd(x,c):
    p=f'{D}/{x}-{c}'; assert p.startswith('/dev/shm/p5-judge2/'); return p
def git(x,c,*a):
    r=subprocess.run(['/usr/bin/git',*a],cwd=cwd(x,c),capture_output=True,text=True,env={**os.environ,'GIT_CONFIG_GLOBAL':D+'/gc'})
    assert r.returncode==0,(a,r.stderr); return r.stdout.strip()
def t(x,c,*a,ok=(0,)):
    log=f'{D}/{x}-{c}.log'; open(log,'w').close(); s=time.time()
    r=subprocess.run([P,'-m','tessr',*a],cwd=cwd(x,c),capture_output=True,text=True,env=env(x,c),stdin=subprocess.DEVNULL)
    d=(time.time()-s)*1000; n=len(open(log).read().splitlines())
    if r.returncode not in ok: print('!!',x,a,r.returncode,(r.stdout+r.stderr)[:600],flush=True)
    return n,d,r.stdout
R={}
def rec(name,x,v): R.setdefault(name,{}).setdefault(x,[]).append(v[:2])
def land(x,c,m):
    git(x,c,'add','-A'); git(x,c,'commit','-qnm',m); git(x,c,'pull','-q','--no-rebase','--no-edit','origin','main') ; git(x,c,'push','-q','origin','HEAD:main')
N=int(sys.argv[1])
for x in 'no':
    for c in 'ab': t(x,c,'system','hooks',ok=(0,1,2)); t(x,c,'system','fetch'); t(x,c,'check')
for i in range(N):
    for x in ('no' if i%2 else 'on'):
        rec('check, level',x,t(x,'a','check'))
        rec('mint adr --plan, level',x,t(x,'a','mint','kb-guide',f'Plan {i}','--plan'))
        rec('mint adr, level, first after a landing',x,t(x,'a','mint','kb-guide',f'Cost one {i}'))
        rec('mint adr, level, nothing landed',x,t(x,'a','mint','kb-guide',f'Cost two {i}'))
        rec('check after two mints',x,t(x,'a','check',ok=(0,1)))
        land(x,'a',f'two {i}')
        rec('sync --plan, level',x,t(x,'a','sync','--plan')); rec('sync, level',x,t(x,'a','sync'))
        open(f"{cwd(x,'a')}/docs/kb-guide/loose{i}.md",'w').write(f'# Loose {i}\n')
        rec('adopt --plan',x,t(x,'a','adopt',f'docs/kb-guide/loose{i}.md','--plan')); rec('adopt',x,t(x,'a','adopt',f'docs/kb-guide/loose{i}.md'))
        land(x,'a',f'loose {i}')
        # not level: b mints and lands, a acts
        def other(k):
            git(x,'b','pull','-q','--no-rebase','--no-edit','origin','main'); t(x,'b','mint','kb-guide',f'Other {k} {i}'); land(x,'b',f'other {k} {i}')
        other('c'); rec('check, NOT level',x,t(x,'a','check'))
        rec('mint adr, NOT level',x,t(x,'a','mint','kb-guide',f'Behind {i}')); land(x,'a',f'behind {i}')
        other('s'); rec('sync, NOT level',x,t(x,'a','sync'))
        other('a'); open(f"{cwd(x,'a')}/docs/kb-guide/far{i}.md",'w').write(f'# Far {i}\n'); rec('adopt, NOT level',x,t(x,'a','adopt',f'docs/kb-guide/far{i}.md')); land(x,'a',f'far {i}')
        # draft
        git(x,'a','checkout','-q','-b',f'd{i}'); t(x,'a','draft','start'); 
        for k in range(2): t(x,'a','mint','kb-guide',f'Drafted {i} {k}')
        git(x,'a','add','-A'); git(x,'a','commit','-qnm','d')
        v=t(x,'a','draft','stop','--plan'); rec('draft stop --plan, level',x,v)
        other('d'); v=t(x,'a','draft','stop','--plan'); rec('draft stop --plan, NOT level',x,v)
        g=[l.split()[-1] for l in v[2].splitlines() if l.startswith('digest')][0]
        v=t(x,'a','draft','stop','--digest',g); rec('draft stop --digest',x,v)
        land(x,'a',f'validated {i}'); git(x,'a','checkout','-q','main'); git(x,'a','pull','-q','--no-rebase','origin','main')
    print('round',i,flush=True)
for k,v in R.items():
    f=lambda x:f"{st.median(a for a,_ in v[x]):.0f} [{min(a for a,_ in v[x])}-{max(a for a,_ in v[x])}] {st.median(b for _,b in v[x]):.0f} ms"
    print(f'{k:42} main {f("o"):28} new {f("n")}')
for x in 'no':
    for c in 'ab': t(x,c,'system','engine','stop')
