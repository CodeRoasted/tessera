#!/bin/bash
cd /home/user/lab/verdict7/inst; for f in "$@"; do /home/user/lab/slot part python3 myfaults.py $f >> ../logs/faults.txt 2>&1; done
