cd /tmp/claude-0/s/575538055764/scratchpad/wt-judge-rule
export PATH=/opt/tv/bin:$PATH PYTHONPATH=$PWD/src
flock ../suite.lock timeout 400 pytest tests/citations/test_judge_more.py tests/citations/test_judge_rule.py tests/citations/test_foreign_history_rule.py -n 6 --dist worksteal -p no:cacheprovider -q --tb=line -rA > ../judge-rule/repaired.txt 2>&1
