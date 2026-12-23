D=$1; cd $D/p2; export PATH=$D/venv/bin:$PATH; TIMEFORMAT='%R s wall, %U s user'
cold(){ find . -name __pycache__ -prune -exec rm -rf {} +; }
one(){ python -m pytest -p no:cacheprovider -q -n 4 --dist worksteal --basetemp=$D/bt-w -m "not slow" -k test_a_well_formed_shard_is_read 2>&1 | tail -1; }
for i in 1; do
cold; echo "cold, as today"; time one
cold; echo "cold, warm_tests.py first"; time { python tools/warm_tests.py; one; }
done
echo "already warm"; time one
