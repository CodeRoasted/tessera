export PATH=/opt/tv/bin:$PATH
cd /tmp/claude-0/s/575538055764/scratchpad/wt-judge-safety; export PYTHONPATH=$PWD/src PYTHONDONTWRITEBYTECODE=1
flock ../suite.lock timeout 590 pytest -q -n 6 --dist worksteal -p no:cacheprovider --tb=short -rfE tests/engine/test_service_stores.py tests/engine/test_bounds.py tests/foundation/test_objectview_source.py tests/system/test_layout.py tests/doors/test_cli_help.py tests/doors/test_cli_wording.py tests/doors/test_cli_check_verdict.py
cd ../judge-safety/repo-f
flock ../../suite.lock timeout 590 python3 ../faults.py latemodes,ledgerlistmissing,movedproved tests/citations/test_foreign_history_rule.py
