set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk; export SRC=$W
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm conv; git push -q origin main
git checkout -qb w; n draft start >/dev/null; n mint dec "Cache reads" | head -2; git add -A; git commit -qm draft; git push -q origin w
G=$(n draft stop --plan | sed -n 's/^digest:* //p'); n draft stop --digest $G | grep granted; git add -A; git commit -qm validated; git checkout -q main
n mint dec Two | head -2; rm -rf docs/dec; H2=$(git -C $D/U rev-parse refs/tessera/alloc/dec)
git clone -q $D/U $D/b; cd $D/b; n mint dec Three | head -2; rm -rf docs/dec; H3=$(git -C $D/U rev-parse refs/tessera/alloc/dec)
python3 - <<'Y'
import re
s=open('.tessera/registries.toml').read(); s=re.sub(r'\[registries\.dec\].*?(?=\[registries\.wip\])','',s,flags=re.S); open('.tessera/registries.toml','w').write(s)
Y
git add -A; git commit -qnm nodec; git push -q origin main; n system fetch >/dev/null; G=$(n ledger purge dec --plan | sed -n 's/^digest:* //p'); n ledger purge dec --confirm dec --digest $G | head -3
git revert --no-edit HEAD >/dev/null; git push -q origin main; BACK=$H2; [ "${1:-low}" = same ] && BACK=$H3; git push -q origin $BACK:refs/tessera/alloc/dec
git -C $D/U reflog expire --all --expire=now; git -C $D/U gc -q --prune=now
for x in fresh b; do echo "## validation of w in $x (put back: ${1:-low})"; [ $x = fresh ] && git clone -q file://$D/U $D/fresh; cd $D/$x; git fetch -q; git checkout -q -b w origin/w 2>/dev/null; git cat-file -e $H3 2>/dev/null && echo "holds the deleted head" || echo "lacks the deleted head"; n draft stop --plan | grep "would\|error\|next"; done
cd $D/fresh; G=$(n draft stop --plan | sed -n 's/^digest:* //p'); n draft stop --digest $G | grep "granted\|error\|next"; git -C $D/U show refs/tessera/alloc/dec:entries refs/tessera/alloc/dec:map
cd $D/a; git checkout -q w; echo "See DEC-1." > note.md; n system fetch >/dev/null; n check; n resolve DEC-1; git push -q -f origin w:refs/heads/w-validated
stop
