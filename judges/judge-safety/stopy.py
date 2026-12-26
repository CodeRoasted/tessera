exec(open('/tmp/claude-0/s/575538055764/scratchpad/judge-safety/wy.py').read().split("note=")[0])
os.environ['JOUT']=str(J/'out_stop.txt')
from support.foreign_history import *
from tests_judge import *
import threading
try:
    s=cited(world,[MOVED]); sh=BashShim(world,s); sh.hold("log"); t0=time.time()
    def run(name,*a):
        p=spawn(world,s,*a); o=p.communicate(); print('%.1f'%(time.time()-t0),name,p.returncode,o[0][-200:],o[1][:420],flush=True)
    ths=[]
    def go(d,name,*a):
        time.sleep(d); x=threading.Thread(target=run,args=(name,*a)); x.start(); ths.append(x)
    go(0,'fix','fix'); sh.wait_held(); print('held %.1f'%(time.time()-t0),fh.engine_pid(world,s.priv)); go(0.5,'stop','system','engine','stop'); go(2.5,'mint','mint','adr','B')
    while any(x.is_alive() for x in ths) and time.time()-t0<int(sys.argv[1]): time.sleep(1)
    print('%.1f'%(time.time()-t0),'alive',[x.is_alive() for x in ths], gits(world), [(round(a-t0,1),b[-30:]) for a,b in sh.log()]); print((fh.git_dir(world,s.priv)/'tessera/engine.log').read_text()[-1500:])
    sh.clear()
finally: world.stop_all()
