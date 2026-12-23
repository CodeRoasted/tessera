from sh import *
from p2 import base,H
G='\n[global]\nkey = "lexicon"\nprefix = "TERM"\ntitle = "Lexicon"\nfiles = ["docs/g.md"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Aliases"\n'
def case(tag,f,**k):
    r=base('w15',**k); f(r); r.save('red, landed without the hook',nv=1); r('tessr check',q=2); a=r.rc,re.findall(r'(E-[A-Z-]+)',r.o)[:3]
    r.b='new'; r.bump(); r('git add -A; git commit -m bump',q=2); print('##',tag,'| dev6 check',a,'| the one-line bump commit ->',r.rc); 
    if r.rc: print('   ','\n    '.join(r.o.splitlines()[:9]))
    r.stop()
case('file deleted',lambda r:(r.d/'docs/spec/SPEC-2.md').unlink())
case('cited file deleted',lambda r:(r.d/'docs/spec/SPEC-1.md').unlink())
case('file moved and rewritten',lambda r:(r.w('docs/spec/other.md','# whole other\n\nq\n'),(r.d/'docs/spec/SPEC-1.md').unlink()))
case('cites a provisional id',lambda r:r.w('README.md','SPEC-draft-abcdef-1\n'))
case('new name by hand',lambda r:r.w('docs/g.md','| Name | Aliases | Meaning |\n|---|---|---|\n| Foo | | x |\n'),extra=G)
case('draft landed',lambda r:r.w('docs/spec/SPEC-draft-abcdef-1.md','# SPEC-draft-abcdef-1 — D\n'))
case('duplicate id file',lambda r:r.w('docs/spec/SPEC-1-copy.md',r.r('docs/spec/SPEC-1.md')))
