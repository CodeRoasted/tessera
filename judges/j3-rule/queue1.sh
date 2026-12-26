cd /tmp/claude-0/s/575538055764/scratchpad/j3-rule
[ -s red.txt ] || ./run.sh x red.txt -n 5 -rP tests/citations/test_j3_red.py -k test_red
./run.sh x self.txt tests/citations/test_j3_self.py::test_self -rA
