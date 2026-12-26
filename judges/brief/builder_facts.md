# Facts of the landed code for the reader of a history (from the designer; verify before relying on one)
Lines are of src/tessr/foundation/gitio.py on main 72030e9c unless named.
- Make the repository: `Git(path, extra_env=ITSELF).run("init","--bare","-q")` (as citations/scopes.py:345). Read it: `Git.bare(path, object_format)` (772); with the format given no rev-parse starts. Its view lies in `<repo>/tessera/view/`, gone with the folder.
- Deadline: `run_within` (1016), `run_watched` (1039) end git's session. `Watch` (citations/scopes.py) gives the waits. `run_within` gives no stdin: for `cat-file --batch`, `popen(..., session=True)` (1076) with a file as input, ended by `_end_tree` (465).
- Operand `Repository("tessera-scope")`; the URL through `scope_repository` (297).
- `run`, `check`, `objects`, `read_*`, `obtained` FETCH what is missing, with no deadline, and fail the whole request. `run_within`, `run_watched`, `popen`, `start` do not; they skip the failure test too: apply `_unanswered` (701), since git can exit 0 after an `error:` line that names an id.
- `missing` for `<commit>:<path>` may be a lost tree: take blob ids from `log --raw` or `ls-tree`, ask by id.
- `GIT_NO_LAZY_FETCH` is dropped by a view's environment (objectview.py:149): put it in `extra_env` of the fetches. `git fetch --filter` itself starts lazy fetches (endless on a depth-1 remote), object commands in a view start none.
- Shallow remote without --update-shallow: exit 0 with "warning: rejected … shallow roots", then rev-list fails; `is_shallow()` says no.
- Options: `--no-auto-maintenance --no-tags --no-write-fetch-head`.
- Whether git obeys GIT_NO_LAZY_FETCH must be known BEFORE the first filtered fetch. The version does not tell (Ubuntu's 2.43.0 obeys, refuses `--no-lazy-fetch`). Suggestion: one local probe process, or none if you find better; 2.34.1 is the floor.
- The engine's start clears the views of the clone and of tessera/scopes only: the next read deletes histories/.
- tests/foundation/test_objectview_source.py refuses a git started outside `Git.popen`, and a new module that calls `stored` or `has_commit`. tests/engine/test_service_stores.py scans for kept state.
- fix runs today as one job of the serial queue: engine.py:1078 row, `Then` (engine.py:94), `submit_then`. The read needs: job (judge) -> beside (read) -> job (judge again, write).
- `ledger.recorded_locators` walks first parents only; the contract wants each history a reset joined.
- heph/fix-knows-4 (origin) rewrites much of citations/identity.py: call `node_table`, `node_facts` only as they are called today, and check that both signatures survive there.
