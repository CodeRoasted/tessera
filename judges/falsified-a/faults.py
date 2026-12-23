"""usage: faults.py NAME... | list ; each fault planted in its own copy of b8e8ab3c, the tests of its subject run"""
import sys,subprocess,os,shutil,re
MD='src/tessr/documents/markdown.py';ID='src/tessr/citations/identity.py';GI='src/tessr/foundation/gitio.py';CK='src/tessr/citations/check.py'
C='tests/citations/test_check_conflict.py tests/citations/test_check_conflict_markers.py tests/documents/test_markdown_top_headings.py'.split()
S='tests/citations/test_identity_section_moved_file.py'.split()
G='tests/citations/test_identity_git_settings.py'.split()
F={
'c1-nothing-is-text':(MD,"return conflicts([marker for marker in markers if marker[0] not in shown])","return conflicts(markers)",C),
'c2-text-across-blocks':(MD,"    for first, last in _code_blocks(root):\n        within = markers[bisect_left(numbers, first):bisect_right(numbers, last)]","    for within in [[m for m in markers if any(a <= m[0] <= b for a, b in _code_blocks(root))]]:",C),
'c3-html-block-not-text':(MD,"    for first, last in _code_blocks(root):","    for first, last in _code_blocks(root, ('code_block',)):",C),
'c4-old-next':(CK,"    if conflict.coded:","    if False:",C),
'c5-coded-in-prose-too':(MD,"not code.isdisjoint(conflict)","True",C),
'c6-unfinished-forgotten':(MD,"        if OPENING.match(text):\n            if opened","        if OPENING.match(text) and middle is None:\n            if opened",C),
'c7-front-matter-skipped':(MD,"markers = [(line.number, line.text) for line in lines","markers = [(line.number, line.text) for line in read",C),
'c8-markers-not-blanked':(MD,"_blank(line) if line.number in blank else line","line",C),
'c9-first-only':(MD,"for conflict in found]","for conflict in found[:1]]",C),
'c10-html-coded':(MD,'_code_blocks(document.root, ("code_block",))','_code_blocks(document.root)',C),
'c11-cr-lines-missed':(MD,'or b"\\r" in data and _OPENING_LINE_CR.search(data))',")",C),
's1-move-not-followed':(ID,"        if continued is not None:","        if False:",S),
's2-body-not-compared':(ID,"and move.covers(then.address, move.source_title, then.body)]","and move.address == then.address] if False else [replace(m, source_title=then.title, source_body=then.body) for m in sections if isinstance(m, SectionMove) and m.source == then.address]",S),
's3-first-state-only':(ID,"for index, (label, blob, step_reader) in enumerate(states):","for index, (label, blob, step_reader) in enumerate(states[:1]):",S),
's4-drop-read-as-nothing':(ID,"            if paired == DROPPED_TARGET:\n                return Lineage(False, then.address","            if paired == DROPPED_TARGET:\n                return None\n                return Lineage(False, then.address",S),
's5-other-entry-ignored':(ID,"            if isinstance(paired, str):\n                return Lineage(True, paired, then.title, label, PAIRED, moved=moved)\n            if paired is not None:","            if isinstance(paired, str):\n                return None\n            if paired is not None:",S),
's6-second-move-ignored':(ID,"lineage = self._lineage(entry, paired, (label, step_reader), states[index + 1:], sections)","lineage = self._lineage(entry, paired, (label, step_reader), [], sections)",S),
's7-provisional-title-not-read':(ID,"lines = tuple(replace(move, source_title=granted(move.source_title), target_title=granted(move.target_title))\n                      for move in moves)","lines = tuple(moves)",S),
's8-commit-not-named':(ID,"lineage = replace(lineage, step=label, kind=PAIRED)","lineage = replace(lineage, kind=PAIRED)",S),
'g1-log-m':(ID,'"log", "--diff-merges=separate"','"log", "-m"',G),
'g2-signature-not-off':(GI,"        env.update(_unsigned(env))\n","",G),
'g3-user-count-overwritten':(GI,'count = env.get("GIT_CONFIG_COUNT") or "0"','count = "0"',G),
'g4-first-parent-merges':(ID,'"--diff-merges=separate"','"--diff-merges=first-parent"',G),
}
if sys.argv[1]=='list': print(*F); raise SystemExit
base='/dev/shm/v3-fault'
for n in sys.argv[1:]:
    p,a,b,t=F[n]; d=f'{base}-{n}'; shutil.rmtree(d,ignore_errors=True); os.makedirs(d)
    subprocess.run(f'git -C /home/user/tessera archive b8e8ab3c | tar x -C {d} && cd {d} && git init -q && git add -A && git -c user.name=x -c user.email=x@x commit -qm x',shell=True,check=True)
    s=open(f'{d}/{p}').read(); assert s.count(a)==1,(n,s.count(a)); open(f'{d}/{p}','w').write(s.replace(a,b))
    r=subprocess.run([sys.executable,'-m','pytest','-q','--tb=no','-p','no:cacheprovider',*t],cwd=d,env={**os.environ,'PWD':d},capture_output=True,text=True)
    lines=[l for l in r.stdout.splitlines() if l.startswith(('FAILED','ERROR'))]
    print(('CAUGHT ' if lines else 'MISSED ')+n,(r.stdout.strip() or r.stderr.strip()[-300:] or 'nothing').splitlines()[-1]); [print('   ',l[:200]) for l in lines[:4]]; sys.stdout.flush()
    shutil.rmtree(d,ignore_errors=True)
