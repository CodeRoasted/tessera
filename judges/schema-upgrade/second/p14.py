from sh import *
from p2 import base,H
def follow(r,tag):
    r('tessr check',q=2); ns=list(dict.fromkeys(re.findall(r'^\s*next: (.*)$',r.o,re.M))); print('##',tag,'exit',r.rc,re.findall(r'(E-[A-Z-]+|notice\[\w+\])',r.o)[:4])
    for n in ns:
        m=re.search(r'(?:^|: )(tessr [^;]*)',n)
        print('   next:',n)
        if m and '<' not in m[1]: r(m[1],q=2); print('     ran:',m[1],'->',r.rc,'|',' / '.join(r.o.splitlines()[:2])[:230], '| next:',re.findall(r'next: (.*)',r.o)[:1])
        m2=re.search(r'; [^;]*: (tessr [^;]*)$',n)
        if m2 and m2[1]!=(m and m[1]) and '<' not in m2[1]: r(m2[1],q=2); print('     ran:',m2[1],'->',r.rc,'|',' / '.join(r.o.splitlines()[:2])[:230])
def case(tag,f,**k):
    for when in ('dev6, no bump','new, bump waiting'):
        r=base('w14',**k)
        if when[0]=='n': r.b='new'; r.bump()
        f(r); follow(r,f'{tag} [{when}]'); r.stop()
case('file deleted',lambda r:(r.d/'docs/spec/SPEC-1.md').unlink())
case('file moved and rewritten',lambda r:(r.w('docs/spec/other.md','# whole other\n\nq\n'),(r.d/'docs/spec/SPEC-1.md').unlink()))
case('loose file',lambda r:r.w('docs/spec/loose.md','# L\n'))
case('cites a provisional id',lambda r:r.w('README.md','SPEC-draft-abcdef-1\n'))
case('id above the counter',lambda r:r.w('README.md','SPEC-9\n'))
case('section moved to another entry',lambda r:(r.w('docs/spec/SPEC-2.md','# SPEC-2 — Two\n\n## 1. Errors\n\nThe errors it raises.\n'),r.w('docs/spec/SPEC-1.md','# SPEC-1 — One\n\n## 2. Limits\n\nThe limits it keeps.\n')))
case('new name in a glossary, by hand',lambda r:r.w('docs/g.md','| Name | Aliases | Meaning |\n|---|---|---|\n| Foo | | x |\n'),extra='\n[global]\nkey = "lexicon"\nprefix = "TERM"\ntitle = "Lexicon"\nfiles = ["docs/g.md"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Aliases"\n')
case('duplicate id file',lambda r:r.w('docs/spec/SPEC-1-copy.md',r.r('docs/spec/SPEC-1.md')))
case('conflict in number',lambda r:r.w('docs/spec/SPEC-7.md','# SPEC-7 — Seven\n'))
