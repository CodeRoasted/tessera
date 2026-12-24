set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
X=$1; if [ $X = o ]; then o setup converge; else n setup converge --new-ledger dec --new-ledger wip; fi >/dev/null
git clone -q $D/U $D/b; cd $D/b; $X system fetch >/dev/null
cd $D/a; $X mint wip "fix login"
cd $D/b; $X mint wip "fix, login" --plan
echo '# A' > docs/dec/loose.md; 
cd $D/a;  mkdir -p docs/dec; echo '# other' > docs/dec/x.md; $X adopt docs/dec/x.md; cd $D/b
$X adopt docs/dec/loose.md --plan;  $X adopt docs/dec/loose.md
printf '| fix, login |  |\n' >> docs/wip.md
$X system fetch
$X adopt 'docs/wip.md#fix-login' --plan
$X adopt 'docs/wip.md#fix-login'
stop
