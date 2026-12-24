"""Records `cleared-<mode>.fi` and `cleared.json` of this directory with a published tessr, as `record.py` does the rest:

    python3 tests/fixtures/schema_upgrade/record_cleared.py /tmp/release/bin/tessr

- `cleared-<mode>.fi`: a repository whose `tessr setup clear` ran its first run with the release, and landed: `SPEC-1`
  and `SPEC-2` granted, `SPEC-2` retired, `[horizon] start` declared, then the commit that removes `.tessera/`, the
  Ledger still standing.
- `cleared.json`: what the release's second run plans there, `tessr setup clear --plan --json`, in each mode, in a
  repository made from that stream, its Ledgers fetched."""

import json
import sys
import tempfile
from pathlib import Path

from record import CONFIG, HERE, Recorder

KEYS = ("phase", "mode", "remote", "branch", "read", "nothing", "refs", "remote_refs", "witness", "not_rebuilt")
"""What of the second run's plan is the history's and the Ledgers', and not the clone's own files."""
LEDGERS = "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*"
"""What the release's fetch of the Ledgers writes in a clone of a remote."""


def cleared(recorder: Recorder) -> dict:
    """The first run of the clear, landed as its `next:` says, and the plan of the second one."""
    config = recorder.set_up()
    recorder.tessr("mint", "spec", "Old limits")
    recorder.commit("SPEC-1 and SPEC-2", "--no-verify")
    recorder.tessr("retire", "--now", "SPEC-2", "--by", "SPEC-1")
    start = recorder.run("git", "rev-parse", "HEAD").strip()
    recorder.write(CONFIG, config + f'\n[horizon]\nstart = "{start}"\n')
    recorder.commit("the horizon", "--no-verify")
    plan = json.loads(recorder.tessr("setup", "clear", "--plan", "--json"))
    recorder.tessr("setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"])
    recorder.commit("Clear Tessera", "--no-verify")
    recorder.export("cleared")
    remote = recorder.mode == "remote"
    stream, held, clone = HERE / f"cleared-{recorder.mode}.fi", recorder.root / "held", recorder.root / "again"
    recorder.run("git", "init", "-q", *(("--bare",) if remote else ()), str(held), cwd=recorder.root)
    recorder.run("sh", "-c", 'git fast-import --quiet < "$0"', str(stream), cwd=held)
    if remote:
        recorder.run("git", "clone", "-q", str(held), str(clone), cwd=recorder.root)
        recorder.run("git", "fetch", "-q", "--no-tags", "origin", LEDGERS, cwd=clone)
    else:
        clone = held
        recorder.run("git", "reset", "-q", "--hard", "main", cwd=clone)
    second = json.loads(recorder.run(recorder.tessr_path, "setup", "clear", "--plan", "--json", cwd=clone))
    recorder.run(recorder.tessr_path, "system", "engine", "stop", cwd=clone)
    return {key: second[key] for key in KEYS}


def main() -> None:
    tessr = str(Path(sys.argv[1]).absolute())
    with tempfile.TemporaryDirectory() as scratch:
        found = {mode: cleared(Recorder(tessr, Path(scratch), "cleared", mode)) for mode in ("remote", "local")}
        (HERE / "cleared.json").write_bytes((json.dumps(found, indent=1) + "\n").encode())


if __name__ == "__main__":
    main()
