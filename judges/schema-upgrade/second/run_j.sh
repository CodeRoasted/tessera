cd /home/user/lab/verdict4
for j in "$@"; do python3 journeys.py ${CM:-87c3cab1} $j > logs/${PX:-j}-$j.txt 2>&1; echo "$j $?" >> logs/${PX:-j}-all.txt; done
