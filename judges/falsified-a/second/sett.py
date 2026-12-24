"""usage: sett.py PART PARTS -- check's JSON, cold and warm-over-a-range, and the hook, with and without each git setting."""
import sys,os,json,shutil,subprocess
from w import *
part,parts=int(sys.argv[1]),int(sys.argv[2])
only=sys.argv[3:] 
w=world()
gpg=w.root/'fakegpg'
gpg.write_text('''#!/bin/sh
case "$*" in *--verify*) echo "[GNUPG:] NEWSIG"; echo "[GNUPG:] GOODSIG 1234567890ABCDEF Jos <a@b>"; echo "[GNUPG:] VALIDSIG 1234567890ABCDEF"; echo "gpg: Signature made docs/x.md 0123456789012345678901234567890123456789" >&2;exit 0;; *) cat >/dev/null; printf -- "-----BEGIN PGP SIGNATURE-----\\n\\nabc\\n-----END PGP SIGNATURE-----\\n"; echo "[GNUPG:] SIG_CREATED D 1 8 00 1 X" >&2; exit 0;; esac
''');gpg.chmod(0o755)
for k,v in (('gpg.program',str(gpg)),('commit.gpgsign','true'),('user.signingkey','X'),('user.name','José Ünï')): w.git(w.root,'config','--file',str(w.root/'home/.gitconfig'),k,v)
CONF='''schema = 15

[project]
name = "s"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n}-{title}.md"
[registries.dec.document]
kind = "markdown"
[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1
[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"
[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
'''
def put(rel,t):
    p=repo/rel; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(t.encode())
def commit(m='c',push=True):
    w.commit_all(repo,m)
    if push: w.git(repo,'push','-q','origin','HEAD:main')
def ok(r):
    assert r.code==0,r.out+r.err; return r
sec=lambda *s:'# '+s[0]+'\n\n'+''.join(f'## {i}. {t}\n\n{b}\n\n' for i,(t,b) in enumerate(s[1:],1))
D1='docs/dec/DEC-1-one.md'
old='# Old tasks\n\nSome long preamble that makes the rename similar.\n\nMore words.\n\nYet more words of it.\n'
remote=w.seeded_remote(CONF,{D1:sec('One',('First','aa'),('Second','bb')),'docs/dec/DEC-2-two.md':sec('Two',('A','x'),('B','y'),('C','z')),
 'docs/old.md':old,'a.md':'See DEC-1.2 and DEC-1.1.\n\nDEC-2.1 DEC-2.2\n','plain/é ü.md':'See DEC-2.3.\n'},remote='origin')
repo=w.clone(remote,'clone')
# the file registry's file is a rename of another file
w.git(repo,'mv','docs/old.md','docs/tasks.md'); commit('rename to tasks')
with open(repo/'docs/tasks.md','a') as f: f.write('\n## JOB-1 — First job\n\nText.\n\n### One\n\nk\n')

rows=(repo/'docs/tasks.md').read_text(); w.git(repo,'checkout','-q','--','docs/tasks.md')
ok(w.tessr(repo,'setup','converge'))
if w.git(repo,'status','--porcelain'): commit('conv')
w.git(repo,'push','-q','origin','HEAD:main')
r=w.tessr(repo,'mint','tasks','First job'); print(r.out,r.err); 
s=(repo/'docs/tasks.md').read_text().rstrip('\n')+'\n\nText.\n\n### One\n\nk\n'; put('docs/tasks.md',s); commit('rows')
put('b.md','JOB-1.one and JOB-1 and DEC-2.2.\n'); commit('cite job')
with open(repo/'docs/tasks.md','a') as f: f.write('\n## JOB-2 — Second job\n\nText2.\n')
ok(w.tessr(repo,'sync')) if False else None
# side branch citing, then main moves
w.git(repo,'checkout','-q','-b','side'); put('side.md','Side DEC-1.2.\nSide DEC-1.1.\n'); w.git(repo,'checkout','-q','--','docs/tasks.md') ; commit('side',False)
w.git(repo,'checkout','-q','main')
w.git(repo,'rm','-q',D1); put('docs/dec/DEC-1-renamed.md',sec('One, rewritten',('First','All new.'),('Fresh','New'),('Second, longer','bb edited')))
ok(w.tessr(repo,'relink','DEC-1','docs/dec/DEC-1-renamed.md')); w.tessr(repo,'fix','renumber','DEC-1.2=DEC-1.3'); commit('move')
put('docs/dec/DEC-2-two.md',sec('Two',('B','y'),('A','x'),('Z','q'))); commit('swap')
w.git(repo,'merge','-q','--no-verify','-m','merge side','side')
# unrelated root
w.git(repo,'checkout','-q','--orphan','island'); w.git(repo,'rm','-rfq','.'); put('isle.md','Isle DEC-1.2 DEC-2.1.\n'); commit('root two',False)
w.git(repo,'checkout','-q','main'); w.git(repo,'merge','-q','--no-verify','--allow-unrelated-histories','-m','merge island','island')
w.git(repo,'push','-q','origin','HEAD:main')
ok(w.tessr(repo,'setup','hooks'))
MID=w.git(repo,'rev-parse','HEAD')
# commits after MID, an evil merge rewriting a citing line, for the warm range
w.git(repo,'checkout','-q','-b','s2'); put('other.txt','o\n'); commit('s2',False); w.git(repo,'checkout','-q','main')
w.git(repo,'merge','-q','--no-commit','--no-ff','s2'); put('side.md','Side DEC-1.2, read again.\nSide DEC-1.1.\n'); w.git(repo,'add','-A'); w.git(repo,'commit','-q','--no-verify','-m','evil')
w.git(repo,'checkout','-q','--orphan','i3'); w.git(repo,'rm','-rfq','.'); put('isle3.md','Isle3 DEC-1.2 DEC-2.1.\n'); w.git(repo,'add','-A'); w.git(repo,'commit','-q','--no-verify','-m','root three')
w.git(repo,'checkout','-q','main'); w.git(repo,'merge','-q','--no-verify','--allow-unrelated-histories','-m','merge i3','i3')
w.git(repo,'push','-q','origin','HEAD:main')
put('wt.md','untracked DEC-1.2 DEC-9\n'); 
END=w.git(repo,'rev-parse','HEAD')
def run(*a,env=None): 
    r=w.tessr(repo,*a,env=env); return (r.code,r.out)
