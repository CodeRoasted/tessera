export OUT=out4; mkdir -p out4
sh go.sh h t20.py h1 h2 h3 h4 h5
sh go.sh q t31.py n8 adopt_kept also_kept json_kept
sh go.sh r t26.py rf rf3 rk ra
sh go.sh k t17.py k1 k3 k4 k5
sh go.sh m t23.py h6 m1 m2 m3 m4 race
sh go.sh c t22.py rows_ names bad refused moved
sh go.sh w t21.py rewound_purge two_purges_apart clear_back pub_back pub_back2
sh go.sh c t24.py x
sh go.sh d t1.py trace1 trace1b
sh go.sh d t4.py p1 p1b
sh go.sh d t8.py l4a l4c tr1w tr1x
sh go.sh d t12.py rel
