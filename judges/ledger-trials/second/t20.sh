# the adoption blind map, by hand: drafted adoption granted, then validated elsewhere after a move, with the reader of the map blind for adoptions
set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
export SRC=/dev/shm/p5-judge2/mD/src; [ -d $SRC ] || { git clone -q --shared /dev/shm/p5-judge2/w /dev/shm/p5-judge2/mD; $P - <<'Y'
f='/dev/shm/p5-judge2/mD/src/tessr/registries/mapped.py';s=open(f).read();a='        for value in self.versions.values(statement):\n            for final, number';assert s.count(a)==1
open(f,'w').write(s.replace(a,'        if statement.member is not None:\n            return None\n'+a))
Y
}
t() { safe; echo "\$ [$(basename $(dirname $SRC))] tessr $*"; tessr "$@" </dev/null 2>&1; echo "[exit $?]"; }
t setup converge --new-ledger dec --new-ledger wip > /dev/null; git add -A; git commit -qm conv; git push -q origin main
git checkout -qb w; t draft start >/dev/null; mkdir -p docs/dec; printf '# Loose\n\nText one.\nText two.\n' > docs/dec/loose.md; t adopt docs/dec/loose.md >/dev/null; git add -A; git commit -qm d; git push -q origin w
G=$(t draft stop --plan | sed -n 's/^digest:* //p'); t draft stop --digest $G | grep granted; git add -A; git commit -qm v
git clone -q $D/U $D/c; cd $D/c; git checkout -q w; git mv docs/dec/loose.md docs/dec/other.md; sed -i 's/loose.md/other.md/' .tessera/moves; git add -A; git commit -qm moved
t check; t draft stop --plan; G=$(t draft stop --plan | sed -n 's/^digest:* //p'); t draft stop --digest $G; git -C $D/U show refs/tessera/alloc/dec:entries; t check
stop
