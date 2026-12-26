S=/tmp/claude-0/s/575538055764/scratchpad; L=$S/suite.lock; O=$S/j2-safety; export PATH=/opt/tv/bin:$PATH; rm -f $O/old2.txt
p(){ n=$1; shift; PYTHONPATH=$PWD/src flock $L timeout 590 pytest -q -n 6 --dist worksteal -p no:cacheprovider --tb=short -rf "$@" > $O/old_$n.txt 2>&1; echo "$n rc=$?" >> $O/old2.txt; tail -4 $O/old_$n.txt >> $O/old2.txt; }
cd $S/wt-j2-safety; p sc1 $(ls tests/citations/test_scopes_[e-z]*.py); p sc2 tests/citations/test_scopes.py tests/citations/test_scopes_citers_promises.py
cd $O/fixed; git init -q . 2>/dev/null; p fixed tests/citations/test_foreign_history_rule.py tests/citations/test_foreign_history_said.py tests/citations/test_foreign_history_read.py
