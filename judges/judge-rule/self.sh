cd /tmp/claude-0/s/575538055764/scratchpad/judge-rule/self
export PATH=/opt/tv/bin:$PATH PYTHONPATH=$PWD/src
flock ../../suite.lock timeout 560 pytest tests/citations/test_judge_self.py -p no:cacheprovider -q --tb=short -rA > ../self.txt 2>&1
