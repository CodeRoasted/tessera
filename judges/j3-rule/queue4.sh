cd /tmp/claude-0/s/575538055764/scratchpad/j3-rule
bash base.sh; export T="tests/citations/test_foreign_history_rule.py tests/documents/test_forms.py"
for b in "F2 F3" "F1 F4" "F5 F6" "F7 F8" "F9 F10" "F11 F12" "F13 F14" "F15 F16" "F17 F18"; do flock ../suite.lock python3 plant.py $b >> plants.txt 2>&1; done; echo done >> plants.txt
