#!/bin/bash
# batch.sh <logname> <command>...   each argument one command, run in order in the lane
l=$1; shift; for c in "$@"; do echo "\$ $c"; s=$SECONDS; bash -c "$c"; echo "= rc $? in $((SECONDS-s)) s"; done >> logs/$l.txt 2>&1
