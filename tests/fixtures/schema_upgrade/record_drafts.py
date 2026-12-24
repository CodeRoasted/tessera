"""Records `drafts-<mode>.fi` and `drafts.json` of this directory with a published tessr, as `record.py` does the rest:

    python3 tests/fixtures/schema_upgrade/record_drafts.py /tmp/release/bin/tessr

- `drafts-<mode>.fi`: a repository whose Default branch declares `policy.draft = "all"`, and its branch `work`, which
  holds two Entries the release drafted, and no line `drafting`: with that policy, the release writes none.
- `drafts.json`: the Provisional ids, in each mode, and what the release's `tessr draft stop --plan` prints on
  `work`."""

import json
import re
import sys
import tempfile
from pathlib import Path

from record import CONFIG, HERE, Recorder


def drafts(recorder: Recorder) -> dict:
    config = recorder.set_up()
    recorder.write(CONFIG, config + '\n[policy]\ndraft = "all"\n')
    recorder.commit("every act is drafted", "--no-verify")
    recorder.run("git", "switch", "-q", "-c", "work")
    minted = [recorder.tessr("mint", "spec", title) for title in ("Third", "Fourth")]
    recorder.run("git", "add", "-A")
    recorder.run("git", "commit", "-q", "--no-verify", "-m", "two drafts")
    if recorder.mode == "remote":
        recorder.run("git", "push", "-q", "-u", "origin", "work")
    plan = recorder.tessr("draft", "stop", "--plan")
    recorder.export("drafts")
    return {"ids": [re.search(r"SPEC-draft-\w+-\d+", said)[0] for said in minted], "plan": plan}


def main() -> None:
    tessr = str(Path(sys.argv[1]).absolute())
    with tempfile.TemporaryDirectory() as scratch:
        found = {mode: drafts(Recorder(tessr, Path(scratch), "drafts", mode)) for mode in ("remote", "local")}
        (HERE / "drafts.json").write_bytes((json.dumps(found, indent=1, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
