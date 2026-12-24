set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
export SRC=$W
n setup converge --new-ledger dec --new-ledger wip >/dev/null; git add -A; git commit -qm conv; git push -q origin main
n mint dec One >/dev/null; git add -A; git commit -qm one; git push -q origin main
git clone -q $D/U $D/x; cd $D/x; git config user.name x; echo '# DEC-2 — By hand' > docs/dec/DEC-2.md; git add -A; git commit -qm hand; git push -q origin HEAD:refs/heads/late; LATE=$(git rev-parse HEAD); git -C $D/U update-ref -d refs/heads/late
git clone -q $D/U $D/b; cd $D/b; git checkout -qb w; n draft start >/dev/null; n mint dec Drafted >/dev/null; n mint wip "Row" >/dev/null; echo "See $(ls docs/dec | grep draft | sed 's/.md//')." > n.md; git add -A; git commit -qm d
G=$(n draft stop --plan | sed -n 's/^digest:* //p')
n system engine stop
cat > $D/bin/git <<S
#!/bin/sh
case " \$* " in *" push "*) if [ ! -e $D/done ]; then touch $D/done; /usr/bin/git -C $D/U update-ref refs/heads/main $LATE; fi;; esac
exec /usr/bin/git "\$@"
S
chmod +x $D/bin/git
n draft stop --digest $G; ls $D/done; git status --short; for r in dec wip; do git -C $D/U show refs/tessera/alloc/$r:entries; done
n check; n draft stop --plan
echo "## the way out"; n explain E-ALLOC-LANDED | head -5; cd $D/x; git fetch -q; git checkout -q main; git merge -q origin/main; n system fetch; n check
R=$(n check | sed -n 's/.*\(tessr relink DEC-2 [^ ;]*\).*/\1/p' | head -1); echo "R=$R"; [ -n "$R" ] && n ${R#tessr }; n relink DEC-2 docs/dec/DEC-2.md --now; n check
cd $D/b; n draft stop --plan; G=$(n draft stop --plan | sed -n 's/^digest:* //p'); n draft stop --digest $G; cat n.md; git -C $D/U show refs/tessera/alloc/dec:entries;  git add -A; git commit -qm v; git fetch -q; git merge origin/main 2>&1 | tail -2; n check
stop
