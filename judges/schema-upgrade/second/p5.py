from sh import *
def go(tag,prep,bin,extra=1):
    print('####',tag)
    r=R('p5',reg('spec','SPEC','docs/spec')+('\n[citations]\nexclude = ["fix/**"]\nhistory=["CH.md"]\n' if extra else ''),{'README.md':'# x\n'}|({'fix/a.md':'SPEC-99\n','CH.md':'SPEC-88\n'} if extra else {})); r('tessr mint spec One',q=1); r.save('one'); 
    prep(r); good=r.r(C); r.w(C,good.replace('counter_start = 1','counter_start = 1\nbogus = 2')); r.save('bad',nv=1)
    r.w(C,good); r('tessr check'); r('git add -A; git commit -m repair'); r.stop()
def bumped(r): r.b='new'; r.bump()
def bumped_landed(r): r.b='new'; r.bump(); r('git add -A; git commit -qm bump; git push -q origin main')
go('control: dev6, schema 14',lambda r:0,'old')
go('bump landed clean, then defect, then repair',bumped_landed,'new')
go('defect in the bump itself',bumped,'new')
go('defect in the bump itself, nothing excluded',bumped,'new',0)
