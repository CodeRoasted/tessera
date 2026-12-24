set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
W=/dev/shm/p5-judge2/w/src; export SRC=$W
sed -i '/^\[registries.wip\]/i [registries.names]\nkind = "global"' /dev/null
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm conv; git push -q origin main
n setup declare --help | head -40
echo "### item 3: a read whose mark cannot be written"
n mint dec One >/dev/null; git add -A; git commit -qm one; git push -q origin main
git clone -q $D/U $D/b; cd $D/b; n system fetch >/dev/null; cat .git/tessera/high-water.json; ls -la .git/tessera
cd $D/a; n mint dec Two > /dev/null; cd $D/b; n system engine stop
git fetch -q; H=$(cat .git/tessera/high-water.json)
chattr +i .git/tessera/high-water.json 2>&1; 
n check; n status; n mint dec Three; n system fetch
lsattr .git/tessera/high-water.json; chattr -i .git/tessera/high-water.json; cat .git/tessera/high-water.json
stop
