# stuck? the clone that holds the purged head is gone; what can the author of w do in a fresh clone
sed -n '1,/^git -C \$D\/U reflog/p' /dev/shm/p5-judge2/t25.sh > /dev/shm/p5-judge2/t27a.sh; cat >> /dev/shm/p5-judge2/t27a.sh <<'Y'
cd $D; rm -rf $D/b; git clone -q file://$D/U $D/fresh; cd $D/fresh; git checkout -q w; n mint dec "Second draft" | head -2; mkdir -p docs/dec; echo "See $(ls docs/dec | head -1 | sed 's/.md//')." > n.md; git add -A; git commit -qm second
n check; n draft stop --plan; n sync --plan; n explain E-RESOLVE-SHALLOW | head -12
echo "## by hand: draft again under a new id"; F=$(ls docs/dec/*-1.md | head -1); n fix --plan | tail -4; T=$(sed -n '1s/.*— //p' $F); git rm -q -f $F; n mint dec "$T" | head -2; n check;  n draft stop --plan | tail -7
stop
Y
exec bash /dev/shm/p5-judge2/t27a.sh low
