cd /home/user/lab/verdict2/inst
for f in one-parent shortest-path missing-ledger-commit-skipped shallow-gives-up; do python3 myfaults.py $f tests/citations/test_check_old_ledgers.py > ../logs/f-$f.txt 2>&1; done
