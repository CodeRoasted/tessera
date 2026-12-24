set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk; export SRC=$W
mkdir -p docs/log; echo '# seven' > docs/log/LOG-07.md; printf '\n[registries.log]\nprefix = "LOG"\ntitle = "Log"\ncounter_start = 1\n\n[registries.log.storage]\nkind = "directory"\npath = "docs/log"\n' >> .tessera/registries.toml; git add -A; git commit -qnm log; git push -q origin main
n setup converge --new-ledger dec --new-ledger wip; n setup converge --new-ledger dec --new-ledger wip --new-ledger log; git -C $D/U for-each-ref refs/tessera
n mint dec One; tt y setup converge;  git -C $D/U for-each-ref refs/tessera; n mint dec Two; echo '# d' > docs/dec/d.md; n adopt docs/dec/d.md; n sync --plan | tail -3; n mint log X; n init | grep -A1 notice
stop
