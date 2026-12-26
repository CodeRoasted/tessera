#!/bin/bash
# run.sh wt|ref args
S=/tmp/claude-0/s/575538055764/scratchpad; export PATH=/opt/tv/bin:$PATH
if [ $1 = wt ]; then cd $S/wt-tests; else cd $S/rule/ref; cp $S/wt-tests/tests/support/foreign_*.py tests/support/; cp $S/wt-tests/tests/citations/test_foreign_history_*.py tests/citations/; fi
PYTHONPATH=$PWD/src flock $S/suite.lock timeout 580 pytest -q -p no:cacheprovider -n 6 --dist worksteal --durations=8 -rA tests/citations/test_foreign_history_rule.py "${@:2}" > $S/rule/$1.log 2>&1
grep -E "^(FAILED|ERROR|PASSED)|passed|failed|s call" $S/rule/$1.log | cut -c1-420
