cd /tmp/claude-0/s/575538055764/scratchpad/judge-rule
while pgrep -f "plant.sh" >/dev/null; do sleep 3; done
flock ../suite.lock timeout 900 /opt/tv/bin/python3 plant2.py > plant2.out 2>&1
git -C mut checkout -q -- .
