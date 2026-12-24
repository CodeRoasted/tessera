#!/bin/bash
# usage: drive.sh <commit> [seconds a part=50] [parts=4] [more gen.py arguments]
# The generator over several lanes at once, one merged record. Give it 600 seconds a part for a verdict.
here=$(cd "$(dirname "$0")" && pwd); b=$("$here/build.sh" "$1") || exit 2; s=${2:-50}; n=${3:-4}; shift; shift; shift
t=$(mktemp -d "$here/.run.XXXX"); rc=0; pids=()
for ((p=0;p<n;p++)); do /home/user/lab/slot part python "$here/gen.py" --build "$b" --part "$p/$n" --seconds "$s" --json "$t/$p.json" "$@" >"$t/$p.txt" 2>&1 & pids+=($!); done
for x in "${pids[@]}"; do wait "$x" || rc=1; done
for ((p=0;p<n;p++)); do grep -avE '^ +[0-9]+ ' "$t/$p.txt"; [ -s "$t/$p.json" ] || { echo "part $p gave no record"; rc=2; }; done
python3 - "$b" "$t" <<'P'
import json,sys,glob,collections
ran,bad,stats=0,collections.Counter(),collections.Counter()
for f in glob.glob(sys.argv[2]+"/*.json"):
    r=json.load(open(f)); ran+=r["ran"]; stats.update(r["stats"]); bad.update(x["kind"] for x in r["failures"])
print(f"\nMERGED {sys.argv[1].split('/')[-1]}: {ran} histories, failures {dict(bad) or 'none'}")
for k,v in sorted(stats.items()): print(f"  {v:6} {k}")
P
rm -rf "$t"; exit $rc
