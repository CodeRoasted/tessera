cd /dev/shm/p5-judge2; until [ -s mut.log ]; do sleep 2; done; pkill -f "p5-judge2/mw/src"; pkill -f "python mut.py"; pkill -f "ptest /dev/shm/p5-judge2/mw"
/opt/numbers/venv/bin/python mut3.py mC owners-moved stated-anyclone stated-anytitle place-removed place-exact killed-any killed-none local-noview fork-noroute reset-unseen-stale reset-unseen giveback-none giveback-any > mC.log 2>&1
