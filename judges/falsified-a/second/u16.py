exec(open('envs.py').read().split("ref=chk()")[0]); import re
def cm(*a):
    cold(w,repo); w.git(repo,'reset','-q','--hard'); (repo/'a.md').write_text('See DEC-1.1.\n\nMore.\n'); w.git(repo,'add','-A'); p=sh('git',*a,'commit','-m','y'); return p.returncode,re.sub(rb'staged \w+','',b'') or p.stdout+p.stderr
r=cm(); print('refused by git commit',r[0],r[1][:150])
for a in (('-c','i18n.logOutputEncoding=UTF-16'),('-c','log.showSignature=true'),('-c','log.diffMerges=off'),('-c','i18n.commitEncoding=ISO-8859-1'),('--literal-pathspecs',),('--glob-pathspecs',),('--noglob-pathspecs',),('--icase-pathspecs',),('--literal-pathspecs','-c','log.showSignature=true')): x=cm(*a); print(a,x==r)
drop(w)
