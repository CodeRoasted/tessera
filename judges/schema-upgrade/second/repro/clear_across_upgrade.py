"""C2: python3 clear_across_upgrade.py [bin folder of the build]. Exit 1 while the defect stands.
`tessr setup clear` first run with dev6, landed; the second run's plan with dev6 and with the build, on the same history."""
from sh import *
if len(sys.argv)>1: BINS['new']=str(Path(sys.argv[1]).resolve())
r=R('repro2',reg('spec','SPEC','docs/spec'),{'README.md':'# x\n'}); r('tessr mint spec One',q=1); r.save('one')
d=re.search(r'digest (\w+)',r('tessr setup clear --plan',q=1))[1]; r(f'tessr setup clear --confirm repro2 --digest {d}')
r('git commit -q -m "Clear Tessera" && git push -q origin main',q=1)
plans={}
for b in ('old','new'): r.b=b; plans[b]=[re.sub(r'digest \w+','digest',l) for l in r('tessr setup clear --plan').splitlines()]
r.stop(); lost=[l for l in plans['old'] if l not in plans['new'] and not l.strip().startswith('digest')]
print('lines of the dev6 plan the build leaves out:',*lost,sep='\n  '); sys.exit(bool(lost))
