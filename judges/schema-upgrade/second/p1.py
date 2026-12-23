from sh import *
# repair of an oversized old Entry by dropping/rewriting a cited section, beside the bump
r=R('p1',reg('specs','SPEC','docs/specs')+num('specs'),{'README.md':'# x\n'})
r("tessr mint specs 'Old and long'",q=1)
body=''.join(f'Line {i}.\n' for i in range(1,16))
r.w('docs/specs/SPEC-1.md','# SPEC-1 — Old and long\n\n## 1. Errors\n\nThe errors it raises are these.\n\n## 2. Text\n\n'+body)
r.w('README.md','# x\n\nSee SPEC-1.1 and SPEC-1.2.\n'); r.save('docs')
r.w(C,r.r(C)+'\n[registries.specs.shape]\nenforce = "new"\nmax_lines = 12\n'); r.save('shape')
r.w('docs/specs/SPEC-1.md',r.r('docs/specs/SPEC-1.md')+''.join(f'More {i}.\n' for i in range(8))); r.save('grow')
r('tessr check --tree default')
r.b='new'; r('tessr check'); r.bump(); r('tessr check')
r.w('docs/specs/SPEC-1.md','# SPEC-1 — Old and long\n\n## 1. Faults\n\nWhat goes wrong, told in fewer words.\n\n## 2. Text\n\nLine 1.\n')
r('tessr check'); r('tessr fix'); r('tessr fix confirm --plan SPEC-1.1'); r('tessr fix confirm SPEC-1.1'); r('git status --short; cat .tessera/moves')
r('git add -A; git commit -m bump'); r.stop()
