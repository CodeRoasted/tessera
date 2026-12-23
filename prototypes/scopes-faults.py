"""usage: faults.py <proto> <name>... : each fault planted alone in a copy of the prototype; the tests it must redden."""
import shutil, subprocess, sys
from pathlib import Path
S='src/tessr/citations/scopes.py'; SV='src/tessr/engine/service.py'; A='tests/citations/test_scopes_source'
REC='        beside(git, scope, SOURCE).write_text(url, "utf-8")\n'
F={
'mirror-not-recorded':(S,REC,'        if moves:\n    '+REC,A+'.py','mirror'),
'recorded-before-the-fetch':(S,'    held = store_git(path)\n    _drop_incoming(held)\n','    held = store_git(path)\n    _drop_incoming(held)\n    beside(git, scope, SOURCE).write_text(url, "utf-8")\n',A+'.py','replaced_nothing'),
'no-url-never-counts':(S,'else url_alone(git, state, scope)','else False',A+'_history.py','control or shallow'),
'no-url-always-counts':(S,'else url_alone(git, state, scope)','else True',A+'_history.py','not control'),
'any-scope':(S,'''_url_at(git, f"{commit}:{REGISTRIES_FILE}", scope) in (None, url)''','''all(_url_at(git, f"{commit}:{REGISTRIES_FILE}", one) in (None, url) for one in ("pub", "lib"))''',A+'_history.py','one_url'),
'no-horizon':(S,'state.coordinate, state.horizon\n    if tip is None','state.coordinate, None\n    if tip is None',A+'_history.py','horizon'),
'head-not-default':(S,'walked = git.check("rev-list", "--full-history", tip,','walked = git.check("rev-list", "--full-history", "HEAD",',A+'_history.py','one_url'),
'absent-is-another':(S,'scope) in (None, url)','scope) == url',A+'_history.py','control'),
'normalised':(S,'    return url == state.scopes[scope] if url','    return re.sub("//.*@", "//", url).rstrip("/") == re.sub("//.*@", "//", state.scopes[scope]).rstrip("/") if url',A+'.py','no_store'),
'warm-key':(SV,'            _keyed(digest, *_disk_item(os.path.join(os.fsencode(self.git.git_dir()','            0 and _keyed(digest, *_disk_item(os.path.join(os.fsencode(self.git.git_dir()',A+'_reads.py','editor'),
'failure-any-url':(S,'return found if of_table(git, state, scope, lines[2] if len(lines) == 3 else None) else None','return found',A+'.py','old_url_delays or replaced_nothing'),
'failure-never':(S,'return found if of_table(git, state, scope, lines[2] if len(lines) == 3 else None) else None','return None',A+'.py','url_in_force'),
'dev6-records-dropped':(S,'def of_table(git: Git, state: DesiredState, scope: str, url: str | None) -> bool:\n','def of_table(git: Git, state: DesiredState, scope: str, url: str | None) -> bool:\n    if url is None and beside(git, scope, FAILED).exists() | beside(git, scope, UNREAD).exists():\n        return False\n',A+'_history.py','older_build'),
'unread-any-url':(S,' if of_table(git, state, scope, url[0] if url else None) else None\n','\n',A+'.py','kept_out or replaced_nothing'),
'branch-url':(S,'    return url == state.scopes[scope] if url','    import tomllib as t\n    now = t.loads((git.worktree / REGISTRIES_FILE).read_text())["scopes"].get(scope, {}).get("url")\n    return url == now if url',A+'.py','worktree or branch'),
'export-raw':('src/tessr/citations/knowledge.py','foreign_scopes.opened(self.graph.git, self.graph.index, self.state, scope)','foreign_scopes.opened(self.graph.git, self.graph.index, __import__("dataclasses").replace(self.state, scopes={}), scope)',A+'_reads.py','export'),
'hint-raw':('src/tessr/citations/hints.py','scopes.opened(graph.git, graph.index, graph.state, scope)','scopes.opened(graph.git, graph.index, __import__("dataclasses").replace(graph.state, scopes={}), scope)',A+'_reads.py','hint'),
'shallow-never':(S,'    if tip is None:\n        return True\n    key','    if git.is_shallow():\n        return False\n    if tip is None:\n        return True\n    key',A+'_history.py','shallow'),
'text-not-toml':(S,'''        found = tomllib.loads(data.decode("utf-8")) if data is not None else {}
        return found.get("scopes", {}).get(scope, {}).get("url")''','''        found = re.findall(r"""url = ["'](.*?)["']""", data.decode("utf-8")) if data is not None and f"[scopes.{scope}]" in data.decode() else [None]
        return found[-1]''',A+'_history.py','one_url or gave_another'),
'kept-names-old':(S,' and counts(git, state, scope) else None','',A+'.py','cannot_read'),
'history-over-record':(S,'    return url == state.scopes[scope] if url is not None else','    return url == state.scopes[scope] and url_alone(git, state, scope) if url is not None else',A+'.py '+A+'_history.py','written_back or reads_no_history'),
}
base=Path(sys.argv[1]).resolve()
for name in sys.argv[2:] or F:
    path,old,new,files,k=F[name]
    d=base.parent/'faults'/name; shutil.rmtree(d,ignore_errors=True); d.mkdir(parents=True)
    for part in ('src','tests','pyproject.toml','tools','ci'): 
        s=base/part; shutil.copytree(s,d/part,ignore=shutil.ignore_patterns('__pycache__')) if s.is_dir() else shutil.copy(s,d/part)
    t=(d/path).read_text(); assert old in t,name; (d/path).write_text(t.replace(old,new))
    r=subprocess.run([sys.executable,'-m','pytest','-q','--tb=line','-p','no:cacheprovider','-k',k,*files.split()],cwd=d,capture_output=True,text=True)
    print('##',name,r.stdout.strip().splitlines()[-1]); print('\n'.join(l[:220] for l in r.stdout.splitlines() if l.startswith(('FAILED','ERROR'))),flush=True)
