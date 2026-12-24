import sys,subprocess,os,shutil
MD='src/tessr/documents/markdown.py';ID='src/tessr/citations/identity.py';GI='src/tessr/foundation/gitio.py';CK='src/tessr/citations/check.py';CI='src/tessr/citations/citations.py'
C='tests/citations/test_check_conflict_markers.py tests/citations/test_check_conflict.py tests/citations/test_check_conflict_blocks.py tests/documents/test_markdown_top_headings.py'.split()
G='tests/citations/test_identity_git_settings.py tests/citations/test_check_git_environment.py'.split()
F={
'c1-nothing-is-text':(MD,"return conflicts([marker for marker in markers if marker[0] not in shown])","return conflicts(markers)",C),
'c2-whole-blocks-aside':(MD,"        shown |= _shown(markers[bisect_left(numbers, first):bisect_right(numbers, last)])","        within = [n for n in numbers if first <= n <= last]\n        if _shown([m for m in markers if m[0] in within]):\n            shown |= set(range(min(within), max(within) + 1))",C),
'c3-nested-not-followed':(MD,"        elif halves:\n            first, middle = heappop(halves)","        elif halves:\n            first, middle = heappop(halves)\n            halves.clear(); opened.clear()",C),
'c4-middle-to-first-opening':(MD,"heappush(halves, (-opened.pop(), number))","heappush(halves, (-opened.pop(0), number))",C),
'c5-closing-to-first':(MD,"(-opened.pop(), number)","(opened.pop(), number)",C),
'c6-html-not-text':(MD,"    for first, last in _code_blocks(root):","    for first, last in _code_blocks(root, ('code_block',)):",C),
'c7-old-next':(CK,"    if conflict.coded:","    if False:",C),
'c8-html-coded':(MD,'_code_blocks(document.root, ("code_block",))','_code_blocks(document.root)',C),
'c9-unfinished-forgotten':(MD,"                unfinished = opened, middle","                pass",C),
'c10-front-matter-skipped':(MD,"for line in lines\n               if OPENING","for line in read\n               if OPENING",C),
'c11-markers-not-blanked':(MD,"_blank(line) if line.number in blank else line","line",C),
'c12-last-line-of-block-out':(MD,"bisect_right(numbers, last)","bisect_left(numbers, last)",C),
'c13-cr-only-missed':(MD,'or b"\\r" in data and _OPENING_LINE_CR.search(data))',")",C),
'g1-log-m':(ID,'"log", "--diff-merges=separate"','"log", "-m"',G),
'g2-setting-before-the-user':(GI,"f\"{env.get(SETTINGS_ENV, '')} {_SETTINGS}\".lstrip()","f\"{_SETTINGS} {env.get(SETTINGS_ENV, '')}\".rstrip()",G),
'g3-user-parameters-lost':(GI,"f\"{env.get(SETTINGS_ENV, '')} {_SETTINGS}\".lstrip()","_SETTINGS",G),
'g4-no-signature':(GI,"'log.showSignature'='false' ","",G),
'g5-no-diffMerges':(GI,"'log.diffMerges'='separate' ","",G),
'g6-no-logOutputEncoding':(GI," 'i18n.logOutputEncoding'='UTF-8' \"",' "',G),
'g7-no-commitEncoding':(GI,"\"'i18n.commitEncoding'='UTF-8'\"",'""',G),
'g8-icase-kept':(GI,', "GIT_ICASE_PATHSPECS")',")",G),
'g9-literal-kept':(GI,'("GIT_LITERAL_PATHSPECS", ','(',G),
'g10-glob-kept':(GI,'"GIT_GLOB_PATHSPECS", ','',G),
}
for n in sys.argv[1:]:
    p,a,b,t=F[n]; d=f'/dev/shm/v8-fault-{n}'; shutil.rmtree(d,ignore_errors=True); os.makedirs(d)
    subprocess.run(f'git -C /home/user/tessera archive e16774d2 | tar x -C {d} && cd {d} && git init -q && git add -A && git -c user.name=x -c user.email=x@x commit -qm x',shell=True,check=True)
    s=open(f'{d}/{p}').read(); assert s.count(a)==1,(n,s.count(a)); open(f'{d}/{p}','w').write(s.replace(a,b))
    e={k:v for k,v in os.environ.items() if k!='PYTHONPATH'}
    r=subprocess.run([sys.executable,'-m','pytest','-q','--tb=no','-p','no:cacheprovider','-x',*t],cwd=d,env={**e,'PWD':d},capture_output=True,text=True)
    l=[x for x in r.stdout.splitlines() if x.startswith(('FAILED','ERROR'))]
    print(('CAUGHT ' if l else 'MISSED ')+n,(r.stdout.strip() or r.stderr[-300:]).splitlines()[-1],(l or [''])[0][:170],flush=True); shutil.rmtree(d,ignore_errors=True)
