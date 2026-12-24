set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
echo "### agent/CI first install"; n init --json; n init; n check; n status; n mint dec "First"; n mint dec "First" --plan
mkdir -p docs/dec; echo '# loose' > docs/dec/loose.md; n adopt docs/dec/loose.md; n check; rm docs/dec/loose.md
echo "### draft in the waiting repo"; git checkout -qb w; n draft start; n mint dec "First"; git add -A; git commit -m d 2>&1 | tail -3;  n draft stop --plan; n sync --plan; n explain E-ALLOC-ABSENT
git checkout -q main
echo "### person"; tt n setup converge; tt y init; n mint dec "First"
stop
