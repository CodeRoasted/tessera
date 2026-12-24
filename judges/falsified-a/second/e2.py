"""i18n.logOutputEncoding / commitEncoding with an author named José, and an E-CITE-IDENTITY that names them"""
from w import *; import subprocess
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n[registries.dec.document]\nkind = "markdown"\n[[registries.dec.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
w=world(); bare=w.seeded_remote(CONF,{'docs/dec/DEC-1.md':'# One\n\n## 1. First\n\naa\n','a.md':'See DEC-1.1.\n'}); repo=w.clone(bare,'c')
w.tessr(repo,'setup','converge'); w.git(repo,'config','user.name','José')
(repo/'docs/dec/DEC-1.md').write_text('# One\n\n## 1. Other\n\nbb\n'); w.git(repo,'add','-A'); w.git(repo,'commit','-qm','x'); w.git(repo,'push','-q','origin','HEAD:main')
import sys
for s in ('none','i18n.logOutputEncoding=ISO-8859-1','i18n.commitEncoding=ISO-8859-1','i18n.logOutputEncoding=UTF-16'):
    k,_,v=s.partition('=')
    if v: w.git(repo,'config',k,v)
    cold(w,repo); r=w.tessr(repo,'check'); print('##',s,'exit',r.code); print((r.out+r.err)[:900])
    if v: subprocess.run(['git','config','--unset',k],cwd=repo,env=w.env)
drop(w)
