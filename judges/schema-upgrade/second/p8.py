from sh import *
from p2 import base,H
for up in (0,1):
    H('clear in two runs, upgrade between: %d'%up)
    r=base('h2'); d=re.search(r'digest (\w+)',r('tessr setup clear --plan',q=1))[1]; r(f'tessr setup clear --confirm h2 --digest {d}')
    r('git add -A; git commit --no-verify -qm "Remove Tessera"; git push -q origin main'); 
    if up: r.b='new'
    r('tessr setup clear --plan'); r.stop()
