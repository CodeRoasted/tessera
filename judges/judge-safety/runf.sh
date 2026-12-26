export PATH=/opt/tv/bin:$PATH
cd /tmp/claude-0/s/575538055764/scratchpad/judge-safety/repo-f
T="tests/citations/test_foreign_history_read.py tests/citations/test_foreign_history_said.py"
for g in shallowcheck,waitforever,waitnotcounted,nolock,rawgitwords,nologline,exit0error,ledgerlistmissing sizelimit,cutcontents,cutlist,lazyfetch,nointerrupt,samememory,keepleft,movedproved onewatch,rawtitles,rawcandidate,prompt,latemodes,debtexit,plural,linefeed,maint,perscope; do
  flock ../../suite.lock timeout 800 python3 ../faults.py $g -m "not slow" $T
done
