#!/bin/bash
# runtests.sh <name> <marker> <files...> : deals files over chunks of ~60 s by size, all through slot part
cd /home/user/lab/verdict2/${TREE:-full}; name=$1; mark=$2; shift 2
python3 - "$name" "$mark" "$@" <<'P'
import sys,os,subprocess
from concurrent.futures import ThreadPoolExecutor
name,mark,*files=sys.argv[1:]
L="/home/user/lab/verdict2/logs/"; N=int(os.environ.get("CH","24"))
files.sort(key=lambda f:-os.path.getsize(f)); parts=[[0,[]] for _ in range(N)]
for f in files:
    p=min(parts); p[0]+=os.path.getsize(f); p[1].append(f)
def go(i):
    if not parts[i][1]: return
    with open(f"{L}{name}-{i}.log","w") as o:
        subprocess.run(["/home/user/lab/slot","part","python3","-m","pytest","-q","--tb=short","-p","no:cacheprovider","-m",mark,*parts[i][1]],stdout=o,stderr=subprocess.STDOUT)
with ThreadPoolExecutor(int(os.environ.get("W","2"))) as ex: list(ex.map(go,range(N)))
P
