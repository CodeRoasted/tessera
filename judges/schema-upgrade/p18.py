from sh import *
exec(open('p9.py').read().split("print('### citing first")[0].replace('from sh import *',''))
pub,pv=mk('g2'); 
for c in ('tessr system fetch','tessr brief pub::ADR-1.7','tessr resolve pub::nothing','tessr brief ADR-1'): pv(c)
for x in (pub,pv): x.stop()
