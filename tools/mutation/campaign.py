"""Runs mutants one at a time, each in a private clone, over the tests that reach its line.

usage: campaign.py --root BASE --mutants m.json --map map.json --out results.jsonl 
                   --clones w0 w1 ... [--budget S] [--until HH:MM] [--ids 1,2]
"""
import argparse, json, os, queue, signal, subprocess, sys, threading, time
from datetime import datetime, timezone
from pathlib import Path

p = argparse.ArgumentParser()
for n in ("--root", "--mutants", "--map", "--out"): p.add_argument(n, required=True)
p.add_argument("--clones", nargs="+", required=True)
p.add_argument("--budget", type=float, default=40)
p.add_argument("--offset", type=float, default=0, help="skip the tests a first pass with this budget ran")
p.add_argument("--until", default="23:59")
p.add_argument("--ids", default="")
a = p.parse_args()
ms = json.load(open(a.mutants)); mp = json.load(open(a.map))
want = {int(x) for x in a.ids.split(",") if x}
done = {json.loads(l)["id"] for l in open(a.out)} if os.path.exists(a.out) else set()
work = queue.Queue()
for m in ms:
    if m["id"] not in done and (not want or m["id"] in want): work.put(m)
lock = threading.Lock()
stamp = [int(time.time()) - 10_000_000]

def sweep(mark):
    """Every process started under this run's scratch, an orphaned engine included."""
    for d in Path("/proc").iterdir():
        if d.name.isdigit() and int(d.name) != os.getpid():
            try:
                if mark.encode() in (d / "environ").read_bytes() + (d / "cmdline").read_bytes(): os.kill(int(d.name), signal.SIGKILL)
            except OSError: pass

def ordered(m):
    """The mirrored test files first, the cheapest first, and one test of each file before the second of any."""
    stem = "test_" + Path(m["file"]).stem
    lines = mp["lines"].get(f"{m['file'][len('src/tessr/'):]}:{m['line']}", [])
    seen, ranked = {}, []
    for t in sorted(lines, key=lambda t: mp["cost"][t]):
        f = t.split("::")[0]; seen[f] = seen.get(f, 0) + 1
        ranked.append((0 if Path(f).name.startswith(stem) else 1, seen[f] // 4, mp["cost"][t], t))
    want = mp.get("prefer", {}).get(str(m["id"]), {})
    return [r[-1] for r in sorted(ranked, key=lambda r: (-want.get(r[-1], 0) / (2 + r[2] / 8), r))]

def pick(m, budget, offset):
    out, spent = [], 0
    for t in ordered(m):
        c = mp["cost"][t]
        if spent >= offset and (spent + c <= offset + budget or not out): out.append(t)
        spent += c
        if spent > offset + budget: break
    return out

def run(clone, m, tests):
    mark = f"/dev/shm/mut-{Path(clone).name}-{m['id']}"
    cost = sum(mp["cost"][t] for t in tests)
    limit = 60 + 4 * cost
    begin = time.time()
    proc = subprocess.Popen([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "--tb=line", "-rfE",
                             f"--basetemp={mark}", "-o", "tmp_path_retention_policy=none", *tests],
                            cwd=clone, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=limit); code = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL); out, code = b"", "timeout"
    sweep(mark); subprocess.run(["rm", "-rf", mark])
    if code == "timeout": out = proc.communicate()[0] or b""
    return code, out.decode("utf-8", "replace"), round(time.time() - begin, 1)

def worker(clone):
    while datetime.now(timezone.utc).strftime("%H:%M") < a.until:
        try: m = work.get_nowait()
        except queue.Empty: return
        path = Path(clone) / m["file"]; text = path.read_bytes()
        tests = pick(m, a.budget, a.offset); reach = len(ordered(m))
        if not tests: r = dict(verdict="unreached" if not reach else "survived", secs=0, detail="")
        else:
            try:
                path.write_bytes(text[:m["start"]] + m["new"].encode() + text[m["end"]:])
                with lock: stamp[0] += 1; at = stamp[0]
                os.utime(path, (at, at))
                code, out, secs = run(clone, m, tests)
            finally:
                path.write_bytes(text)
                with lock: stamp[0] += 1; at = stamp[0]
                os.utime(path, (at, at))
            v = {0: "survived", 1: "killed", "timeout": "timeout"}.get(code, "killed-at-import")
            tail = [l for l in out.splitlines() if l.startswith(("FAILED", "ERROR"))][:2] or ([] if v == "survived" else out.splitlines()[-4:])
            r = dict(verdict=v, secs=secs, detail=" | ".join(tail)[:600])
        with lock:
            with open(a.out, "a") as f: f.write(json.dumps({k: m[k] for k in ("id", "file", "line", "kind", "old", "new")} | r | dict(ran=len(tests), reach=reach)) + "\n")

ts = [threading.Thread(target=worker, args=(c,)) for c in a.clones]
[t.start() for t in ts]; [t.join() for t in ts]
