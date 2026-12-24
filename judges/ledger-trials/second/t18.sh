set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
true; export SRC=$M
o setup converge >/dev/null; git add -A; git commit -qm conv; git push -q origin main
git checkout -qb w; o draft start >/dev/null; o mint dec "Cache reads" ; echo "See $(ls docs/dec | sed 's/.md//')." > a.md; git add -A; git commit -qm d; git push -q origin w
git checkout -q main; o system engine stop; rm .git/tessera/provisional.json; git checkout -qb s; o draft start >/dev/null; o mint dec "Shard writes"; echo "See $(ls docs/dec | sed 's/.md//')." > s.md; git add -A; git commit -qm d; git push -q origin s
v() { G=$($1 draft stop --plan | sed -n 's/^digest:* //p'); $1 draft stop --digest $G | grep -v "^fetched\|ledger\|^conf"; git add -A; git commit -qm v; }
echo "## old build validates w; new build validates s"; git checkout -q w; v o; git push -q origin w; o system engine stop
export SRC=$W; git checkout -q s; n check; v n; cat s.md; git push -q origin s; git -C $D/U show refs/tessera/alloc/dec:map
echo "## old build in another clone reads the ledger with two map lines"; git clone -q $D/U $D/c; cd $D/c; export SRC=$M; git checkout -q -b again $(git -C $D/U rev-parse s~1); o check; o draft stop --plan; git checkout -q -b s2 origin/s; o check; o mint dec "Next" --plan
stop
