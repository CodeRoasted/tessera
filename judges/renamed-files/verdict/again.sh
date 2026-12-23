#!/bin/bash
# usage: again.sh <commit> [seconds a part=280] [parts=2] [first seed=9000000]
# A full clone of its own at <commit>, the hand scenarios (one part), then the generated search; prints a merged record. Logs: logs/again-<12 of commit>/
set -e; H=/home/user/lab/verdict2; c=$1; s=${2:-280}; n=${3:-2}; z=${4:-9000000}
sha=$(git -C /home/user/tessera rev-parse "$c^{commit}"); o=$H/builds/$sha; L=$H/logs/again-${sha:0:12}; mkdir -p "$L" $H/builds
[ -d "$o" ] || { git clone -q https://github.com/CodeRoasted/tessera "$o"; git -C "$o" cat-file -e "$sha" 2>/dev/null || git -C "$o" fetch -q origin "$sha"; git -C "$o" checkout -q --detach "$sha"; }
set +e; cd $H/inst
for ((p=0;p<n;p++)); do /home/user/lab/slot part python3 gen.py --build "$o" --seeds $z:$((z+90000)) --part $p/$n --seconds "$s" --stop 99 --json "$L/gen-$p.json" >"$L/gen-$p.txt" 2>&1 & done
cd $H/hand; for f in h1 h2 h4 h5 h6 h7 h8 h9 h10; do TESSR_NEW="$o" /home/user/lab/slot part python3 -u $f.py new >"$L/$f.txt" 2>&1; done &
wait; python3 $H/merge.py "$L"/gen-*.json; echo "hand: compare $L/h*.txt with $H/logs/hand-5dad3b1e/"
for f in "$L"/h*.txt; do diff -q <(sed -E 's/[0-9a-f]{7,40}/H/g' "$f") <(sed -E 's/[0-9a-f]{7,40}/H/g' $H/logs/hand-5dad3b1e/$(basename "$f")) >/dev/null || echo "  differs: $f"; done
