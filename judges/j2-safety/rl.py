from mem import *
def limited(world,mb):
    b=world.root/'rl'; b.mkdir(); real=shutil.which('git',path=world.env['PATH'])
    (b/'git').write_text(f'''#!/bin/bash
case "$*" in *tessera/histories*) exec prlimit --data={mb<<20} {real} "$@";; esac
exec {real} "$@"
'''); (b/'git').chmod(0o755); world.env['PATH']=path_first(b,world.env['PATH'])
for mb,n,kw in ((256,'T',dict(w=4,depth=10,name=250)),(256,'T',dict(w=16,depth=5,name=220)),(256,'B',dict(P=1000,N=2000))):
    world=new()
    try: sc=cited(world,[]); limited(world,mb); globals()[n](world,sc,**kw); fix(world,sc,label=f'{n} {kw} RLIMIT_DATA {mb}MB')
    finally: world.stop_all()
