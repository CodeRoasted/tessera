from sh import *
exec(open('p9.py').read().split("print('### citing first")[0].replace('from sh import *',''))
pub,pv=mk('f'); pv.b='new'; pv.bump(); pv.save('b',nv=1)
for c in ('tessr system fetch','tessr check','tessr check --fetched','tessr resolve pub::nothing','tessr resolve nope::ADR-1','tessr brief pub::ADR-1.7'): pv(c)
pub.bump(16); pub.save('16',nv=1); pv('tessr system fetch'); pv('tessr check --fetched'); pub.bump(13); pub.save('13',nv=1); shutil.rmtree(pv.d/'.git/tessera/scopes',ignore_errors=True); pv('tessr system fetch'); pv('tessr check'); pub.bump(15); pub.save('15',nv=1); pv('tessr system fetch'); pv('tessr check')
for x in (pub,pv): x.stop()
