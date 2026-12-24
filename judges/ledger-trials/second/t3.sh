set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
X=$1; if [ $X = o ]; then o setup converge; else n setup converge --new-ledger dec --new-ledger wip; fi >/dev/null
git clone -q $D/U $D/b; cd $D/b; $X system fetch >/dev/null
cd $D/a; mkdir -p docs/dec; echo '# x' > docs/dec/x.md;  echo '# other' > docs/dec/Straße.md; $X adopt docs/dec;
$X mint wip "fix login"
cd $D/b
mkdir -p docs/dec; echo '# A' > docs/dec/loose.md
echo '# mine' > docs/dec/STRASSE.md
printf '| fix, login |  |\n' >> docs/wip.md
echo "--- not fetched"
$X adopt docs/dec/STRASSE.md --plan
$X adopt docs/dec/loose.md --plan
$X adopt docs/wip.md
$X adopt docs/dec 
$X adopt 'docs/wip.md#fix-login'
stop
