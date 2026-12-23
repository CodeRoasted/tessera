from sh import *
from p2 import base,H
H('UG-1.6 in its order, then UG-15.5 as written, remote')
r=base('u1'); r('tessr setup agents --edit AGENTS.md; git add -A; git commit -qm agents; git push -q origin main'); r.b='new'
r('tessr setup agents'); r.bump(); r('tessr setup agents'); r('tessr setup hooks'); r('git status --short'); r('tessr check')
r('git switch -c schema-bump'); r('git commit -m "Move the configuration to schema 15" .tessera/registries.toml'); r('git push -u origin schema-bump')
r('git switch -q main; git merge -q --no-ff -m m schema-bump; git push -q origin main; tessr check --tree default'); r('tessr setup agents'); r('git status --short; git diff | head -40'); r('git add -A; git commit -m agents'); r.stop()
