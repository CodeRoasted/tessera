from h import *
from support.scopes import CITING
class Sh:
    """holds: 'h:<n>' the n-th history git; 'a:<n>' the n-th git after the last fetch-bearing read ended (none of the history); 'j:<n>' the n-th git before any history"""
    def __init__(s,world,sc):
        s.d=d=world.root/'sh'; (d/'bin').mkdir(parents=True); real=shutil.which('git',path=world.env['PATH'])
        (d/'bin/git').write_text(f'''#!/bin/bash
k=o; case "$* $PWD $GIT_DIR" in *tessera/histories*) k=h;; esac
exec 9>>{d}/lk; flock 9
if [ -f {d}/on ]; then
 if [ $k = h ]; then echo x >> {d}/nh; c="h:$(wc -l < {d}/nh)"; elif [ -f {d}/nh ]; then echo x >> {d}/na; c="a:$(wc -l < {d}/na)"; else echo x >> {d}/nj; c="j:$(wc -l < {d}/nj)"; fi
 echo "$(date +%s.%N) $c $$ $*" >> {d}/log
fi
flock -u 9; exec 9>&-
if [ -f {d}/on ] && [ "$c" = "$(cat {d}/hold 2>/dev/null)" ]; then : > {d}/held; while [ ! -f {d}/go ]; do /bin/sleep 0.05; done; fi
exec {real} "$@"
'''); (d/'bin/git').chmod(0o755)
        ok(world.tessr(sc.priv,'system','engine','stop'),'stop'); world.env['PATH']=path_first(d/'bin',world.env['PATH']); world.tessr(sc.priv,'check')
    def arm(s,hold=''):
        for n in ('nh','na','nj','log','held','go','on','hold'): (s.d/n).unlink(missing_ok=True)
        (s.d/'hold').write_text(hold); (s.d/'on').write_text('')
    def held(s,t=20):
        e=time.time()+t
        while not (s.d/'held').exists():
            if time.time()>e: return False
            time.sleep(0.02)
        return True
    def go(s): (s.d/'go').write_text('')
    def log(s): return (s.d/'log').read_text().splitlines()
def setup(world,local=True):
    sc=cited(world,[MOVED])
    if local:   # a local citation stale too: priv renames nothing; use a moved local section
        world.git(sc.priv,'config','core.hooksPath',os.devnull)
        d=next(p for p in (sc.priv/'docs/adr').glob('*.md')) if (sc.priv/'docs/adr').exists() else None
        return sc,d
    return sc,None
if __name__=='__main__':
    world=new()
    try:
        sc,d=setup(world); print(d, d and d.read_text()[:300]); print((sc.priv/CITING).read_text(), (sc.priv/CONFIGURATION).read_text()[:800])
        sh=Sh(world,sc); sh.arm(); r=world.tessr(sc.priv,'fix','--plan'); print(r.code,r.out[-300:]); print('\n'.join(l[31:190] for l in sh.log()))
    finally: world.stop_all()
