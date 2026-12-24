"""A guide shows one conflict; both sides change the fence's language and the shown first marker; merge, stage, commit through the hook."""
from w import *; import subprocess
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n'
h='# Merging\n\nA conflict looks like this:\n\n```%s\n<<<<<<< %s\nport = 80\n=======\nport = 90\n>>>>>>> feature\n```\n\nKeep what each side means.\n'
for style in ('merge','diff3','zdiff3'):
    w=world(); bare=w.seeded_remote(CONF,{}); repo=w.clone(bare,'c')
    w.tessr(repo,'setup','converge'); w.tessr(repo,'setup','hooks'); w.git(repo,'config','merge.conflictStyle',style)
    def g(*a,q=0):
        p=subprocess.run(['git',*a],cwd=repo,env=w.env,capture_output=True,text=True)
        if not q: print('$ git',*a,'->',p.returncode); print((p.stdout+p.stderr)[-1500:])
        return p
    def c(l,m): (repo/'merging.md').write_text(h%(l,m)); g('add','-A',q=1); assert g('commit','-qm',l,q=1).returncode==0
    c('text','HEAD'); g('checkout','-qb','side',q=1); c('console','yours'); g('checkout','-q','main',q=1); c('diff','main')
    print('=====',style); g('merge','side'); g('add','merging.md'); r=w.tessr(repo,'check','--tree','staged'); print('tessr check --tree staged: exit',r.code,r.out,r.err)
    g('commit','--no-edit'); g('show','HEAD:merging.md'); drop(w)
