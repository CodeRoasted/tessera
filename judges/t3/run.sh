#!/bin/bash
# run.sh <out> <tree> <n> <file(s)> <-k expr> [more]
export PATH=/opt/tv/bin:$PATH; cd "$2"; export PYTHONPATH=$PWD/src
flock /tmp/claude-0/s/575538055764/scratchpad/suite.lock timeout 570 pytest $4 -k "$5" -n $3 --dist worksteal -p no:cacheprovider -q --tb=short --durations=15 "${@:6}" > /tmp/claude-0/s/575538055764/scratchpad/t3/$1.txt 2>&1; echo "exit $?" >> /tmp/claude-0/s/575538055764/scratchpad/t3/$1.txt
