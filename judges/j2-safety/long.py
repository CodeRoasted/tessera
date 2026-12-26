from cost import *
import signal
world=new()
try:
    n=int(sys.argv[1]); size=int(sys.argv[2])
    big=Section(2,"t"*size,SECOND.words)
    sc=cited(world,[Step([Section(3,"t"*size,SECOND.words)],[goes(big,3)])],notes="See pub::@-1.2.\n"*n)
    for name,src in (('main',M),('branch',R)):
        t(world,sc,src,'system','engine','stop')
        for cmd in (['check'],['check','--code','E-CITE-STALE'],['fix','--plan']):
            with Sampler(world) as m: d,r=t(world,sc,src,*cmd)
            print(name,cmd,f'{d:.1f}s exit {r.returncode} engine {m.engine}MB out {len(r.stdout)} err {len(r.stderr)}',r.stderr[:200] if len(r.stderr)<3000 else '',m.killed,flush=True)
finally: world.stop_all()
