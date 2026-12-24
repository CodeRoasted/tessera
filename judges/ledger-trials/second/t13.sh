set -uo pipefail; X=$1; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
[ $X = o ] && export SRC=/dev/shm/p5-judge2/m/src || export SRC=/dev/shm/p5-judge2/w5/src
if [ $X = o ]; then o setup converge; else n setup converge --new-ledger dec --new-ledger wip; fi >/dev/null
git add -A; git commit -qm conv; git push -q origin main
git checkout -qb w; $X draft start >/dev/null; $X mint dec "Cache reads"; git add -A; git commit -qm draft; git push -q origin w
G=$($X draft stop --plan | sed -n 's/^digest:* //p'); $X draft stop --digest $G | grep granted; git add -A; git commit -qm validated
git checkout -q main; git merge -q w; 
case $2 in moved) mkdir -p docs/dec/old; git mv docs/dec/DEC-1.md docs/dec/DEC-1-cache-reads.md;; retitled) sed -i '1s/.*/# DEC-1 — Cache every read/' docs/dec/DEC-1.md;; same) :;; esac; git commit -qam "$2"; git push -q origin main; $X check
echo "## another clone still has the draft branch as pushed"; git clone -q $D/U $D/b; cd $D/b; git checkout -q w; echo "See $(ls docs/dec | sed 's/.md//')" > note.md; git add -A; git commit -qm cites; $X check;  $X draft stop --plan
stop
