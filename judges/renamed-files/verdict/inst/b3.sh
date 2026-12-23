cd /home/user/lab/verdict2/inst
for f in draft-new minted-draft-by-place; do python3 myfaults.py $f tests/registries/test_drafted_caps.py tests/citations/test_check_old_held.py > ../logs/f-$f.txt 2>&1; done
