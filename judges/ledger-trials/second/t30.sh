set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk; X=$1; BAD=$2; [ $X = o ] && export SRC=$M || export SRC=$W
if [ $X = o ]; then o setup converge; else n setup converge --new-ledger dec --new-ledger wip; fi >/dev/null; git add -A; git commit -qm c; git push -q origin main
mkdir -p docs/log docs/dec; [ $BAD = bad ] && echo '# seven' > docs/log/LOG-07.md || echo '# seven' > docs/log/LOG-7.md; printf '\n[registries.log]\nprefix = "LOG"\ntitle = "Log"\ncounter_start = 1\n\n[registries.log.storage]\nkind = "directory"\npath = "docs/log"\n' >> .tessera/registries.toml; git add -A; git commit -qnm log; git push -q origin main; n system fetch > /dev/null
echo '# d' > docs/dec/d.md; echo '# e' > docs/dec/e.md
$X adopt docs/dec/d.md --plan; $X adopt docs/dec/d.md; $X mint dec T | head -2; $X mint wip T | head -2; $X retire --now DEC-1 --force --reason x | head -2; git add -A; git commit -qnm x; git checkout -qb w; $X mint dec D --provisional | head -2; git add -A; git commit -qnm y; $X sync --plan | head -4; $X sync | head -5
stop
