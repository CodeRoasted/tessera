set -uo pipefail; X=$1; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
[ $X = o ] && export SRC=/dev/shm/p5-judge2/m/src || export SRC=/dev/shm/p5-judge2/w5/src
if [ $X = o ]; then o setup converge; else n setup converge --new-ledger dec --new-ledger wip; fi >/dev/null
mkdir -p docs/dec; printf '# Notes\n\nOne long line.\nTwo.\n' > docs/dec/notes.md; $X adopt docs/dec/notes.md >/dev/null; printf '| fix login |  |\n' >> docs/wip.md; $X adopt docs/wip.md >/dev/null; git add -A; git commit -qm conv; git push -q origin main
echo "## the file renamed and landed; then a new file at the old name"
git mv docs/dec/notes.md docs/dec/notes-2024.md; git commit -qm mv; git push -q origin main; $X check
printf '# New notes\n\nOther.\n' > docs/dec/notes.md; $X check; $X adopt docs/dec/notes.md --plan; $X adopt docs/dec/notes.md; $X sync; $X adopt docs/dec/notes.md; $X check
git add -A; git commit -qm new; git push -q origin main
echo "## a text-keyed row retitled (relinked), then the old title again"
sed -i 's/| fix login |/| fix the login page |/' docs/wip.md; $X check; $X relink WIP-1 'docs/wip.md#fix-the-login-page'; $X mint wip "fix login"; $X check; git add -A; git commit -qm r; git push -q origin main; $X sync;  $X mint wip "fix login"
stop
