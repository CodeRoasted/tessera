# What fails on main in this container

No whole run of the suite on main exists here: at load 15 to 20 on 4 cores it reached 15 % in 50 minutes, with about 180
errors at set-up and 6 failures, and it was stopped before it printed their names. So a red test in an older file proves
nothing alone. Compare like with like:

1. Run the older files on your clone. 2. Run each file that has a red test on main, at `S/work/base` (detached at
`origin/main`, never edited), with the same command, the same `-n`. 3. Only a test red here and green there is yours.
Give both outputs in your report. A set-up error that goes away when the test runs alone comes from the load: say so.
