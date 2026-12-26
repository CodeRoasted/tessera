JN=8000 pytest -q -p no:cacheprovider tests/citations/test_judge_a.py -k "copies" 
JN=4000 pytest -q -p no:cacheprovider tests/citations/test_judge_a.py -k "pairs" 
JN=7 pytest -q -p no:cacheprovider tests/citations/test_judge_a.py -k "bomb" 
