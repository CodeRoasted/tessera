set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
true;
export SRC=$M
o setup converge >/dev/null; git add -A; git commit -qm conv; git push -q origin main
o mint dec "First"; git add -A; git commit -qm one; git push -q origin main
echo "### history of an ordinary repository: a stray numbered file landed past the hook and was deleted"
echo '# DEC-900 — Template' > docs/dec/DEC-900.md; git add -A; git commit -qm stray; git push -q origin main; git rm -q docs/dec/DEC-900.md; git commit -qm "stray removed"; git push -q origin main
o mint dec "Second"; o check;  git add -A; git commit -qm two; git push -q origin main; o system engine stop
echo "### upgrade"; export SRC=$W
n check; n init; n mint dec "Third"; n mint dec Third --plan; n explain E-ALLOC-LANDED
echo '# loose' > docs/dec/loose.md; n check; n adopt docs/dec/loose.md; rm docs/dec/loose.md
echo "### follow: reused"
C=$(n mint dec Third | sed -n 's/.*dec.reused\] 900 = "\([0-9a-f]*\)".*/\1/p'); echo C=$C
printf '\n[registries.dec.reused]\n900 = "%s"\n' $C >> .tessera/registries.toml; git add -A; n check --tree staged; git commit -qm reused; git push -q origin main
n mint dec "Third"; n check
stop
