"""Scopes: exact clauses."""
from sh import *
def mk(tag):
    pub=R(tag+'pub',reg('adr','ADR','docs/adr')+num('adr'),{'README.md':'# p\n'},scope='pub'); pub('tessr mint adr One',q=1); pub.w('docs/adr/ADR-1.md','# ADR-1 — One\n\n## 2. Second\n\nThe second.\n'); pub.save('d')
    pv=R(tag+'priv',reg('notes','NOTE','docs/notes')+f'\n[scopes.pub]\nurl = "file://{pub.d}.git"\n',{'README.md':'# v\n'},scope='priv'); pv('tessr mint notes A',q=1); pv.w('docs/notes/NOTE-1.md','# NOTE-1 — A\n\nSee pub::ADR-1, pub::ADR-1.2 and pub::ADR-9.\n'); pv.save('c',nv=1); return pub,pv
print('### citing first, bad id'); pub,pv=mk('s'); pv('tessr system fetch; tessr check'); pv.b='new'; pv.bump(); pv('tessr check'); pv.save('bump',nv=1); pv('tessr check'); pv('tessr resolve pub::ADR-9'); pv('tessr brief pub::ADR-1')
print('### pub upgrades first; dev6 fetches; then priv upgrades (outlived)')
pub,pv=mk('t'); pv('tessr system fetch',q=1); pub.b='new'; pub.bump(); pub.save('bump'); pv('tessr system fetch'); pv('tessr check'); pv.b='new'; pv('tessr check'); pv.bump(); pv('tessr check --tree staged',q=2); pv('git add -A; git commit --no-verify -qm bump; git push -q origin main'); pv('tessr check'); pv('tessr check --json | head -c 1200')
print('### same, url unreachable'); pub,pv=mk('u'); pv('tessr system fetch',q=1); pub.b='new'; pub.bump(); pub.save('bump'); pv('tessr system fetch',q=2); pv.b='new'; pv.bump(); pv.save('bump',nv=1); shutil.move(str(pub.d)+'.git',str(pub.d)+'.gone'); pv('tessr check'); pv('tessr resolve pub::ADR-1.2'); pv('tessr brief pub::ADR-1'); shutil.rmtree(str(pub.d)+'.gone')
print('### pub at 16; mcp doors'); pub,pv=mk('w'); pv.b='new'; pv.bump(); pv.save('b',nv=1); pub.bump(16); pub.save('16',nv=1); pv('tessr system fetch'); pv('tessr check'); pv('tessr sync'); pv('tessr resolve pub::ADR-1')
for x in (pub,pv): x.stop()