def cleaned(x):
    return x
def battery(env,hookargs=()):
    out={}
    subprocess.run(['git','-c','i18n.logOutputEncoding=UTF-8','checkout','-q','-f','main'],cwd=repo,env=w.env); subprocess.run(['git','reset','-q','--hard',END],cwd=repo,env=w.env)
    cold(w,repo)
    for t in (('--tree','HEAD'),('--tree','worktree'),('--tree','staged')): out[t[1]]=run('check',*t,'--json',env=env)
    out['text']=run('check',env=env)
    out['status']=run('status','--json',env=env)
    out['brief']=run('brief','DEC-1.3','--json',env=env)
    # warm range
    cold(w,repo); w.git(repo,'checkout','-q',MID); run('check','--tree','HEAD','--json',env=env); w.git(repo,'checkout','-q','main')
    out['range']=run('check','--tree','HEAD','--json',env=env)
    # hook, engine started by the hook
    cold(w,repo)
    p=subprocess.run(['git',*hookargs,'commit','--allow-empty','-m','h'],cwd=repo,env={**w.env,**(env or {})},capture_output=True,text=True)
    out['hook']=(p.returncode,'\n'.join(l for l in (p.stdout+p.stderr).splitlines() if not l.startswith(('hint'))))
    h=w.git(repo,'rev-parse','HEAD')
    if h!=END: out['hook']=(p.returncode,'COMMITTED'); w.git(repo,'reset','-q','--soft',END)
    return out
