cd /tmp/claude-0/s/575538055764/scratchpad/wt-j2-safety; export PATH=/opt/tv/bin:$PATH PYTHONPATH=$PWD/src; L=/tmp/claude-0/s/575538055764/scratchpad/suite.lock; O=/tmp/claude-0/s/575538055764/scratchpad/j2-safety
p(){ n=$1; shift; flock $L timeout 590 pytest -q -n 6 --dist worksteal -p no:cacheprovider --tb=short -rf "$@" > $O/old_$n.txt 2>&1; echo "$n rc=$?" >> $O/old.txt; tail -3 $O/old_$n.txt >> $O/old.txt; }
rm -f $O/old.txt
p stop tests/engine/test_engine_stop.py tests/engine/test_engine_ending.py tests/engine/test_engine_package_changed.py tests/engine/test_engine_interim.py
p scopes $(ls tests/citations/test_scopes*.py)
p fh -m "not slow" tests/citations/test_foreign_history_read.py tests/citations/test_foreign_history_said.py
p fix -k "fix or was or clear or merge_hook" tests/doors tests/recovery
p layout tests/system/test_layout.py tests/foundation/test_objectview_source.py tests/engine/test_service_stores.py tests/doors/test_cli_merge_hook.py tests/registries/test_adoption_first_configuration.py tests/engine/test_engine_endpoint_table.py tests/engine/test_engine_cost.py
