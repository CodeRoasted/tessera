set -uo pipefail; . /dev/shm/p5-judge2/lib.sh
export SRC=$W
git init -q --bare $D/U; git clone -q $D/U $D/a 2>/dev/null; cd $D/a; mkdir -p docs/adr docs/specs; for i in 1 2 3; do printf "# ADR-00$i: Choice $i\n\nText.\n" > docs/adr/000$i-choice-$i.md; done; printf '# RFC 1\n' > docs/specs/rfc-1.md; echo '# x' > README.md; git add -A; git commit -qm base; git push -q origin main; git remote set-head origin -a >/dev/null
n init --defaults; 
follow() { sed -n 's/^\(.*m\)\{0,1\}next: *//p' | sed 's/\x1b\[[0-9;]*m//g' | tail -1; }
X=$(n init --defaults | follow); echo "NEXT: $X"; bash -c "$X" </dev/null 2>&1 | tail -12; echo "exit"
n mint adr "Four"; n check
echo "## the person"; tt y init; n mint adr "Four"; n check
echo "## declare a second registry"; n setup declare docs/specs --prefix RFC; X=$(sed -n 's/^next: //p' <<< "$(n setup declare docs/specs --prefix RFC --plan)"); echo "NEXT: $X"; git status --short
git add -A; git commit -qm decl; git push -q origin main; n setup converge; n adopt docs/specs --plan; tt y setup converge; n adopt docs/specs --plan; n adopt docs/specs; n check
stop
