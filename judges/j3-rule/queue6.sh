cd /tmp/claude-0/s/575538055764/scratchpad/j3-rule
export T="tests/citations/test_foreign_history_rule.py tests/citations/test_foreign_history_read.py tests/citations/test_foreign_history_said.py tests/documents/test_forms.py"
for b in "F1 F4 F5" "F6 F7 F9" "F10 F11 F12" "F13 F14 F17" "F15 F16 F18 F8"; do flock ../suite.lock python3 plant.py $b >> plants.txt 2>&1; done; echo done >> plants.txt
