from at import *
import signal
def heavy(label,build,kw,at,act):
    world=new()
    try:
        sc=cited(world,[]); build(world,sc,**kw); world.tessr(sc.priv,'check'); before=(sc.priv/CITING).read_text()
        p=spawn(world,sc,'fix'); time.sleep(at); t=time.time()
        if act=='stop': r=world.tessr(sc.priv,'system','engine','stop'); print('##',label,'stop answered',r.code,round(time.time()-t,1),r.out.strip(),r.err[:300])
        if act=='kill':
            e=[x for x,c in procs(world) if 'tessr' in c and 'engine' in c and x!=p.pid]; [os.kill(x,9) for x in e]; print('##',label,'killed',e)
        try: o=p.communicate(timeout=100); print('   fix ended',round(time.time()-t,1),p.returncode,o[0][:200],o[1][:330])
        except subprocess.TimeoutExpired: print('   fix unanswered 100 s later')
        t=time.time(); m=world.tessr(sc.priv,'mint','adr','N'); print('   mint',m.code,round(time.time()-t,1),m.err[:200])
        write_lf(sc.priv/CITING,before) ; time.sleep(1); print('   gits left',[c[:80] for _,c in procs(world) if 'histories' in c],'notes same',(sc.priv/CITING).read_text()==before)
        d=fh.git_dir(world,sc.priv)/HISTORIES; print('   histories',[x.name for x in d.iterdir()] if d.exists() else None,flush=True)
        if act=='kill' and 'small' in label: r=world.tessr(sc.priv,'fix'); print('   again',r.code,r.out[:100],[x.name for x in d.iterdir()] if d.exists() else None)
    finally:
        for p,c in procs(world):
            if 'tessr' in c and os.path.exists(f'/proc/{p}'): os.kill(p,9)
        try: world.stop_all()
        except BaseException as e: print('!! stop',str(e)[:200])
if __name__=='__main__':
    heavy('compare folders',FO,dict(n=500000),4,'stop')
    heavy('small kill in compare',FO,dict(n=200000),3.5,'kill')
    heavy('deep folders',DP,dict(depth=1500),4,'stop')
    heavy('parse 8 MB of short lines',PL,dict(kind=0),4,'stop')
