set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
true; export SRC=$W
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm conv; git push -q origin main
n mint dec "First" >/dev/null; git add -A; git commit -qm one; git push -q origin main; n mint dec "Second">/dev/null; git add -A; git commit -qm two; git push -q origin main
echo "### CI: depth 1 clone of the upstream"; git clone -q --depth 1 file://$D/U $D/ci; cd $D/ci; n check; n check --tree default; n init; n mint dec "From CI"; git add -A; git commit -qm ci; git push -q origin main
n sync --plan; n adopt docs/dec --plan
echo "### CI: single-branch actions/checkout like (detached, no refs)"; mkdir $D/act; cd $D/act; git init -q; git remote add origin $D/U; git fetch -q --depth 1 origin +$(git -C $D/U rev-parse main):refs/remotes/origin/main; git checkout -q --detach refs/remotes/origin/main; n check; n status
echo "### fork, bare clone, no tessera refs"; git clone -q --bare $D/U $D/F; git clone -q $D/F $D/f; cd $D/f; n init; n check; n mint dec "In fork"; n mint dec "In fork" --provisional; git status --short
n setup converge; echo "# as the next says, with the upstream added"; git remote add upstream $D/U; n mint dec "In fork"
sh -c "git remote rename origin fork && git remote rename upstream origin && tessr system fetch"; n mint dec "Forked"; git branch -vv
echo "### mirror clone with refs: git clone --mirror as origin (read replica)"; git clone -q --mirror $D/U $D/MI; git clone -q $D/MI $D/mi; cd $D/mi; n init; n check; n mint dec "On the mirror" --provisional
stop
