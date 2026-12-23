from w import *; import subprocess
CONF='schema = 15\n\n[project]\nname = "s"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "D"\ncounter_start = 1\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n'
w=world(); bare=w.seeded_remote(CONF,{'docs/dec/DEC-1.md':'# One\n','a.md':'See DEC-1.\n'}); repo=w.clone(bare,'c')
w.tessr(repo,'setup','converge'); w.tessr(repo,'setup','hooks'); w.git(repo,'add','-A'); w.git(repo,'commit','-q','--allow-empty','-m','conv'); print(w.tessr(repo,'check').out)
for a in ((),('--literal-pathspecs',),('--glob-pathspecs',)):
    cold(w,repo); (repo/'b.md').write_text(f'See DEC-1. {a}\n'); w.git(repo,'add','-A')
    p=subprocess.run(['git',*a,'commit','-m','y'],cwd=repo,env=w.env,capture_output=True,text=True); print('$ git',*a,'commit ->',p.returncode,(p.stdout+p.stderr)[:420])
    r=w.tessr(repo,'check'); print('   a plain tessr check after it:',r.code,(r.out+r.err)[:160].replace('\n',' | '))
drop(w)
