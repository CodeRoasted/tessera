set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk; export SRC=$W
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm c; git push -q origin main
mkdir -p docs/log; echo '# seven' > docs/log/LOG-07.md; printf '\n[registries.log]\nprefix = "LOG"\ntitle = "Log"\ncounter_start = 1\n\n[registries.log.storage]\nkind = "directory"\npath = "docs/log"\n' >> .tessera/registries.toml; git add -A; git commit -qnm log; git push -q origin main
mkdir -p docs/dec; n mint dec One | head -2; echo '# d' > docs/dec/d.md; n adopt docs/dec/d.md | head -2; n retire --now DEC-1 --force --reason x | head -2; n mint log X | head -3; echo '# n' > docs/log/n.md; n adopt docs/log/n.md | head -2; n check | head -4; git mv docs/log/LOG-07.md docs/log/LOG-7.md; git add -A; git commit -qnm r; git push -q origin main; n setup converge --new-ledger log
stop
