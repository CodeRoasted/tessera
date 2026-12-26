from at import *
import h; D=h.D
def one(label,prep,undo,build,kw):
    world=new()
    try:
        sc=cited(world,[]); build(world,sc,**kw); world.tessr(sc.priv,'check'); d=fh.git_dir(world,sc.priv)/'tessera'
        prep(world,sc,d); r=D(world,sc); print('##',label,r.code,r.out[:120].strip(),'|',r.err[:420].strip()); undo(world,sc,d)
        L=[l for l in log(world,sc).splitlines() if 'ended in a failure' in l]; print('   LOG',L[-1][-330:] if L else None)
        h=d/'histories'; print('   notes',(sc.priv/CITING).read_text().strip(),'| left',[x.name for x in h.iterdir()] if h.exists() else None)
        r=D(world,sc); print('   afterwards',r.code,r.out[:120].strip(),'|',r.err[:250],[x.name for x in h.iterdir()] if h.exists() else None,flush=True)
    finally: world.stop_all()
def fsize(mb):
    # a file-size limit for the engine: every write past it fails with EFBIG
    def prep(w,sc,d):
        for p,c in procs(w):
            if 'tessr' in c: subprocess.run(['prlimit','--pid',str(p),f'--fsize={mb<<20}:unlimited'],check=True)
    def undo(w,sc,d):
        for p,c in procs(w):
            if 'tessr' in c: subprocess.run(['prlimit','--pid',str(p),'--fsize=unlimited:unlimited'],check=True)
    return prep,undo
def ro():
    def prep(w,sc,d): (d/'histories').mkdir(exist_ok=True); subprocess.run(['chattr','+i',str(d/'histories')])
    def undo(w,sc,d): subprocess.run(['chattr','-i',str(d/'histories')])
    return prep,undo
one('file size limit 4 MB',*fsize(4),FO,dict(n=300000))
one('immutable histories',*ro(),MOVE:=(lambda w,sc:S(w,sc).done()),{})
