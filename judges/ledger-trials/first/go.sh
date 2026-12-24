# go.sh <out> <script> <fn...>: one after the other
o=$1; s=$2; shift 2; for f in "$@"; do timeout 300 /opt/numbers/venv/bin/python $s $f > ${OUT:-out}/$o-$f.txt 2>&1; done; echo done > ${OUT:-out}/$o.done
