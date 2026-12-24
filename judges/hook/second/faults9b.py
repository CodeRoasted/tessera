"""faults9b.py <fault numbers...>: the same faults against the files of the piece most likely to catch each; `not caught` is said of those files alone."""
import sys, subprocess, shutil
from pathlib import Path
ns = [int(x) for x in sys.argv[1:]]; sys.argv = ["x", "0", "1"]
from faults9 import *
M = {8: "known", 9: "known", 10: "before", 13: "known elsewhere", 14: "drafted elsewhere", 15: "caused known", 16: "caused known", 17: "caused known", 18: "drafted", 19: "caused elsewhere", 20: "caused elsewhere", 21: "caused elsewhere known", 22: "caused elsewhere drafted", 23: "merge", 24: "merge", 25: "merge", 26: "merge", 27: "bump", 28: "bump", 29: "bump", 30: "caused before", 31: "caused before", 32: "unjudged", 33: "caused known drafted", 34: "scope", 35: "scope", 36: "unjudged scope", 37: "drafted caused", 38: "scope unjudged"}
T = Path(f"/home/user/lab/trials/verdict9/faultsb-{ns[0]}"); shutil.rmtree(T, ignore_errors=True)
subprocess.run(["bash", "-c", f"mkdir -p {T} && git -C {SRC} archive HEAD | tar x -C {T} && cd {T} && git init -q . && git add -A && git -c user.name=a -c user.email=a@b commit -qm x"], check=True)
for n in ns:
    name, f, old, new = F[n]; p = T / f; s = p.read_text(); p.write_text(s.replace(old, new)); ts = [f"tests/citations/test_check_changed_{x}.py" for x in M[n].split()] + (["tests/citations/test_check_debt.py"] if n == 34 else [])
    r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "--tb=no", "-p", "no:cacheprovider", *ts], cwd=T, capture_output=True, text=True)
    print(n, name, "->", ([l[:190] for l in r.stdout.splitlines() if l.startswith(("FAILED", "ERROR"))] or [f"not caught by {M[n]}: " + (r.stdout.splitlines() or [r.stderr[-300:]])[-1]])[0], flush=True); p.write_text(s)
shutil.rmtree(T, ignore_errors=True)
