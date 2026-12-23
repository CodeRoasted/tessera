import sys,json,collections
ran=0; bad=[]; st=collections.Counter()
for f in sys.argv[1:]:
    r=json.load(open(f)); ran+=r["ran"]; st.update(r["stats"]); bad+=r["failures"]
print(f"MERGED {ran} histories, {len(bad)} failed {dict(collections.Counter(b['kind'] for b in bad))}")
for b in bad: print("  seed",b["seed"],b["kind"],b["told"][:300])
for k,v in sorted(st.items()): print(f"  {v:6} {k}")
