from honest import *
which=sys.argv[1]
world=new()
try:
    if which=='flat':
        sc=cited(world,[]); big(world,sc,F=int(sys.argv[2]),N=20,flat=1); fix(world,sc,label=f'flat folder of {sys.argv[2]}')
    else:
        C=J.parent/'judge-safety/cost'; note=(C/'priv/docs/notes.md').read_text()
        priv=initialised(world, world.bare('priv.git'), 'priv-clone'); ok(world.tessr(priv,'mint','adr','Own'),'mint')
        configured(world, priv, f'\n[scopes.tes]\nurl = "{C}/tes.git"\n','cites'); landed(world, priv, {CITING: note}, 'notes')
        t=time.time(); r=world.tessr(priv,'system','fetch'); print('fetch',r.code,time.time()-t)
        class sc: pass
        sc.priv=priv
        for i in range(2): fix(world,sc,'--plan',label='this project')
finally: world.stop_all()
