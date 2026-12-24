set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk; export SRC=$W
P2=${1:-n}
tolocal() { sed -i 's/remote = "origin"/remote = ""/; s/^name = "acme"/name = "acme"\ndefault_branch = "main"/' .tessera/registries.toml; }
toremote() { sed -i 's/remote = ""/remote = "origin"/; /^default_branch/d' .tessera/registries.toml; }
git clone -q $D/U $D/l; cd $D/l; git remote remove origin; tolocal; git commit -qam local; mkdir -p docs/dec
[ $P2 = o ] && export SRC=$M
if [ $P2 = o ]; then o setup converge >/dev/null; else n setup converge --new-ledger dec --new-ledger wip >/dev/null; fi
$P2 mint dec One | head -2; $P2 mint wip W | head -2; git add -A; git commit -qm one
echo "## publish ($P2)"; git init -q --bare $D/P; git remote add origin $D/P; toremote; git commit -qam remote; git push -q origin main; git remote set-head origin -a >/dev/null
$P2 setup converge; $P2 mint dec Two | head -1; git add -A; git commit -qm two; git push -q origin main; git for-each-ref refs/tessera/alloc; $P2 check | tail -3
git clone -q $D/P $D/q; cd $D/q; $P2 init >/dev/null; $P2 mint dec Three | head -2; git add -A; git commit -qm three; git push -q origin main; cd $D/l; git pull -q
echo "## Local mode again, this build new"; $P2 system engine stop >/dev/null; export SRC=$W; n check | tail -3; git for-each-ref refs/tessera/alloc
tolocal; git commit -qnam "local again"; git remote -v | head -1; n check; n mint dec Four; n setup converge
X=$(n mint dec Four | sed -n 's/^  next: //p'); echo "RUN $X"; case "$X" in "git fetch"*) eval "$X";; esac; n mint dec Four; X=$(n mint wip Z | sed -n 's/^  next: //p'); case "$X" in "git fetch"*) echo "RUN $X"; eval "$X";; esac; n mint wip Z;  n mint dec Five; n check
echo "## remote again"; git add -A; git commit -qnm l; toremote; git commit -qnam r; git push -q origin main; n setup converge; n mint dec Six; git for-each-ref refs/tessera; git -C $D/P show refs/tessera/alloc/dec:entries; n check | tail -3
stop
