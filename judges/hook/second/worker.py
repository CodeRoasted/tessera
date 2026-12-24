import os, sys, json
sys.path.insert(0, os.environ["SRC"])
from tessr.engine.service import Service
svc = {}
for line in sys.stdin:
    q = json.loads(line); s = svc.get(q["p"]) or svc.setdefault(q["p"], Service(__import__("pathlib").Path(q["p"]))); out = []
    for tree, changed, k in q["calls"]:
        try: s.begin_operation(); out.append(s.check(tree, changed, None, **k))
        except Exception as e: out.append({"errors": [{"code": "EXC", "location": type(e).__name__, "message": str(e)[:300], "next": ""}], "exit": 9})
    print(json.dumps(out), flush=True)
