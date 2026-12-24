set -uo pipefail; X=$1; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
[ $X = o ] && export SRC=/dev/shm/p5-judge2/m/src || export SRC=/dev/shm/p5-judge2/w/src
if [ $X = o ]; then o setup converge; else n setup converge --new-ledger dec --new-ledger wip; fi >/dev/null; git add -A; git commit -qm conv; git push -q origin main
$X mint dec One >/dev/null; git add -A; git commit -qm one; git push -q origin main; OLD=$(git -C $D/U rev-parse refs/tessera/alloc/dec)
git clone -q $D/U $D/b; cd $D/b; $X init >/dev/null; $X system fetch >/dev/null
cd $D/a; $X mint dec Two > /dev/null; cd $D/b; git fetch -q
[ ${2:-ro} = ro ] && chattr +i .git/tessera/high-water.json
$X check; $X status; $X resolve DEC-2; cat .git/tessera/high-water.json | tr -d '\n'; echo
git -C $D/U update-ref refs/tessera/alloc/dec $OLD
git fetch -q; $X check; $X status | grep dec
H() { echo "-- $1: $(tr -d ' \n' < .git/tessera/high-water.json) lsattr $(lsattr .git/tessera/high-water.json) view $(git rev-parse refs/tessera/fetched/origin/dec)"; }; H before; chattr -i .git/tessera/high-water.json; H after-i; $X system engine stop; H stopped; $X check; H check; $X mint dec Three; tail -5 .git/tessera/engine.log
stop
