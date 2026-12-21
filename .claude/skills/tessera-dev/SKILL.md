---
name: tessera-dev
description: Traps a contributor meets in this repository, in running the suite, in its test harness, in editing the registries and in rendering the VS Code extension. Use before running tools/suite.py or pytest here, when a test of this repository behaves unlike the code it tests, and before a batch edit of the registries.
---

Running the suite:

- `python3 tools/suite.py --base <rev>` runs the full run when one is due, with the pytest arguments you gave, and
  records its verdict for `HEAD` in a record that every worktree of the clone shares. Read `--decide` first, commit
  first, and run a single file with pytest directly.
- The suite reads the working tree at each process start and records its verdict under `HEAD`: run it from
  `git worktree add --detach <path> <commit>`, and edit nothing there until it exits.
- A `--base` run keeps every test's directory on `/dev/shm` until it ends: two suites at once can fill it, and
  tests then fail by the hundred at `tmp_path` setup. Pass `--scratch disk` when another suite may be running.
- On a machine that several runs share, every pytest run takes the suite lock, a `-k` probe or a mutation table
  included: no tool takes it for you, and an unlocked run fails another run's time-bound tests.

The harness:

- In an engine process, the head of every `sitecustomize` the tests write imports `tessr.engine.service` before
  the shim's own source runs: rebinding a function that another module imported by name changes nothing. Patch a
  class attribute, and assert on what the cold run logs.
- `World.git` returns its output stripped, so the first line of `git status --porcelain` loses its leading space:
  ` M x` reads `M x`, and `line[3:]` cuts the path. Compare whole outputs, or take the path with
  `split(maxsplit=1)[1]`.
- An exception raised inside the read audit's hook (`sys.addaudithook`, `tests/support/reads.py`) propagates into
  the audited call, on whatever thread runs it: one harness defect reads as many product failures. On a new
  platform, fix the failures that share a harness traceback first, and run again before reading the rest.
- A fix for a skip's cause un-skips only the tests it touched: other modules keep the same `skipif` reason, now
  false. To judge that nothing is skipped, group the run's `SKIPPED` lines by reason.

Editing the registries:

- `tessr` on `PATH`, which the commit hook also runs, is the installed build, not the worktree's source. Compare
  `tessr --version` with `PYTHONPATH=src python3 -m tessr --version`; when they differ, run the second form and
  name the build you ran.
- After `tessr fix` renumbers a section, a citation edited back to the old number is byte-identical to the line
  `HEAD` holds: it keeps its old meaning and is refused `E-CITE-STALE`, and `tessr fix` re-points it again. Reword
  the line, so that it is introduced now.
- `python3 tools/guide_replay.py --write` rewrites a block and its exit code to whatever ran, another error code
  included, and then reports no difference. After a `--write` that follows a setup change, read each changed
  `error[` code against the sentence that introduces it.
- Criteria and guide prose wrap at 120 columns, so a quoted message can break across two lines, and a grep for
  the whole quote misses it. Search each distinctive half before saying that every quote is updated.

Rendering the VS Code extension:

- VS Code renders headless without root: `@vscode/test-web --browserType none`, driven by Playwright's headless
  Chromium, its missing libraries taken with `apt-get download` and `dpkg-deb -x` onto `LD_LIBRARY_PATH`,
  `PLAYWRIGHT_BROWSERS_PATH` in scratch, and a scratch folder as the workspace.
- Concurrent runs each open a workspace folder of their own: workspace settings are that folder's
  `.vscode/settings.json`, so runs that share one all render the last writer's theme and rules.
- The web build defaults `files.autoSave` to `afterDelay`. A browser-driven run opens a scratch folder, or types
  only once `files.autoSave: off` and `files.readonlyInclude` are logged as effective from inside the editor.
