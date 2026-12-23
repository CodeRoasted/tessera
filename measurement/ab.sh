# the twelve files' slices, all of them, as the six parts would run them: tree $2, label $1
D=$1; tree=$2; cd $D/$tree; export PATH=$D/venv/bin:$PATH
F=$(python -I - $D <<'P'
import re,sys
s=open(sys.argv[1]+'/p1/tests/support/order.py').read(); a=s.index('WHOLE_FILES = {'); print(*re.findall(r'"(tests/[^"]+)"',s[a:s.index('}',a)]))
P
)
mkdir -p $D/out/ab-$tree
for k in ${3:-1 2 3 4 5 6}; do
 s=$(date +%s.%N)
 SUITETIMER_OUT=$D/out/ab-$tree PYTHONPATH=$D/tool python -m pytest -p suitetimer -p no:cacheprovider -q -rfE --basetemp=$D/bt-ab-$tree -n 4 --dist worksteal -m "not slow" --shard $k/6 $F > $D/out/ab-$tree-$k.log 2>&1
 echo "$tree part $k: $(python3 -c "import time;print(round(time.time()-$s,1))") s | $(tail -1 $D/out/ab-$tree-$k.log)"
done
