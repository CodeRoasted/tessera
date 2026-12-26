import sys, os, time, shutil, statistics, subprocess
from pathlib import Path
J=Path('/tmp/claude-0/s/575538055764/scratchpad/judge-safety'); sys.path[:0]=[str(J/'repo-y/tests'),str(J/'repo-y/src')]
from support.world import World, write_lf, path_first
from support.scopes import *
from support.view import ok
from support import foreign_history as fh
root=J/'w'; shutil.rmtree(root,ignore_errors=True); (root/'r').mkdir(parents=True); (root/'t').mkdir()
world=World(root/'r',root/'t')
note=(J/'cost/priv/docs/notes.md').read_text()
priv=initialised(world, world.bare('priv.git'), 'priv-clone'); ok(world.tessr(priv,'mint','adr','Own'),'mint')
configured(world, priv, f'\n[scopes.tes]\nurl = "{J}/cost/tes.git"\n','cites'); landed(world, priv, {CITING: note}, 'notes')
b=root/'bin'; b.mkdir(); (b/'git').write_text(f'#!/bin/bash\necho "$(date +%s.%N) $*" >> {root}/n\nexec /usr/bin/git "$@"\n'); (b/'git').chmod(0o755)
world.tessr(priv,'system','engine','stop'); world.env['PATH']=path_first(b,world.env['PATH'])
def t(*a,src='repo'):
    (root/'n').write_text(''); s=time.time(); r=subprocess.run([sys.executable,'-m','tessr',*a],cwd=priv,env={**world.env,'PYTHONPATH':str(J/src/'src')},capture_output=True,text=True); return time.time()-s,(root/'n').read_text().splitlines(),r
try:
    f=t('system','fetch'); print('fetch %.1f'%f[0], f[2].returncode)
    for src in sys.argv[1:] or ['repo']:
        t('system','engine','stop',src=src); t('check',src=src)
        c=[t('check',src=src) for _ in range(3)]; print(src,'check',['%.2f'%x[0] for x in c],len(c[0][1]))
        for i in range(4):
            d,n,r=t('fix','--plan',src=src); print(src,'fix --plan %.2fs %d gits, %d in histories, exit %d'%(d,len(n),sum('histories' in l for l in n),r.returncode),[l for l in r.stdout.splitlines() if l.startswith('fix:')],r.stderr[:400],flush=True)
        if src=='repo' or 'repo' in src:
            t0=float(n[0].split()[0]); print('\n'.join('  %.2f %s'%(float(l.split()[0])-t0,' '.join(l.split()[3:])[:110]) for l in n if 'histories' in l or 'entries' in l))
finally: world.stop_all()
