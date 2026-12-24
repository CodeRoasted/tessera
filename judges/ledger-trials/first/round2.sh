export OUT=out2
sh go.sh w t21.py rewound_purge two_purges two_purges_apart clear_back pub_back pub_back2
sh go.sh c t1.py trace1 trace1b
sh go.sh c t4.py p1 p1b
sh go.sh c t8.py l4a l4b l4c tr1w tr1x
sh go.sh c t12.py rel rel2
sh go.sh c t15.py L3p
sh go.sh c t5.py b2 p5b
sh go.sh c t10.py l_fork l_purged
