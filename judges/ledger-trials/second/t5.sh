set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
export SRC=$M
echo "### made by main's build"; o setup converge; o setup hooks; git add -A; git commit -qm conv; git push -q origin main
o mint dec "First"; o mint wip "fix login"; git add -A; git commit -qm one; git push -q origin main
git clone -q $D/U $D/b; cd $D/b; o init; 
git checkout -qb w; o draft start; o mint dec "Drafted by old"; mkdir -p docs/dec; echo '# loose' >docs/dec/loose.md; o adopt docs/dec/loose.md; git add -A; git commit -qm "draft" ; o check
o system engine stop
cd $D/a; o system engine stop
echo "### upgrade a"; export SRC=$W
n check; n status; n init; n setup converge; n mint dec "Second"; n mint wip "fix logout"; git add -A; git commit -m two; git push -q origin main
echo "### b with old build, a with the new, one remote"
cd $D/b; export SRC=$M; git checkout -q main; git pull -q; o mint dec "Third"; git add -A; git commit -qm three; git push origin main 2>&1 | tail -1
cd $D/a; export SRC=$W; n mint dec "Fourth"; git pull -q ; git add -A; git commit -qm four; git push -q origin main; n check
echo "### upgrade b, with an old draft"; cd $D/b; SRC=$M o system engine stop; git checkout -q w; n check; n draft stop --plan > $D/p; n draft stop --digest $(sed -n "s/^digest:* //p" $D/p); git status --short; n check
cd $D/b; git add -A; git commit -qm v; git push -q origin w
echo "### c with the old build validates the same branch as it was"; git clone -q $D/U $D/c; cd $D/c; git checkout -q w~1 -b w2; git log --oneline | head -3;  export SRC=$M;o init >/dev/null; o draft stop --plan; o system engine stop
export SRC=$W;  n draft stop --plan
stop
