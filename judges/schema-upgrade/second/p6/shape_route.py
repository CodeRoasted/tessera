"""D: python3 shape_route.py [bin folder of the build]. Exit 1 while a next: of a shape finding, printed while the bump waits,
offers a change of the configuration that the bump may not carry. dev6 knows no other size cap of a text."""
from sh import *
if len(sys.argv)>1: BINS['new']=str(Path(sys.argv[1]).resolve())
bad=0
for cap,val in (('max_lines',12),):
    r=R('repro3',reg('specs','SPEC','docs/specs')+num('specs'),{'README.md':'# x\n'}); r("tessr mint specs Old",q=1)
    body=lambda n: '# SPEC-1 — Old\n'+''.join(f'\n## {s}. S{s}\n\n'+''.join(f'Line {i}.\n' for i in range(n)) for s in range(1,3 if n<12 else 4))
    r.w('docs/specs/SPEC-1.md',body(10)); r.save('d'); base=r.r(C)
    r.w(C,base+f'\n[registries.specs.shape]\nenforce = "new"\n{cap} = {val}\n'); r.save('shape')
    r.w('docs/specs/SPEC-1.md',body(12)); r.save('grow'); r('tessr check --tree default',q=1)
    r.b='new'; r.bump(); print('##',cap); r('git add -A; tessr check --tree staged'); n=re.findall(r'next: (.*)',r.o)
    if n and 'raise' in n[0]:
        r.w(C,r.r(C).replace(f'{cap} = {val}',f'{cap} = 9999')); r('git add -A; tessr check --tree staged')
        if r.rc: bad=1; print('REFUSED the offered route:',cap)
    r.stop()
sys.exit(bad)
