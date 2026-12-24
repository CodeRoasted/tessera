set -uo pipefail; . /dev/shm/p5-judge2/lib.sh; . /dev/shm/p5-judge2/base.sh; mk
true; export SRC=$W
echo "### local mode, agent then person"
git clone -q $D/U $D/loc; cd $D/loc; git remote remove origin; sed -i 's/remote = "origin"/remote = ""/; s/name = "acme"/name = "acme"\ndefault_branch = "main"/' .tessera/registries.toml; git commit -qam local
n init; n mint dec "First"; tt y init; n mint dec "First"; git add -A; git commit -qm one; n mint dec "Second"; git add -A; git commit -qm two
echo "### the local ledger is lost"; O=$(git rev-parse refs/tessera/alloc/dec); git update-ref -d refs/tessera/alloc/dec
n check; n mint dec "Third"; n init; tt n setup converge; tt y setup converge; n mint dec "Third"
n check; git worktree add -q $D/wt -b side; cd $D/wt; n mint dec "In a worktree"; n check
echo "### then publish"; cd $D/loc; git add -A; git commit -qm three; git init -q --bare $D/P; git remote add origin $D/P; sed -i 's/remote = ""/remote = "origin"/' .tessera/registries.toml; git commit -qam remote; git push -q origin main; git remote set-head origin -a; n setup converge; n mint dec "Fifth"
echo "### local clone of a remote repository switched to local"; git clone -q $D/P $D/sw; cd $D/sw; n system fetch; sed -i 's/remote = "origin"/remote = ""/' .tessera/registries.toml; git commit -qam tolocal; n check; n mint dec Sixth; $(n mint dec Sixth | sed -n 's/.*next: //p'); n mint dec Sixth;  n mint wip "w"
stop
