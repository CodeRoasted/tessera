# makes U (bare), clone a with dec, wip(table text), log
mk() { git init -q --bare $D/U; git clone -q $D/U $D/a 2>/dev/null; cd $D/a; mkdir -p .tessera docs/dec docs/log
cat > .tessera/registries.toml <<'T'
schema = 15

[project]
name = "acme"

[allocator]
remote = "origin"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "table"
column = "Work"
key = "text"
T
printf '# Work\n\n| Work | Note |\n|---|---|\n' > docs/wip.md; echo '# Notes' > README.md; git add -A; git commit -qm base; git push -q origin main; git remote set-head origin -a >/dev/null; }
