set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
FIRST=${1:-n}; export SRC=$W
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm conv; git push -q origin main; n init > /dev/null
n mint dec One | head -1; git add -A; git commit -qm one; git push -q origin main; n mint dec Two | head -1; git rm -q --cached docs/dec/DEC-2.md 2>/dev/null; rm docs/dec/DEC-2.md
H2=$(git -C $D/U rev-parse refs/tessera/alloc/dec)
git clone -q $D/U $D/b; cd $D/b; n init >/dev/null; n mint dec Three | head -1; rm docs/dec/DEC-3.md
git system 2>/dev/null; python3 - <<'Y'
import re
s=open('.tessera/registries.toml').read(); s=re.sub(r'\[registries\.dec\].*?(?=\[registries\.wip\])','',s,flags=re.S); open('.tessera/registries.toml','w').write(s)
Y
git rm -rq docs/dec; git add -A; git commit -qnm "no dec"; git push -q origin main 2>&1; n ledger purge dec --plan | tail -8
G=$(n ledger purge dec --plan | sed -n 's/^digest:* //p'); n ledger purge dec --confirm dec --digest $G | tail -5
git revert --no-edit HEAD >/dev/null; git push -q origin main 2>&1; git push -q origin $H2:refs/tessera/alloc/dec; git -C $D/U for-each-ref refs/tessera
echo "## a mints, having fetched none of it (build $FIRST)"; cd $D/a; n system engine stop >/dev/null; [ $FIRST = o ] && export SRC=$M; $FIRST mint dec "Four" | grep -v hook
git -C $D/U show refs/tessera/alloc/dec:entries refs/tessera/alloc/dec:counter refs/tessera/alloc/dec:op; $FIRST system engine stop > /dev/null
echo "## main's build reads it"; git clone -q $D/U $D/c; cd $D/c; export SRC=$M; o init | tail -3; o check; o status; o resolve DEC-3; o mint dec "Old five"; o sync --plan; o ledger reset dec --plan | head -24; git add -A; git commit -qm five; git push -q origin main 2>&1
o system engine stop >/dev/null; echo "## the new build after it"; export SRC=$W; n check; n mint dec "New six"; cd $D/a; export SRC=$W; n check; n mint dec Seven; git -C $D/U show refs/tessera/alloc/dec:entries
stop
