"""signed commits, log.showSignature in each place git reads it, cold; log.follow with a File registry whose file was renamed"""
from w import *; import subprocess
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n[registries.dec.document]\nkind = "markdown"\n[[registries.dec.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
w=world()
g=w.root/'gpg'; g.write_text('#!/bin/sh\ncase "$*" in *--verify*) echo "[GNUPG:] GOODSIG 1234567890ABCDEF Jo <a@b>"; echo "gpg: Good signature" >&2;; *) cat >/dev/null; printf -- "-----BEGIN PGP SIGNATURE-----\\n\\nabc\\n-----END PGP SIGNATURE-----\\n"; echo "[GNUPG:] SIG_CREATED D 1 8 00 1 X" >&2;; esac\n'); g.chmod(0o755)
for k,v in (('gpg.program',str(g)),('commit.gpgsign','true'),('user.signingkey','X')): w.git(w.root,'config','--file',str(w.root/'home/.gitconfig'),k,v)
bare=w.seeded_remote(CONF,{'docs/dec/DEC-1.md':'# One\n\n## 1. First\n\naa\n\n## 2. Two\n\nbb\n','a.md':'See DEC-1.1.\n'}); repo=w.clone(bare,'c')
w.tessr(repo,'setup','converge'); w.tessr(repo,'setup','hooks')
(repo/'docs/dec/DEC-1.md').write_text('# One\n\n## 1. Other\n\nccc\n\n## 2. First\n\naa\n'); w.git(repo,'add','-A'); w.git(repo,'commit','-q','--no-verify','-m','x'); w.git(repo,'push','-q','origin','HEAD:main')
print(w.git(repo,'log','--show-signature','-1')[:200])
def chk(n,env=None):
    cold(w,repo); r=w.tessr(repo,'check','--json',env=env); print('##',n,'exit',r.code, errs(r) if r.out else (r.out+r.err)[:200], (r.out+r.err)[:0]); return r.out
ref=chk('none')
S='log.showSignature'
w.git(repo,'config',S,'true'); print(chk('.git/config')==ref); w.git(repo,'config','--unset',S)
print(chk('GIT_CONFIG_COUNT',{'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':S,'GIT_CONFIG_VALUE_0':'true'})==ref)
print(chk('GIT_CONFIG_PARAMETERS',{'GIT_CONFIG_PARAMETERS':"'log.showsignature'='true'"})==ref)
for a in ((),('-c',S+'=true')):
    cold(w,repo); (repo/'a.md').write_text('See DEC-1.1.\n\nMore.\n'); w.git(repo,'add','-A')
    p=subprocess.run(['git',*a,'commit','-m','y'],cwd=repo,env=w.env,capture_output=True,text=True); print('$ git',*a,'commit ->',p.returncode,(p.stdout+p.stderr)[:1500]); 
    print('check after, warm:',errs(w.tessr(repo,'check','--json')))
    if not p.returncode: w.git(repo,'reset','-q','--hard','HEAD~1')
drop(w)
