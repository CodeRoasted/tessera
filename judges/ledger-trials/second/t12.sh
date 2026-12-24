set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
export SRC=$W
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm conv; git push -q origin main
n setup declare --global docs/lexicon.md; git add -A; git commit -qm glob; git push -q origin main
echo "### item 4: drafted names, no Global Ledger"
git checkout -qb w; n draft start; n mint lexicon "Engine" --alias "Motor"; n mint lexicon "Door"; echo "The Engine opens a Door." > note.md; git add -A; git commit -qm d; n check
n draft stop --plan; G=$(n draft stop --plan | sed -n 's/^digest:* //p')
n draft stop --digest $G; tt n draft stop --digest $G; git -C $D/U for-each-ref refs/tessera; git status --short; tt y draft stop --digest $G; git -C $D/U for-each-ref refs/tessera; cat docs/lexicon.md; n check; git status --short; cat .tessera/moves
git add -A; git commit -qm v; n check --tree default
echo "### item 1: one id, two draft lines after a union merge"
git checkout -q main; git merge -q w; git push -q origin main; git clone -q $D/U $D/b; cd $D/b; n init >/dev/null
cp $D/a/.git/tessera/clone-id /dev/null
for i in 1 2; do git checkout -q main; git checkout -qb s$i; [ $i = 2 ] && rm -f .git/tessera/provisional.json; mkdir -p docs/dec; n draft start >/dev/null; echo "# Doc $i" > docs/dec/loose$i.md; n adopt docs/dec/loose$i.md; ID=$(sed -n 's/^draft\t\(\S*\)\t.*/\1/p' .tessera/moves); echo "See $ID for doc $i." > n$i.md; git add -A; git commit -qm s$i; done
git merge s1 2>&1 | tail -3; cat .tessera/moves n1.md n2.md; n check; n draft stop --plan;  G=$(n draft stop --plan | sed -n 's/^digest:* //p'); n draft stop --digest $G; cat n1.md n2.md .tessera/moves; git -C $D/U show refs/tessera/alloc/dec:entries refs/tessera/alloc/dec:map; n check
stop
