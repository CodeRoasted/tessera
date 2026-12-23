"""tally.py <out dir>: what the runs' JSON lines say, by build."""
import json, re, sys, collections
from pathlib import Path
out = Path(sys.argv[1])
for b in ("main", "trust"):
    print("##", b)
    rows = [json.loads(l) for f in sorted(out.glob(f"fuzz-{b}-*.jsonl")) for l in f.read_text().splitlines() if l.endswith("}")]
    if rows: print("fuzz: runs", len(rows), "seeds", f"{min(r['seed'] for r in rows)}..{max(r['seed'] for r in rows)}", "grants", sum(r.get("grants", 0) for r in rows), "faults planned", sum(r.get("faults", 0) for r in rows), "kills hit", sum(len(r.get("kills", [])) for r in rows), "git faults hit", sum(len(r.get("fired", [])) for r in rows), "harness errors", sum(bool(r["error"]) for r in rows))
    for r in rows:
        if r["broken"] or r["error"]: print("  ", r["seed"], str(r["broken"])[:500], (r["error"] or "")[-200:].replace("\n", " "))
    rows = [json.loads(l) for f in sorted(out.glob(f"inter-{b}*.jsonl")) for l in f.read_text().splitlines() if l.endswith("}")]
    if rows: print("interleave: runs", len(rows), "seeds", f"{rows[0]['seed']}..{rows[-1]['seed']}", "grants", sum(r["grants"] for r in rows), "faults", dict(collections.Counter(f for r in rows for f in r["faults"])), "broken", sum(bool(r["broken"]) for r in rows))
    for r in rows:
        if r["broken"]: print("  ", str(r)[:700])
    done, dry = collections.defaultdict(list), {}
    for f in sorted([*out.glob(f"sweep-{b}-*.jsonl"), *out.glob(f"sweepA-{b}-*.jsonl")]):
        for l in f.read_text().splitlines():
            r = json.loads(l)
            if "dry" in r:
                if "sweepA" not in f.name: dry[r["scenario"]] = r
            else: done[r["scenario"] + (" (first harness)" if "sweepA" in f.name else "")].append(r)
    for s, rs in done.items():
        d = dry.get(s, {}); print(f"sweep {s}: {len(rs)} run of {d.get('kill points')} kill points + {d.get('git faults')} git faults; crashed or failed {sum(bool(r['rc']) for r in rs)}, broken {sum(bool(r['broken']) for r in rs)}, with notes {sum(bool(r['notes']) for r in rs)}; dry {d.get('dry')}"[:600])
        seen = collections.Counter()
        for r in rs:
            for n in [*map(str, r["broken"]), *r["notes"]]: seen[re.sub(r"[0-9a-f]{6,}|w\d/|(?<=draft-)\w+-\d+", "#", n)[:330]] += 1
        for n, k in [] if "first" in s else seen.most_common(8): print(f"     {k}x {n}")
