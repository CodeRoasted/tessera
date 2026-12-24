set -uo pipefail; export SRC=/dev/shm/p5-judge2/$1/src; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
t() { safe; echo "\$ [$(basename $(dirname $SRC))] tessr $*"; tessr "$@" </dev/null 2>&1; echo "[exit $?]"; }
t setup converge --new-ledger dec --new-ledger wip > /dev/null; git add -A; git commit -qm conv; git push -q origin main
t mint dec One >/dev/null; git add -A; git commit -qm one; git push -q origin main
git clone -q $D/U $D/x; cd $D/x; echo '# DEC-2 — By hand' > docs/dec/DEC-2.md; git add -A; git commit -qm hand; git push -q origin HEAD:refs/heads/late; LATE=$(git rev-parse HEAD); git -C $D/U update-ref -d refs/heads/late
git clone -q $D/U $D/b; cd $D/b; echo '# loose' > docs/dec/loose.md; t check | head -2; t system engine stop >/dev/null
cat > $D/bin/git <<S
#!/bin/sh
case " \$* " in *" push "*) if [ ! -e $D/done ]; then touch $D/done; /usr/bin/git -C $D/U update-ref refs/heads/main $LATE; fi;; esac
exec /usr/bin/git "\$@"
S
chmod +x $D/bin/git
echo "## c: adoption, DEC-2 lands between"; t adopt docs/dec/loose.md; ls $D/done; git merge -q --ff-only origin/main; t check; t relink DEC-2 docs/dec/DEC-2.md --now;  t adopt docs/dec/loose.md; t check
echo "## d: a reused number, no row, given by an adoption and a validation"
git init -q --bare $D/R; git clone -q $D/R $D/r 2>/dev/null; cd $D/r; cp -r $D/a/.tessera .; rm -f .tessera/moves; mkdir -p docs/dec; cp $D/a/docs/wip.md docs/; echo '# DEC-1 — A' > docs/dec/DEC-1.md; echo '# DEC-2 — B' > docs/dec/DEC-2.md; git add -A; git commit -qm x -- docs; git rm -q docs/dec/DEC-2.md; git commit -qm rm -- docs/dec; C=$(git rev-parse HEAD); printf '\n[registries.dec.reused]\n2 = "%s"\n' $C >> .tessera/registries.toml; git add -A; git commit -qm conf; git push -q origin HEAD:main; git fetch -q; git remote set-head origin -a > /dev/null
t setup converge --new-ledger dec --new-ledger wip; echo '# u' > docs/dec/u.md; t adopt docs/dec/u.md | head -1; git add -A; git commit -qm u; git push -q origin HEAD:main; git checkout -qb w; t draft start >/dev/null; t mint dec V >/dev/null; git add -A; git commit -qm d; G=$(t draft stop --plan | sed -n 's/^digest:* //p'); t draft stop --digest $G | grep granted; git -C $D/R show refs/tessera/alloc/dec:entries
stop
