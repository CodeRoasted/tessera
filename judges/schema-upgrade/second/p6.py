from sh import *
for key in ('exclude = ["fix/**"]','history=["CH.md"]','debt=["CH.md"]','POLICY','SHAPE'):
    for cl in (0,1):
        ex='\n[policy]\nadopt_on_commit = true\n' if key=='POLICY' else '\n[registries.spec.shape]\nenforce = "new"\nmax_lines = 50\n' if key=='SHAPE' else f'\n[citations]\n{key}\n'
        r=R('p6',reg('spec','SPEC','docs/spec')+ex,{'README.md':'# x\n','CH.md':'# c\n','fix/a.md':'# a\n'}); r('tessr mint spec One',q=1); r.save('one')
        r.b='new'; r.bump(); good=r.r(C)
        if cl: r('git add -A; git commit -qm bump; git push -q origin main',q=1)
        r.w(C,good.replace('counter_start = 1','counter_start = 1\nbogus = 2')); r.save('bad',nv=1); r.w(C,good); o=r('tessr check',q=2); print(key,'| clean bump landed first' if cl else '| defect in the bump commit','| exit',r.rc,'|',o.splitlines()[0][:150])
        r.stop()
