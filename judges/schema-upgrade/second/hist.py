"""A landed, never converged registry whose history gives NOTE-1 to two documents; then the bump."""
from sh import *
remote=len(sys.argv)<2
r=R('hist%d'%remote,reg('spec','SPEC','docs/spec'),{'README.md':'# x\n','docs/note/NOTE-1.md':'# NOTE-1 — One\n\nThe first document speaks of retries and clients.\n'},remote=remote)
r('git rm -q docs/note/NOTE-1.md',q=1); r.w('docs/note/NOTE-2.md','# NOTE-2 — Two\n\nT.\n'); r.save('gone',nv=1)
r.w('docs/note/NOTE-1.md','# NOTE-1 — Palette\n\nAnother document, on colours, orange and blue shades entirely.\n'); r.save('again',nv=1)
r.w(C,r.r(C)+reg('note','NOTE','docs/note')); r('git add -A; git commit -m declare'); r('git commit -qnm declare'+(' ; git push -q origin HEAD:main' if remote else ''),q=2); r('tessr check --tree default')
hz=re.search(r'tessr setup horizon \w+',r.o)
r.b='new'; r.bump(); t=r.r(C); r('git add -A; git commit -qm bump'); print('NEXT',re.findall('next: (.*)',r.o))
m=re.search(r'tessr setup horizon (\w+)',r.o)
if m:
    r(m[0]); r.w(C,r.r(C) if 'start' in r.r(C) else t+f'\n[horizon]\nstart = "{m[1]}"\n'); r('git add -A; git commit -qm both'); print('NEXT',re.findall('next: (.*)',r.o)); r.w(C,t)
r('mkdir -p ../keep; mv docs/note/NOTE-1.md ../keep/; git add -A; git commit -qm bump-without-NOTE-1'); rc=r.rc
if rc: r('mv docs/note ../keep/; git add -A; git commit -qm bump-without-folder'); 
if r.rc: r('mv ../keep/note docs/; mv ../keep/NOTE-1.md docs/note/; git add -A'); 
r('tessr explain E-HISTORY-NUMBER'); r('git status --short'); r.stop()
