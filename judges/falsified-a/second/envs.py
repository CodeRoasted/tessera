"""envs.py -- user settings through a fetch, malformed parameters, aliases, nested calls, both ways at once; SRC_TREE and OLDGIT choose code and git"""
from w import *; import subprocess,os
OG=os.environ.get('OLDGIT')
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n[registries.dec.document]\nkind = "markdown"\n[[registries.dec.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
w=world()
if OG: w.env['PATH']=OG+':'+w.env['PATH']
g=w.root/'gpg'; g.write_text('#!/bin/sh\ncase "$*" in *--verify*) echo "[GNUPG:] GOODSIG 1234567890ABCDEF Jo <a@b>"; echo "gpg: Good signature" >&2;; *) cat >/dev/null; printf -- "-----BEGIN PGP SIGNATURE-----\\n\\nabc\\n-----END PGP SIGNATURE-----\\n"; printf "\\n[GNUPG:] SIG_CREATED D 1 8 00 1 X\\n" >&2;; esac\n'); g.chmod(0o755)
for k,v in (('gpg.program',str(g)),('commit.gpgsign','true'),('user.signingkey','X'),('user.name','José Ünï')): w.git(w.root,'config','--file',str(w.root/'home/.gitconfig'),k,v)
bare=w.seeded_remote(CONF,{'docs/dec/DEC-1.md':'# One\n\n## 1. First\n\naa\n\n## 2. Two\n\nbb\n','a.md':'See DEC-1.1.\n'}); repo=w.clone(bare,'c')
w.tessr(repo,'setup','converge'); w.tessr(repo,'setup','hooks')
def sh(*a,env=None,cwd=None): return subprocess.run(a,cwd=cwd or repo,env={**w.env,**(env or {})},capture_output=True)
print(sh('git','--version').stdout.decode().strip())
(repo/'docs/dec/DEC-1.md').write_text('# One\n\n## 1. Other\n\nccc\n\n## 2. Two\n\nbb\n'); w.git(repo,'add','-A')
sh('git','-c','i18n.commitEncoding=ISO-8859-1','commit','-q','--no-verify','-m','caf\xe9'.encode('latin1')); print('encoding header',b'encoding ISO-8859-1' in sh('git','cat-file','-p','HEAD').stdout); w.git(repo,'push','-q','origin','HEAD:main')
def chk(env=None,pre=(),warm=False):
    if not warm: cold(w,repo)
    p=sh('git',*pre,'-c','alias.jj=!tessr check --json','jj',env=env) if pre else sh('tessr','check','--json',env=env)
    return p.returncode,p.stdout,p.stderr
ref=chk(); print('ref',ref[0],[ (e['code'],e['message'][:110]) for e in json.loads(ref[1])['errors']])
n=bad=0
def eq(name,env=None,pre=(),**k):
    global n,bad
    r=chk(env,pre,**k); n+=1
    if r[:2]!=ref[:2]: bad+=1; print('DIFF',name,r[0],(r[1]+r[2])[:330])
S='log.showSignature=true';CP='GIT_CONFIG_PARAMETERS';cnt=lambda *s:{'GIT_CONFIG_COUNT':str(len(s)),**{f'GIT_CONFIG_{a}_{i}':x.split('=',1)[b] for i,x in enumerate(s) for b,a in enumerate(('KEY','VALUE'))}}
ALL=[S,'log.diffMerges=off','log.diffMerges=combined','i18n.logOutputEncoding=ISO-8859-1','i18n.logOutputEncoding=UTF-16','i18n.commitEncoding=ISO-8859-1']
for s in ALL:
    for warm in (0,1): eq('alias '+s,pre=('-c',s),warm=warm); eq('count '+s,cnt(s),warm=warm)
eq('all at once',cnt(*ALL),tuple(x for s in ALL for x in('-c',s)))
eq('modes + settings',{**cnt(*ALL),'GIT_LITERAL_PATHSPECS':'1','GIT_GLOB_PATHSPECS':'1'}); eq('two exclusive modes',{'GIT_GLOB_PATHSPECS':'1','GIT_NOGLOB_PATHSPECS':'1'})
eq('mode alias',pre=('--literal-pathspecs',)); eq('mode alias nested',pre=('--icase-pathspecs','-c',S,'-c','alias.in=!git -c log.diffMerges=off jj','-c','alias.jj=!tessr check --json','in') if 0 else ('--icase-pathspecs','-c',S))
eq('old format',{CP:"'log.showsignature=true'"}); eq('valueless',{CP:"'log.showsignature'"}); eq('blanks',{CP:"   "}); eq('empty',{CP:""}); eq('trailing blank',{CP:"'a.b'='c'  "}); eq('quote',{CP:"'a.b'='it'\\''s'"}); eq('config-env',{'V':'true'},('--config-env=log.showSignature=V',))
eq('newline',{CP:"'a.b'='x\ny'"})
print('verdict cases',n,'differ',bad)
for name,env,pre in (('malformed',{CP:'garbage'},()),('malformed quote',{CP:"'a.b"},()),('signature garbage',{},('-c','log.showSignature=maybe')),('diffMerges xyz',{},('-c','log.diffMerges=xyz')),('encoding nonsense',{},('-c','i18n.logOutputEncoding=nonsense')),('COUNT abc',{'GIT_CONFIG_COUNT':'abc'},())):
    r=chk(env,pre); print('REJECTED VALUE',name,'same as ref' if r[:2]==ref[:2] else (r[0],(r[1]+r[2])[:260]))
# user settings to a fetch
cold(w,repo); url=w.git(repo,'config','remote.origin.url')
log=w.root/'ran'; ssh=w.root/'myssh'; ssh.write_text(f'#!/bin/sh\necho "$@" >> {log}\nexit 1\n'); ssh.chmod(0o755)
def fetch(name,s,remote,test):
    for way in ('-c','count','-c warm'):
        w.git(repo,'config','remote.origin.url',url); cold(w,repo)
        if 'warm' in way: chk(warm=True)
        w.git(repo,'config','remote.origin.url',remote); log.unlink(missing_ok=True)
        p=sh('git','-c',s,'-c','alias.ff=!tessr system fetch','ff') if way!='count' else sh('tessr','system','fetch',env=cnt(s))
        print('FETCH',name,way,'exit',p.returncode,test(p))
fetch('core.sshCommand','core.sshCommand='+str(ssh),'ssh://nowhere.invalid/x.git',lambda p:'command ran '+str(log.exists()))
fetch('url.insteadOf',f'url.{url}.insteadOf=zz:repo','zz:repo',lambda p:(p.stdout+p.stderr)[:90])
import threading,http.server
hits=[]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s): hits.append(s.path); s.send_response(401); s.send_header('WWW-Authenticate','Basic realm="t"'); s.send_header('Content-Length','0'); s.end_headers()
    def log_message(*a): pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); P=srv.server_address[1]
for k in list(w.env):
    if k.lower() in('no_proxy','http_proxy','https_proxy','all_proxy'): w.env.pop(k)
fetch('credential.helper',f'credential.helper=!f(){{ echo asked >> {log}; }}; f',f'http://127.0.0.1:{P}/r.git',lambda p:'helper asked '+str(log.exists()))
def hp(p): r=[h for h in hits if 'proxied.invalid' in h]; hits.clear(); return 'proxy used '+str(bool(r))
hits.clear(); fetch('http.proxy',f'http.proxy=http://127.0.0.1:{P}','http://proxied.invalid/r.git',hp)
w.git(repo,'config','remote.origin.url',url)
r=sh('git','-c','safe.directory=/nowhere','-c','alias.ff=!git config --get-all safe.directory; tessr system fetch','ff'); print('safe.directory',r.returncode,r.stdout[:80])
drop(w)
