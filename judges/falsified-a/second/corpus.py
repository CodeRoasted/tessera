import subprocess,sys,json
from tessr.documents import markdown as M
fs=subprocess.run("find / -xdev \\( -path /proc -o -path /home/user/lab -o -path /home/user/wt \\) -prune -o -name '*.md' -type f -print0 | xargs -0 grep -lE '^(<<<<<<<|>>>>>>>|=======$)' ",shell=True,capture_output=True,text=True).stdout.split('\n')
r={}
for f in fs:
    if f: 
        try: r[f]=M.parse(open(f,'rb').read(),tables=True).conflicts
        except Exception as x: r[f]=str(x)
print(len(r),'files with a marker line;',{f:g for f,g in r.items() if g})
