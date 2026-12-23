"""usage: prove.py MUTANTS_JSON SCRATCH COPY MUTANT_ID TEST_NODEID...   green on main, then red on the mutant, in COPY (a private copy)."""
import json, os, subprocess, sys, time
mutants, scratch, copy, mid, tests = *sys.argv[1:4], int(sys.argv[4]), sys.argv[5:]
m = next(m for m in json.load(open(mutants)) if m["id"] == mid)
path = f"{copy}/src/tessr/{m['file']}"
def go():
    p = subprocess.run([sys.executable,"-m","pytest","-q","--tb=short","-p","no:cacheprovider","--basetemp",f"{scratch}/prove-{os.path.basename(copy)}",*tests],cwd=copy,capture_output=True,text=True,errors="replace",timeout=170,env={**os.environ, "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ["PATH"]})
    return p.returncode, "\n".join([l for l in p.stdout.splitlines() if l.startswith(("E ","FAILED")) or " passed" in l or " failed" in l][-8:])
kept = open(path,"rb").read()
t = int(time.time())-5_000_000
print("main  :", *go())
try:
    open(path,"wb").write(kept[:m["start"]]+m["new"].encode()+kept[m["end"]:]); os.utime(path,(t,t))
    print("mutant:", *go())
finally:
    open(path,"wb").write(kept); os.utime(path,(t+1,t+1))
    print("copy restored:", subprocess.run(["git","-C",copy,"status","--short","src"],capture_output=True,text=True).stdout or "clean")
