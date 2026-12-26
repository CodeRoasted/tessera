# peak memory (KB) and seconds of the two git answers, on this project and on a folder that repeats itself (16^5 files)
S=/tmp/claude-0/s/575538055764/scratchpad; H=$S/short-trial/hostile.git
rm -rf $H; git init -q --bare $H; cd $H
b=$(echo x | git hash-object -w --stdin); t=$b; m="100644 blob"
for l in 1 2 3 4 5; do t=$(for i in $(seq 10 25); do printf '%s %s\t%0220d\n' "$m" $t $i; done | git mktree); m="040000 tree"; done
d=$(printf '100644 blob %s\tdoc.md\n' $b | git mktree)
c1=$(git -c user.name=t -c user.email=t@x commit-tree $d -m a </dev/null); c2=$(git -c user.name=t -c user.email=t@x commit-tree $t -p $c1 -m b </dev/null)
c3=$(git -c user.name=t -c user.email=t@x commit-tree $d -p $c2 -m c </dev/null)
m() { python3 -I -c 'import subprocess,resource,sys,time
t=time.time(); p=subprocess.run(sys.argv[1:],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
print(sys.argv[3:6], "exit",p.returncode,"%.1f s"%(time.time()-t), resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss//1024,"MB",len(p.stdout),"bytes",p.stderr[:120])' "$@"; }
x=$(git -C $S/wt-short rev-parse b29b85ad:docs/adr/ADR-001-declared-desired-state-read-from-the-default-branch.md)
echo project; m git --git-dir=$(git -C $S/wt-short rev-parse --absolute-git-dir) log --raw -m --root --no-renames --no-abbrev --format=%H --find-object=$x b29b85ad
m git --git-dir=$(git -C $S/wt-short rev-parse --absolute-git-dir) rev-list --objects --in-commit-order --reverse --topo-order b29b85ad
echo hostile; m git --git-dir=$H log --raw -m --root --no-renames --no-abbrev --format=%H --find-object=$b $c3
m git --git-dir=$H rev-list --objects --in-commit-order --reverse --topo-order $c3
