from stop2 import *
world=new()
try:
    sc=base(world); 
    for i in range(3):
        for p,c in procs(world): print(i,p,open(f'/proc/{p}/stat').read().split()[3],c[:200])
        world.tessr(sc.priv,'system','engine','stop'); world.tessr(sc.priv,'check')
    r=world.tessr(sc.priv,'check','--json'); print([ (e['code'],e.get('rewrites')) for e in json.loads(r.out)['errors']])
finally: world.stop_all()
