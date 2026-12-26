cd /tmp/claude-0/s/575538055764/scratchpad/judge-rule
for g in "2 3 4 5 6 7 8 9" "10 11 12 13 14 15 16 17" "18 19 22 23 24 21 20 1"; do flock ../suite.lock timeout 900 /opt/tv/bin/python3 plant.py $g >> faults.out 2>&1; git -C mut checkout -q -- .; done