ref=battery(None); ref2=battery(None)
print('ref stable:',{k:ref[k]==ref2[k] for k in ref})
print('codes:',[(e['code'],e['location']) for e in json.loads(ref['worktree'][1])['errors']], 'range=full',ref['range']==ref['HEAD'],'hook',ref['hook'][0],ref['hook'][1][:300])
if '-v' in only: print(ref['text'][1]); 
S='''log.showSignature=true log.follow=true log.diffMerges=off log.diffMerges=combined log.diffMerges=first-parent log.diffMerges=xyz log.showSignature=garbage i18n.logOutputEncoding=UTF-16 log.diffMerges=dense-combined log.diffMerges=remerge log.showRoot=false log.decorate=full log.abbrevCommit=true log.date=relative log.mailmap=false
diff.renames=copies diff.renames=false diff.noprefix=true diff.mnemonicPrefix=true diff.algorithm=patience diff.algorithm=histogram diff.indentHeuristic=false diff.orderFile=@ORDER diff.external=/bin/true diff.relative=true diff.ignoreSubmodules=all diff.context=0 diff.interHunkContext=9 diff.submodule=log diff.wordRegex=. diff.colorMoved=zebra diff.trustExitCode=true diff.autoRefreshIndex=false diff.statNameWidth=3 diff.renameLimit=1 diff.suppressBlankEmpty=true
blame.ignoreRevsFile=@IGN blame.showRoot=true blame.blankBoundary=true blame.showEmail=true blame.date=relative blame.markIgnoredLines=true blame.markUnblamableLines=true blame.coloring=highlightRecent
status.short=true status.branch=true status.renames=copies status.showUntrackedFiles=no status.relativePaths=false status.showStash=true status.submoduleSummary=true status.aheadBehind=false
core.quotePath=false core.quotePath=true core.abbrev=4 core.abbrev=40 core.pager=cat core.commentChar=; core.warnAmbiguousRefs=false core.commitGraph=false core.untrackedCache=true core.fsmonitor=false core.logAllRefUpdates=false core.useReplaceRefs=false core.checkStat=minimal core.trustctime=false core.preloadIndex=false core.whitespace=cr-at-eol
color.ui=always color.diff=always color.status=always color.grep=always color.branch=always
i18n.logOutputEncoding=ISO-8859-1 i18n.commitEncoding=ISO-8859-1 i18n.logOutputEncoding=ASCII
grep.column=true grep.lineNumber=false grep.fullName=true grep.patternType=perl grep.extendedRegexp=true
alias.log=!false alias.blame=!false alias.check=!false format.pretty=oneline pretty.x=%H rev-list.x=1 notes.displayRef=refs/notes/* core.notesRef=refs/notes/x submodule.recurse=true merge.conflictStyle=diff3 index.version=4 feature.manyFiles=true fetch.prune=true column.ui=always
interactive.singleKey=true safe.directory=* push.default=nothing versionsort.suffix=-rc tag.sort=-creatordate branch.sort=-committerdate extensions.x=1 uploadpack.hideRefs=refs/tessera transfer.hideRefs=refs/tessera
diff.md.textconv=@TC diff.md.command=/bin/true diff.md.binary=true diff.md.xfuncname=.'''.split()
E='''GIT_LITERAL_PATHSPECS=1 GIT_GLOB_PATHSPECS=1 GIT_NOGLOB_PATHSPECS=1 GIT_ICASE_PATHSPECS=1 GIT_EXTERNAL_DIFF=/bin/true GIT_DIFF_OPTS=-u0 GIT_CONFIG_COUNT=abc GIT_CONFIG_COUNT= GIT_CONFIG_COUNT=0 GIT_PAGER=false GIT_NO_REPLACE_OBJECTS=1 GIT_TRACE=1 GIT_FLUSH=1 LC_ALL=fr_FR.UTF-8 GIT_REFLOG_ACTION=x GIT_NOTES_REF=refs/notes/x GIT_ADVICE=0 GIT_DEFAULT_HASH=sha256 GIT_AUTHOR_NAME=Z GIT_ATTR_NOSYSTEM=1 GIT_PREFIX=docs/ GIT_COMMITTER_DATE=2001-01-01T00:00:00Z TZ=Asia/Tokyo GIT_REF_PARANOIA=1 GIT_TEST_DEFAULT_REF_FORMAT=files GIT_NAMESPACE=ns'''.split()
(w.root/'order').write_text('*.txt\nside.md\nb.md\n*\n'); (w.root/'ign').write_text(END+'\n')
tc=w.root/'tc'; tc.write_text('#!/bin/sh\necho x\ncat "$1"\n'); tc.chmod(0o755)
(repo/'.git/info/attributes').write_text('*.md diff=md\n')
cases=[('config',s) for s in S]+[('-c',s) for s in S if s.split('.')[0] in('log','diff','i18n','color','core','grep','status','blame')]+[('env',s) for s in E]+[('count',s) for s in ('log.showSignature=true','log.follow=true')]
attr=repo/'.git/info/attributes'
if only and only!=['-v']: cases=[c for c in cases if any(o in c[1] for o in only)]

import difflib
def apply(group):
    env={};ha=[];keys=[]
    for how,s in group:
        k,_,v=s.partition('='); v=v.replace('@ORDER',str(w.root/'order')).replace('@IGN',str(w.root/'ign')).replace('@TC',str(tc))
        if how=='config': w.git(repo,'config',k,v); keys.append(k)
        elif how=='-c': env['GIT_CONFIG_PARAMETERS']=(env.get('GIT_CONFIG_PARAMETERS','')+f" '{k}'='{v}'").strip(); ha+=['-c',f'{k}={v}']
        elif how=='count': j=int(env.get('GIT_CONFIG_COUNT','0')); env.update({'GIT_CONFIG_COUNT':str(j+1),f'GIT_CONFIG_KEY_{j}':k,f'GIT_CONFIG_VALUE_{j}':v})
        else: env[k]=v
    try: got=battery(env or None,ha)
    except Exception as x: got={a:(None,'HARNESS '+str(x)[-300:]) for a in ref}
    for k in keys: w.git(repo,'config','--unset',k)
    return got
def show(group,got,bad):
    print('DIFF',*group[0],bad); a=bad[0]
    def ls(t):
        try: return json.dumps(json.loads(t),indent=1,ensure_ascii=False).splitlines()
        except Exception: return t.splitlines()
    print('\n'.join([l[:300] for l in difflib.unified_diff(ls(ref[a][1]),ls(got[a][1]),lineterm='',n=0)][:10])); print('exits',ref[a][0],got[a][0]); sys.stdout.flush()
batteries=0
def split(g):
    global batteries
    batteries+=1; got=apply(g); bad=[a for a in ref if got[a]!=ref[a]]
    if not bad: return
    if len(g)==1: show(g,got,bad); return
    split(g[:len(g)//2]); split(g[len(g)//2:])

mine=cases[part::parts]
groups=[]
for c in mine:
    for g in groups:
        if len(g)<14 and all(x[0]==c[0] and x[1].split('=')[0]!=c[1].split('=')[0] for x in g): g.append(c); break
    else: groups.append([c])
for g in groups: split(g)
print('cases',len(mine),'groups',len(groups),'batteries',batteries)
drop(w)
