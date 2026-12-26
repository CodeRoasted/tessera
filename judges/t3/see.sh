#!/bin/bash
f=/tmp/claude-0/s/575538055764/scratchpad/t3/$1.txt
for i in $(seq ${2:-56}); do grep -q '^exit' $f 2>/dev/null && break; sleep 2; done
grep -E '^E  |^FAILED|s call|passed|failed|^exit|^_+ ' $f | cut -c1-${3:-420}
