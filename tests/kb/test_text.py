"""AC-579, the single-file form: `tessr kb text <file>` prints a file's `README.md` then its `text.md`, reading the file
alone, with a notice on standard error naming the size past 400 000 bytes and none under (ADR-30.2.3, ADR-30.2.8).
A file that is not a knowledge base file is refused `E-KB-MEMBER`, one of another format `E-KB-FORMAT`."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from support.kb import public
from support.world import REPO


def text(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    """`tessr kb text <argv>` in a process of its own, in `cwd`, a folder that is no repository."""
    return subprocess.run([sys.executable, "-m", "tessr", "kb", "text", *argv], cwd=cwd, capture_output=True,
                          env={**os.environ, "PYTHONPATH": str(REPO / "src")}, timeout=120)


@pytest.fixture
def written(exporter):
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    return run


def zipped(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def test_ac579_text_prints_the_readme_then_the_text_outside_any_repository_and_no_notice_under_the_bound(written,
                                                                                                       tmp_path):
    done = text(tmp_path, str(written.file))
    members = written.members()
    assert done.returncode == 0, done.stderr
    assert done.stdout == members["README.md"] + members["text.md"], done.stdout[:400]
    assert done.stderr == b"", done.stderr


def test_ac579_text_json_holds_the_same_form_and_its_size(written, tmp_path):
    done = text(tmp_path, str(written.file), "--json")
    members = written.members()
    form = members["README.md"] + members["text.md"]
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"bytes": len(form), "text": form.decode("utf-8")}


def test_ac579_a_form_past_400_000_bytes_prints_a_notice_naming_its_size(exporter, tmp_path):
    from support.kb import graph

    large = graph("view")
    adr_1 = next(node for node in large["nodes"] if node["address"] == "ADR-1")
    adr_1["text"] += "A long line of the decision, repeated to pass the bound.\n" * 7200
    run = exporter.run('schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n', "all", answer=large)
    assert run.code == 0, run.err
    form = run.members()["README.md"] + run.members()["text.md"]
    assert len(form) > 400_000, len(form)
    done = text(tmp_path, str(run.file))
    assert done.returncode == 0 and done.stdout == form, done.stderr
    assert done.stderr.decode() == (f"tessr: notice: this text is {len(form)} bytes, about {len(form) // 4} tokens: "
                                    "past 400000 bytes, read the file's members by the index in its README.md with a "
                                    "file reader\n"), done.stderr


@pytest.mark.parametrize(("make", "code", "said"), [
    (lambda members: None, "E-KB-MEMBER", "the file cannot be read"),
    (lambda members: b"no zip at all", "E-KB-MEMBER", "the file is no zip archive"),
    (lambda members: zipped({name: data for name, data in members.items() if name != "README.md"}), "E-KB-MEMBER",
     "the file's members are not a knowledge base file's, in order"),
    (lambda members: zipped({**members, "extra.md": b"more\n"}), "E-KB-MEMBER",
     "the file's members are not a knowledge base file's, in order"),
    (lambda members: zipped({"merge.json": b"{}\n", **members}), "E-KB-FORMAT",
     "the file's merge.json states no format this tessr reads"),
    (lambda members: zipped({"other.json": b"{}\n", **members}), "E-KB-FORMAT",
     "the file's first member is not a manifest this tessr reads"),
    (lambda members: zipped({**members, "manifest.json": b'{"format":4}\n'}), "E-KB-FORMAT",
     "the file's manifest states no format this tessr reads"),
], ids=["absent", "no-zip", "a-member-missing", "a-member-more", "a-merge-of-no-format", "another-first-member",
                                   "another-format"])
def test_a_file_that_is_no_knowledge_base_file_of_this_format_is_refused(written, tmp_path, make, code, said):
    made = make(written.members())
    target = tmp_path / "made.kb.zip"
    if made is not None:
        target.write_bytes(made)
    done = text(tmp_path, str(target))
    assert done.returncode == 1 and done.stdout == b"", (done.returncode, done.stdout[:200])
    assert done.stderr.decode().startswith(f"tessr: error[{code}]: {target}: {said}"), done.stderr
    as_json = text(tmp_path, str(target), "--json")
    assert as_json.returncode == 1 and json.loads(as_json.stdout)["error"]["code"] == code, as_json.stdout
