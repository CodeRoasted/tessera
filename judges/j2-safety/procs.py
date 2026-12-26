from cost import *
world=new()
try:
    sc=cited(world,[MOVED],notes="See pub::@-1.3 and pub::@-1.\n"*300); d=world.root/'b'; d.mkdir(); real=shutil.which('git',path=world.env['PATH'])
    (d/'git').write_text(f'#!/bin/bash\necho x >> {d}/n\nexec {real} "$@"\n'); (d/'git').chmod(0o755); world.env['PATH']=path_first(d,world.env['PATH'])
    for name,src in (('main',M),('branch',R))*2:
        t(world,sc,src,'system','engine','stop'); t(world,sc,src,'check'); t(world,sc,src,'fix')
        for cmd in ('fix','check'):
            v=[]; 
            for _ in range(5): (d/'n').write_text(''); s,r=t(world,sc,src,cmd); v.append(s); n=len((d/'n').read_text().split())
            print(name,cmd,'median %.2f s'%statistics.median(v),n,'gits',r.returncode,r.stdout[:60].strip())
finally: world.stop_all()
