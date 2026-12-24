cd /home/user/lab/verdict7/inst
python3 myfaults.py text-first-of-several tests/citations/test_check_old_found.py > ../logs/f-text-first-of-several.txt 2>&1
python3 myfaults.py place-before-text tests/citations/test_check_old_found.py > ../logs/f-place-before-text.txt 2>&1
python3 myfaults.py former-ignored tests/citations/test_check_former_prefix.py tests/citations/test_check_shape_ratchet_storage.py tests/citations/test_check_old_held.py > ../logs/f-former-ignored.txt 2>&1
