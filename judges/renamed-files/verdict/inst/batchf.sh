#!/bin/bash
cd /home/user/lab/verdict2/inst; for f in "$@"; do python3 myfaults.py $f > ../logs/f-$f.txt 2>&1; done
