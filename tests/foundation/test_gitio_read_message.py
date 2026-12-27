"""The one reader of `SQUASH_MSG` and `MERGE_MSG` (ADR-6.2, ADR-29.2.5), as each system has it: Windows opens a file with no
word that refuses a link or a wait, so there the reader asks what stands at the name first, and an absent file is absent."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from support.world import run_bounded

READER = """
import json, os, sys
from pathlib import Path
if sys.argv[1] == "without":
    for word in ("O_NOFOLLOW", "O_NONBLOCK"):
        if hasattr(os, word):
            delattr(os, word)
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import read_message
from tessr.foundation.clonefiles import read_regular
told = {}
for name in sys.argv[3:]:
    path = Path(sys.argv[2]) / name
    try:
        regular = read_regular(path)
        regular = None if regular is None else regular.decode("ascii")
    except FileNotFoundError:
        regular = "absent"
    except OSError:
        regular = None
    try:
        message = read_message(path)
        message = "absent" if message is None else message.decode("ascii")
    except TesseraError as refusal:
        message = [refusal.diagnostics[0].code, refusal.diagnostics[0].found]
    told[name] = [regular, message]
print(json.dumps(told))
"""


@pytest.mark.parametrize("words", ["with", "without"])
def test_the_reader_tells_an_absent_file_a_link_a_folder_and_an_ordinary_file_apart_on_each_system(tmp_path, words):
    # refs: ADR-6.2, ADR-29.2.5
    (tmp_path / "file").write_bytes(b"text")
    (tmp_path / "folder").mkdir()
    wanted = {"absent": ["absent", "absent"], "file": ["text", "text"], "folder": [None, ["E-GIT", "a folder"]],
              "folder/absent": ["absent", "absent"]}
    try:
        (tmp_path / "link").symlink_to(tmp_path / "file")
        (tmp_path / "dangling").symlink_to(tmp_path / "nothing")
    except OSError:  # Windows asks a right of who makes a link
        pass
    else:
        wanted |= {name: [None, ["E-GIT", "a symbolic link"]] for name in ("link", "dangling")}
    done = run_bounded([sys.executable, "-c", READER, words, str(tmp_path), *wanted], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert json.loads(done.stdout) == wanted
