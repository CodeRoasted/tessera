set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
n setup converge --new-ledger dec --new-ledger wip
git clone -q $D/U $D/b; cd $D/b; n system fetch
cd $D/a; n mint wip "fix login"
cd $D/b; printf '| fix, login |  |\n' >> docs/wip.md
n mint wip "fix, login" --plan
n adopt 'docs/wip.md#fix-login' --plan
n adopt docs/wip.md --plan
n adopt docs/wip.md
echo; git -C $D/U for-each-ref refs/tessera; git -C $D/U show refs/tessera/alloc/wip:counter
n adopt docs/wip.md --plan
stop
