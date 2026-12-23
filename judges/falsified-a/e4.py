from w import *; exec(open('e2.py').read().split("import sys\nfor s in")[0].split('subprocess\n',1)[1]); import subprocess
for v in ('GIT_GLOB_PATHSPECS','GIT_NOGLOB_PATHSPECS','GIT_ICASE_PATHSPECS','GIT_LITERAL_PATHSPECS'):
    cold(w,repo); r=w.tessr(repo,'check',env={v:'1'}); t=r.out+r.err; print('##',v,r.code,t[:200],'...',t[-500:])
drop(w)
