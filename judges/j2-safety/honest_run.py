from honest import *
for flat in (0,1):
    world=new()
    try:
        sc=cited(world,[]); t0=time.time(); big(world,sc,flat=flat); print('built %.0f'%(time.time()-t0)); fix(world,sc,label=f'honest flat={flat}')
        # an old document path: rename exact, so diff-tree runs on a commit that lists many files
    finally: world.stop_all()
