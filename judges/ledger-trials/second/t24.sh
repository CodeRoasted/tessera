set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk; export SRC=$W
git clone -q $D/U $D/l; cd $D/l; git remote remove origin; sed -i 's/remote = "origin"/remote = ""/; s/^name = "acme"/name = "acme"\ndefault_branch = "main"/' .tessera/registries.toml; git commit -qam local
n setup converge --new-ledger dec --new-ledger wip >/dev/null; n mint dec One | head -2;  n mint dec Two | head -2; rm -rf docs/dec
cp .tessera/registries.toml $D/conf; python3 - <<'Y'
import re
s=open('.tessera/registries.toml').read(); s=re.sub(r'\[registries\.dec\].*?(?=\[registries\.wip\])','',s,flags=re.S); open('.tessera/registries.toml','w').write(s)
Y
git add -A; git commit -qnm nodec; G=$(n ledger purge dec --plan | sed -n 's/^digest:* //p'); n ledger purge dec --confirm dec --digest $G | tail -5
cp $D/conf .tessera/registries.toml; sed -i 's/remote = ""/remote = "origin"/; /^default_branch/d' .tessera/registries.toml; git add -A; git commit -qnm again
git init -q --bare $D/P; git remote add origin $D/P; git push -q origin main; git remote set-head origin -a >/dev/null
n setup converge; tt y setup converge; git for-each-ref refs/tessera; git -C $D/P for-each-ref refs/tessera; n setup converge
echo "## main's build, second clone"; git clone -q $D/P $D/q; cd $D/q; export SRC=$M; o init | tail -2; o status | grep dec; o mint dec Old; o check | tail -3; o system engine stop >/dev/null; cd $D/l; export SRC=$W; n mint dec New; git for-each-ref refs/tessera/floor refs/tessera/alloc
stop
