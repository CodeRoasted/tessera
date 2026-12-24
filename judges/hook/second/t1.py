import h9, sys
from h9 import *
def run(r, c): q = subprocess.run(["bash", "-c", c], cwd=r.p, env=r.env, capture_output=True, text=True); print(f"  $ {c} -> {q.returncode}", *["\n      " + l[:300] for l in (q.stdout + q.stderr).splitlines()[:8]])
for acc in ("item", "none"):
    r = mk("t1", {"a.md": "See REC-1.1.\n"}); r.write({"docs/adr/REC-1.md": rec(1, X, A)}); r.commit("moved")
    if acc == "item": r.write({IGN: ig(("E-CITE-STALE", "a.md", "REC-1.1", 1))}); r.commit("item")
    r.write({"docs/adr/REC-1.md": rec(1, X, ("Rew", "Else."))}); r.git("add", "-A"); print("##", acc); go(r, "turn")
    r.write({IGN: None}); r.git("add", "-A"); run(r, "tessr fix confirm --plan REC-1.1"); run(r, "tessr fix confirm REC-1.1"); run(r, "tessr check 2>&1 | grep -A1 error"); run(r, "tessr check --tree staged 2>&1 | grep -A1 error"); run(r, "tessr fix renumber --plan REC-1.1=REC-1.2"); run(r, "tessr fix renumber REC-1.1=REC-1.2"); r.git("add", "-A"); go(r, "renumbered"); r.close()
