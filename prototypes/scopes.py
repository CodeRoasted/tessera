import re,sys
from pathlib import Path
root=Path(sys.argv[1]); up='--up' in sys.argv
def sub(p,pairs):
    f=root/p; t=f.read_text()
    for a,b,*n in pairs:
        n=n[0] if n else 1
        assert t.count(a)==n,(p,a,t.count(a)); t=t.replace(a,b)
    f.write_text(t)
S='src/tessr/citations/scopes.py'
sub(S,[
('RETRY_SECONDS = 600\n','''SOURCE = ".url"
"""Beside a store, the URL its refs were fetched from."""
RETRY_SECONDS = 600
'''),
('def store_git(path: Path) -> Git:','''def _url_at(git: Git, spec: str, scope: str) -> str | None:
    data = git.read_paths([spec])[spec]
    try:
        found = tomllib.loads(data.decode("utf-8")) if data is not None else {}
        return found.get("scopes", {}).get(scope, {}).get("url")
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, AttributeError):
        return None


_ALONE: dict[tuple, bool] = {}


def url_alone(git: Git, state: DesiredState, scope: str) -> bool:
    """Whether no commit of the Default branch, down to the horizon, gave `scope` another URL than its table's."""
    url, tip, start = state.scopes[scope], state.coordinate, state.horizon
    if tip is None:
        return True
    key = (str(git.git_dir()), tip, start, scope, url, git.is_shallow())
    if key not in _ALONE:
        walked = git.check("rev-list", "--full-history", tip, *([f"^{start}"] if start else []), "--",
                           REGISTRIES_FILE).text.split()
        _ALONE[key] = all(_url_at(git, f"{commit}:{REGISTRIES_FILE}", scope) in (None, url)
                          for commit in [*walked, *([start] if start else [])])
    return _ALONE[key]


def of_table(git: Git, state: DesiredState, scope: str, url: str | None) -> bool:
    """Whether what a fetch from `url` left is of the table of `scope`; None, a record that names no URL."""
    if scope not in state.scopes:
        return True
    return url == state.scopes[scope] if url is not None else url_alone(git, state, scope)


def source(git: Git, scope: str) -> str | None:
    try:
        return beside(git, scope, SOURCE).read_text("utf-8")
    except FileNotFoundError:
        return None


def counts(git: Git, state: DesiredState, scope: str) -> bool:
    return of_table(git, state, scope, source(git, scope))


def store_git(path: Path) -> Git:'''),
('def fetch(git: Git, scope: str, url: str, until','def fetch(git: Git, state: DesiredState, scope: str, until'),
('    if lazy:\n        last = last_failure(git, scope)','    url = state.scopes[scope]\n    if lazy:\n        last = last_failure(git, state, scope)'),
('return _fetch(git, scope, url, until, held_slot, pulse)','return _fetch(git, state, scope, url, until, held_slot, pulse)'),
('def _fetch(git: Git, scope: str, url','def _fetch(git: Git, state: DesiredState, scope: str, url'),
('_failed(failed, scope, TOO_LONG)','_failed(failed, scope, TOO_LONG, url)'),
('_failed(failed, scope, first_error(made.stderr))','_failed(failed, scope, first_error(made.stderr), url)'),
('reason if result is None else first_error(result.stderr))','reason if result is None else first_error(result.stderr), url)'),
('unread.write_text(f"{tip} {schema}\\n", "utf-8")','unread.write_text(f"{tip} {schema}\\n{url}\\n", "utf-8")'),
('        moved = bool(moves)\n','        moved = bool(moves)\n        beside(git, scope, SOURCE).write_text(url, "utf-8")\n'),
('def _failed(path: Path, scope: str, error: str) -> Fetch:\n    path.write_text(f"{time.time():.3f}\\n{error}\\n"','def _failed(path: Path, scope: str, error: str, url: str) -> Fetch:\n    path.write_text(f"{time.time():.3f}\\n{error}\\n{url}\\n"'),
('def last_failure(git: Git, scope','def last_failure(git: Git, state: DesiredState, scope'),
('        return Failure(float(lines[0]), lines[1]) if len(lines) == 2 else None','        found = Failure(float(lines[0]), lines[1]) if len(lines) in (2, 3) else None\n        return found if of_table(git, state, scope, lines[2] if len(lines) == 3 else None) else None'),
('def last_unread(git: Git, scope','def last_unread(git: Git, state: DesiredState, scope'),
('def fetch_all(git: Git, declared: dict[str, str], lazy','def fetch_all(git: Git, declared: DesiredState, lazy'),
('for scope in sorted(declared)\n            if (fetched := fetch(git, scope, declared[scope], until','for scope in sorted(declared.scopes)\n            if (fetched := fetch(git, declared, scope, until'),
('for suffix in (FAILED, UNREAD):','for suffix in (FAILED, UNREAD, SOURCE):'),
('def coordinate(git: Git, scope','def coordinate(git: Git, state: DesiredState, scope'),
('''    path = store(git, scope)
    if not (path / "HEAD").is_file():
        return None
    refs = held_refs(path)''','''    path = store(git, scope)
    if not (path / "HEAD").is_file() or not counts(git, state, scope):
        return None
    refs = held_refs(path)'''),
('def opened(git: Git, index: DerivedIndex, scope','def opened(git: Git, index: DerivedIndex, state: DesiredState, scope'),
('''    path = store(git, scope)
    if not (path / "HEAD").is_file():
        return None
    held = store_git(path)''','''    path = store(git, scope)
    if not (path / "HEAD").is_file() or not counts(git, state, scope):
        return None
    held = store_git(path)'''),
('opened(git, index, scope)','opened(git, index, state, scope)',3),
('opened(git, index, citation.scope)','opened(git, index, state, citation.scope)'),
('opened(local.git, local.index, scope)','opened(local.git, local.index, local.state, scope)'),
(':= last_failure(git, scope)',':= last_failure(git, self.state, scope)'),
(':= last_unread(git, scope)',':= last_unread(git, self.state, scope)'),
('= last_unread(git, scope) if view is None','= last_unread(git, state, scope) if view is None'),
('    unread: dict[str, Unread] = field(default_factory=dict)\n','    unread: dict[str, Unread] = field(default_factory=dict)\n    state: DesiredState | None = None\n'),
('    out = Judged()\n','    out = Judged(state=state)\n'),
]+([
('kept=held_refs(path).get(TIP_REF))','kept=held_refs(path).get(TIP_REF) if counts(git, state, scope) else None)'),
('''    record = _unread_record(git, scope)
    if record is not None:
        return None if reads_schema''','''    record = _unread_record(git, state, scope)
    if record is not None:
        return None if reads_schema'''),
('def outlived(git: Git, scope','def outlived(git: Git, state: DesiredState, scope'),
('    record = _unread_record(git, scope)\n    return record','    record = _unread_record(git, state, scope)\n    return record'),
('def _unread_record(git: Git, scope','def _unread_record(git: Git, state: DesiredState, scope'),
('''        tip, schema = beside(git, scope, UNREAD).read_text("utf-8").split()
        return Unread(tip, int(schema))''','''        tip, schema, *url = beside(git, scope, UNREAD).read_text("utf-8").split()
        return Unread(tip, int(schema)) if of_table(git, state, scope, url[0] if url else None) else None'''),
('_generation(path).unread if (path / "HEAD").is_file() else None','_generation(path).unread if (path / "HEAD").is_file() and counts(git, state, scope) else None'),
('if outlived(git, scope)','if outlived(git, self.state, scope)'),
('found = Judged(views={view.scope: view}).recorded(git)','found = Judged(views={view.scope: view}, state=state).recorded(git)'),
('def read_notice(git: Git, view','def read_notice(git: Git, state: DesiredState, view'),
] if up else [
('kept=before.get(TIP_REF) if kept_out is not None else None)','kept=before.get(TIP_REF) if kept_out is not None and counts(git, state, scope) else None)'),
('''        tip, schema = beside(git, scope, UNREAD).read_text("utf-8").split()
        return Unread(tip, int(schema))''','''        tip, schema, *url = beside(git, scope, UNREAD).read_text("utf-8").split()
        return Unread(tip, int(schema)) if of_table(git, state, scope, url[0] if url else None) else None'''),
]))
sub('src/tessr/citations/check.py',[('stores.append((scope, tuple(sorted(','stores.append((scope, (("url", str(foreign_scopes.source(git, scope))), *sorted('),('refs(*foreign_scopes.HELD).items()))))','refs(*foreign_scopes.HELD).items()))))')])
sub('src/tessr/citations/knowledge.py',[('foreign_scopes.opened(self.graph.git, self.graph.index, scope)','foreign_scopes.opened(self.graph.git, self.graph.index, self.state, scope)')])
sub('src/tessr/citations/hints.py',[('scopes.opened(graph.git, graph.index, scope)','scopes.opened(graph.git, graph.index, graph.state, scope)')])
sub('src/tessr/engine/service.py',[
('lambda: self._foreign_card(token.scope, token.address)','lambda: self._foreign_card(graph.state, token.scope, token.address)',2),
('def _foreign_card(self, scope','def _foreign_card(self, state: DesiredState, scope'),
('foreign_scopes.opened(self.git, self.index, scope)','foreign_scopes.opened(self.git, self.index, state, scope)'),
('        foreign_scopes.fetch_all(self.git, declared, lazy=True)\n','        state = self._fetched_configuration()[0]\n        foreign_scopes.fetch_all(self.git, state, lazy=True)\n'),
('foreign_scopes.coordinate(self.git, scope) for scope in sorted(declared)','foreign_scopes.coordinate(self.git, state, scope) for scope in sorted(declared)'),
('foreign_scopes.fetch_all(self.git, state.scopes, pulse=pulse)','foreign_scopes.fetch_all(self.git, state, pulse=pulse)'),
('            _keyed(digest, b"store", name)\n            _keyed(digest, *head)\n','            _keyed(digest, b"store", name)\n            _keyed(digest, *head)\n            _keyed(digest, *_disk_item(os.path.join(os.fsencode(self.git.git_dir().joinpath(*foreign_scopes.STORES)), name + b".url")))\n'),
])
