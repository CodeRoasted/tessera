export PATH=/opt/tv/bin:$PATH
cd /tmp/claude-0/s/575538055764/scratchpad/wt-judge-safety; export PYTHONPATH=$PWD/src PYTHONDONTWRITEBYTECODE=1
P="timeout 590 pytest -q -n 6 --dist worksteal -p no:cacheprovider --tb=short -rfE"
flock ../suite.lock $P tests/engine/test_engine_write_steps.py tests/engine/test_engine_plan_bodies.py tests/engine/test_engine_full_disk_refusals.py tests/engine/test_engine_full_disk.py
flock ../suite.lock $P tests/engine/test_service_stores.py tests/foundation/test_objectview_source.py tests/system/test_layout.py tests/engine/test_engine_protocol*.py tests/doors/test_cli_help.py tests/doors/test_cli_wording.py tests/doors/test_cli_check_verdict.py
flock ../suite.lock $P tests/recovery/test_clear*.py
flock ../suite.lock $P tests/citations/test_scopes_renames.py tests/citations/test_scopes.py tests/citations/test_check_fix_plan.py tests/citations/test_check_debt_fix.py
cd ../judge-safety/repo-x; rm -f tests/tests_judge.py tests/citations/test_judge_*.py; export PYTHONPATH=$PWD/src
flock ../../suite.lock $P -m "not slow" tests/citations/test_foreign_history_read.py tests/citations/test_foreign_history_said.py tests/citations/test_foreign_history_rule.py
flock ../../suite.lock $P -m slow tests/citations/test_foreign_history_read.py
