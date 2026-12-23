from sh import *
import sys
src=Path(sys.argv[1]).resolve(); BINS['wf']=str(V/'wf/bin')
class Q(R):
    def __init__(s,d,b): s.d=d; s.b=b; s.remote=False
for b in ('new','wf'):
    d=T/'q'; shutil.rmtree(d,ignore_errors=True); shutil.copytree(src,d,symlinks=True)
    for wipe in (0,1):
        if wipe: shutil.rmtree(d/'.git/tessera',ignore_errors=True)
        q=Q(d,b); q('git branch -av; git show HEAD:.tessera/registries.toml | head -30; git show HEAD~5 --stat' ,q=0 if b=='new' and not wipe else 2); q('tessr --version; tessr check --tree HEAD | grep -v "^  next"; tessr system engine stop')
