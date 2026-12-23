from sh import *
from p2 import base,H
def g():
    H('horizon declared under dev6, then upgrade; then new horizon with new build at an old commit; baseline at schema-14 commit')
    r=base('g'); r('tessr setup horizon --help'); 
    tip=r('git rev-parse HEAD',q=1).strip(); r.w(C,r.r(C)+f'\n[identity]\nbaseline = "{tip}"\n'); r.save('baseline')
    r(f'tessr setup horizon {tip} --plan'); r(f'tessr setup horizon {tip}'); r('git status --short; git diff'); r('git add -A; git commit -m horizon; git push origin main'); r('tessr setup converge'); r('tessr check --tree default')
    r.e('docs/spec/SPEC-1.md','limits it keeps','limits it keeps now'); r.save('edit')
    r.b='new'; r.bump(); r('tessr check'); r('git add -A; git commit -m bump; git push origin main'); r('tessr check --tree default'); r('tessr sync')
    r('git clone -q --depth 1 file://%s.git %s-ci; cd %s-ci; git remote set-head origin main; tessr system fetch; tessr check --tree HEAD --fetched; tessr check'%(r.d,r.d,r.d)); shutil.rmtree(str(r.d)+'-ci')
    old=r('git rev-parse HEAD~1',q=1).strip()
    r(f'tessr setup horizon {old} --plan'); 
    r.w(C,r.r(C).replace(f'baseline = "{tip}"',f'baseline = "{old}"')); r('tessr check'); 
    land=r('git rev-parse HEAD',q=1).strip(); r.w(C,r.r(C).replace(f'baseline = "{old}"',f'baseline = "{land}"')); r('tessr check'); r('git add -A; git commit -m bl; git push -q origin main'); r(f'tessr setup horizon {land}'); r('git add -A; git commit -m hz; git push -q origin main'); r('tessr setup converge; tessr check --tree default'); r.stop()
def h():
    H('setup clear across the upgrade')
    r=base('h'); o=r('tessr setup clear --plan'); m=re.search(r'(tessr setup clear --confirm.*)',o)
    if m: r(m[1].replace('<project>','h'))
    r('git status --short'); r('git add -A; git commit --no-verify -m "Remove Tessera"; git push -q origin main'); r('tessr setup clear --plan'); r.b='new'; r('tessr setup clear --plan'); r.stop()
def i():
    H('merge broken by hand resolution; repair, an excluded file holding a bad citation')
    r=base('i',extra='\n[citations]\nexclude = ["fix/**"]\n'); r.w('fix/a.md','As SPEC-1.9 says.\n'); r.w(C,r.r(C)+reg('notes','NOTE','docs/notes')); r.save('notes',nv=1); r('tessr setup converge',q=1); r('tessr check --tree default')
    r('git switch -q -c bump'); r.b='new'; r.bump(); r('git add -A; git commit -qm bump'); r.b='old'; r('git switch -q main')
    r.w('fix/b.md','x\n'); r.save('main moves'); r.b='new'
    r('git merge -q --no-ff --no-commit bump'); r.e(C,'path = "docs/notes"','path = "docs/spec"'); r('git add -A; git commit --no-verify -qm "Merge bump"; git push -q origin main'); r('tessr check')
    r.w(C,'path = "docs/notes"'.join(r.r(C).rsplit('path = "docs/spec"',1))); r('git diff'); r('tessr check'); r('git add -A; git commit -m repair'); r.stop()
def j():
    H('status debt over upgrade')
    r=base('j',extra='\n[citations]\ndebt = ["j.md"]\n'); r.w('j.md','SPEC-90 x\n'); r.save('d'); r.w('j.md','SPEC-90 x\nSPEC-91\n'); r.save('d2'); r('tessr status'); r.b='new'; r.bump(); r('git add -A; git commit -qm bump; git push -q origin main'); r('tessr status'); r.stop()
if __name__=='__main__':
    for x in sys.argv[1:]: globals()[x]()
