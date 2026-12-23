#!/bin/sh
# replay.sh <main src> <trust src> <scratch> [case…]: each case twice on each build, 4 at a time, its last line printed.
cd "$(dirname "$0")"; m=$1; t=$2; s=$3; shift 3; [ $# -gt 0 ] || set -- case_*.py; mkdir -p "$s"
for c in "$@"; do for b in main trust; do for i in 1 2; do [ $b = main ] && p=$m || p=$t; echo "$c $b $i $p"; done; done; done |
xargs -P 4 -L 1 sh -c 'n=$(basename $0 .py); python3 -B $0 $3 '"$s"'/$n-$1-$2.d > '"$s"'/$n-$1-$2.log 2>&1; echo "$n $1 run $2: $(tail -1 '"$s"'/$n-$1-$2.log)"; rm -rf '"$s"'/$n-$1-$2.d' | sort
