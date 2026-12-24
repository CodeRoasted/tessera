set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
true; export SRC=$W
echo "### local mode, agent then person"
git clone -q $D/U $D/loc; cd $D/loc; git remote remove origin; sed -i 's/remote = "origin"/remote = ""/' .tessera/registries.toml; git commit -qam local
n init; n mint dec "First"; tt y init; n mint dec "First"; git add -A; git commit -qm one; n mint dec "Second"; git add -A; git commit -qm two
echo "### the local ledger is lost"; O=$(git rev-parse refs/tessera/alloc/dec); git update-ref -d refs/tessera/alloc/dec
n check; n mint dec "Third"; n init; tt n setup converge; tt y setup converge; n mint dec "Third"
echo "### remote: person, y; ledger deleted"; cd $D/a; tt "" setup converge; tt yes setup converge; tt Y setup converge; git add -A; git commit -qm conv; git push -q origin main; n mint dec "One" ; git add -A; git commit -qm one; git push -q origin main; git clone -q $D/U $D/b; cd $D/b; n init >/dev/null; cd $D/a; n mint dec "Two"
git -C $D/U update-ref -d refs/tessera/alloc/dec
cd $D/b; echo "-- B, behind"; n setup converge --plan; n check; n system fetch; n check; n status; n init; echo "init exit"; n ledger reset dec --plan
cd $D/a; echo "-- A"; n setup converge --plan; tt y setup converge; n mint dec "Three"; cd $D/b; n check; n mint dec Four
echo "-- fresh clone while deleted"; git -C $D/U update-ref -d refs/tessera/alloc/wip; git clone -q $D/U $D/c; cd $D/c; n mint wip "x"; tt y init; 
cd $D/b; n mint dec "Five"; n mint wip "y"
stop
