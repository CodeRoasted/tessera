cd /tmp/claude-0/s/575538055764/scratchpad/j3-rule
./run.sh x draft.txt -n 2 -rP tests/citations/test_j3_draft.py -k test_draft
J2SEEDS="$(seq -s' ' 1 24)" J2N=260 ./run.sh x rnd2.txt -n 4 -rA tests/citations/test_j3_random.py
J2SEEDS="$(seq -s' ' 31 54)" J2N=260 ./run.sh x rnd3.txt -n 4 -rA tests/citations/test_j3_random.py
