"""A knowledge folder whose one file left to serve was exported with no Scope, beside files that the import refuses:
that file is served as its file alone, and the refused ones are named.

The fixture exports one repository twice, before and after its configuration drops its Scope, and signs both files with
the key the trust file pins. A refused file is the first export, its bytes cut short, its signature taken away, or one
byte of its signature changed. The answers about the served file are compared with those of the same file in a folder
of its own, and its content identity with the digest of its manifest, read from the archive here."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.kb import unzipped
from support.kbrepos import CONFIG, Sandbox, view_fixture

GOOD = "m-good.kb.zip"
TRUNCATED, UNSIGNED, CHANGED = "truncated", "unsigned", "changed-signature"
CODES = {TRUNCATED: "E-KB-MEMBER", UNSIGNED: "E-KB-SIGNATURE", CHANGED: "E-KB-SIGNATURE"}
FIRST, LAST = "a-bad.kb.zip", "z-bad.kb.zip"
CALLS: list[tuple[str, dict[str, Any]]] = [
    ("kinds", {}),
    ("resolve", {"address": "ADR-1"}),
    ("brief", {"address": "ADR-1"}),
    ("brief", {"address": "ADR-1", "short": True}),
    ("brief", {"address": "Ledger"}),
    ("cites", {"address": "ADR-1"}),
    ("citers", {"address": "ADR-2"}),
    ("list", {"registry": "adr"}),
    ("hint", {"text": "see ADR-1 and the Vault"}),
    ("find", {"registry": "adr"}),
    ("find", {"words": "decision"}),
    ("find", {"plan": True}),
]
"""Each read tool over a folder, `find` in its three forms."""
COMMANDS = [("status",), ("status", "--json"), ("status", "adr"), ("brief", "ADR-1"), ("resolve", "ADR-1"),
            ("find", "adr"), ("find", "--plan"), ("find", "--every-registry", "decision"),
            ("system", "hint", "ADR-1")]


@dataclass
class Fixture:
    box: Sandbox
    root: Path
    key: kbimport.Key
    scoped: Path
    bare: Path
    folders: list[Path]

    def folder(self, name: str, files: dict[str, tuple[Path, str | None]]) -> Path:
        """A folder of `files`: each name with the export it copies and what is wrong with it, None for nothing."""
        made = self.root / name / "kb"
        made.mkdir(parents=True)
        for file, (source, fault) in files.items():
            data = source.read_bytes()
            (made / file).write_bytes(data[:len(data) // 2] if fault == TRUNCATED else data)
            signature = kbimport.manifest_of(source).with_name(kbimport.manifest_of(source).name + ".sig").read_bytes()
            if fault == CHANGED:
                middle = len(signature) // 2
                signature = signature[:middle] + (b"A" if signature[middle:middle + 1] != b"A" else b"B") \
                    + signature[middle + 1:]
            if fault != UNSIGNED:
                (made / f"{file[:-len('.zip')]}.manifest.json.sig").write_bytes(signature)
        (made / "trust.toml").write_bytes(kbimport.trust({"upstream": self.key.line}).encode("utf-8"))
        self.folders.append(made)
        return made

    def ask(self, folder: Path) -> list[kbimport.Answer]:
        return kbimport.session(self.box, folder.parent, CALLS, "--kb", str(folder))[1]

    def run(self, folder: Path, *argv: str):
        return kbimport.cli(self.box, folder.parent, *argv, env={"TESSR_KB_DIR": str(folder)})

    def status(self, folder: Path) -> dict[str, Any]:
        done = self.run(folder, "status", "--json")
        assert done.returncode == 0, done.stdout + done.stderr
        return json.loads(done.stdout)

    @property
    def identity(self) -> str:
        return hashlib.sha256(unzipped(self.bare.read_bytes())["manifest.json"]).hexdigest()


@pytest.fixture(scope="module")
def fx(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("no-scope")
    box = Sandbox(root / "box")
    made = Fixture(box, root, kbimport.key(root / "keys"), root, root, [])
    try:
        clone = view_fixture(box)
        made.scoped = kbimport.exported(box, clone, root / "out-scoped")
        config = clone / CONFIG
        text = config.read_text("utf-8")
        assert text.count('scope = "view"\n') == 1, text
        box.write(config, text.replace('scope = "view"\n', ""))
        box.commit_all(clone, "the repository declares no Scope")
        box.push(clone)
        made.bare = kbimport.exported(box, clone, root / "out-bare")
        for file, scope in ((made.scoped, "view"), (made.bare, None)):
            assert json.loads(unzipped(file.read_bytes())["manifest.json"])["stamp"]["scope"] == scope, file
            made.key.sign(kbimport.manifest_of(file))
        yield made
    finally:
        for folder in made.folders:
            kbimport.stop(box, folder)
        box.stop()


@pytest.fixture(scope="module")
def alone(fx) -> list[kbimport.Answer]:
    """Each call's answer over the good file in a folder of its own."""
    answers = fx.ask(fx.folder("alone", {GOOD: (fx.bare, None)}))
    assert not any(answer.refused for answer in answers), [answer.value for answer in answers if answer.refused]
    return answers


def served_as_its_file_alone(fx, answers: list[kbimport.Answer], alone: list[kbimport.Answer],
                             refused: dict[str, str]) -> None:
    named = [{"file": file, "code": code} for file, code in sorted(refused.items())]
    for (tool, arguments), answer, single in zip(CALLS, answers, alone, strict=True):
        assert not answer.refused, f"{tool} {arguments}: {answer.value}"
        base, own = answer.value["knowledge_base"], single.value["knowledge_base"]
        assert {key: value for key, value in answer.value.items() if key != "knowledge_base"} == {
            key: value for key, value in single.value.items() if key != "knowledge_base"}, f"{tool} {arguments}"
        assert (base["identity"], base["sha256"], base["refused"]) == (fx.identity, None, named), (tool, base)
        assert base["parts"] == own["parts"] and base["home"] is None, (tool, base)


REFUSED = [
    *(pytest.param({name: fault}, id=f"{fault}-{'first' if name == FIRST else 'last'}")
      for fault in (TRUNCATED, UNSIGNED, CHANGED) for name in (FIRST, LAST)),
    pytest.param({FIRST: TRUNCATED, LAST: UNSIGNED}, id="one-each-side"),
    pytest.param({FIRST: CHANGED, "b-bad.kb.zip": TRUNCATED}, id="two-first"),
    pytest.param({"y-bad.kb.zip": UNSIGNED, LAST: TRUNCATED}, id="two-last"),
]


@pytest.mark.parametrize("faults", REFUSED)
def test_the_one_file_left_with_no_scope_is_served_as_its_file_alone(fx, alone, request, faults):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder(request.node.callspec.id, {
        GOOD: (fx.bare, None), **{name: (fx.scoped, fault) for name, fault in faults.items()}})
    codes = {name: CODES[fault] for name, fault in faults.items()}
    served_as_its_file_alone(fx, fx.ask(folder), alone, codes)
    status = fx.status(folder)
    assert [(part["file"], part["scope"], part["scope_as_exported"]) for part in status["parts"]] == [
        (GOOD, None, None)], status
    assert status["refused"] == [{"file": file, "code": code} for file, code in sorted(codes.items())], status
    assert (status["knowledge_base"]["identity"], status["knowledge_base"]["sha256"]) == (fx.identity, None), status


def test_a_refused_file_that_declares_no_scope_either_changes_nothing(fx, alone):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder("both-bare", {GOOD: (fx.bare, None), LAST: (fx.bare, CHANGED)})
    served_as_its_file_alone(fx, fx.ask(folder), alone, {LAST: "E-KB-SIGNATURE"})


@pytest.mark.parametrize("argv", COMMANDS, ids=" ".join)
def test_every_command_that_reads_the_folder_answers(fx, argv):
    # refs: AC-574, ADR-38.2.2
    """Each command alone starts and ends the folder's engine: the first of them meets a folder nothing has read."""
    folder = fx.folder("command " + " ".join(argv), {GOOD: (fx.bare, None), LAST: (fx.scoped, CHANGED)})
    own = fx.folder("own " + " ".join(argv), {GOOD: (fx.bare, None)})
    done, single = fx.run(folder, *argv), fx.run(own, *argv)
    kbimport.stop(fx.box, folder)
    kbimport.stop(fx.box, own)
    assert single.returncode == 0, single.stdout + single.stderr
    assert done.returncode == 0, done.stdout + done.stderr
    if argv[0] != "status" and "--json" not in argv:
        assert done.stdout == single.stdout
    if argv[:1] == ("status",) and argv != ("status", "adr"):
        assert LAST in done.stdout and "E-KB-SIGNATURE" in done.stdout, done.stdout


def test_a_second_start_of_the_engine_answers_the_same(fx, alone):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder("restarted", {FIRST: (fx.scoped, UNSIGNED), GOOD: (fx.bare, None)})
    before = fx.ask(folder)
    kbimport.stop(fx.box, folder)
    after = fx.ask(folder)
    assert [answer.value for answer in before] == [answer.value for answer in after]
    served_as_its_file_alone(fx, after, alone, {FIRST: "E-KB-SIGNATURE"})


def test_a_file_with_no_scope_imported_by_hand_beside_a_refused_one_is_served(fx):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder("by-hand", {LAST: (fx.scoped, CHANGED)})
    _, (imported, resolved, kinds) = kbimport.session(fx.box, folder.parent, [
        ("import", {"path": str(fx.bare)}), ("resolve", {"address": "ADR-1"}), ("kinds", {})], "--kb", str(folder))
    for answer in (imported, resolved, kinds):
        assert not answer.refused, answer.value
        base = answer.value["knowledge_base"]
        assert (base["identity"], base["refused"]) == (fx.identity, [{"file": LAST, "code": "E-KB-SIGNATURE"}]), base


def test_a_file_with_no_scope_beside_one_that_is_served_is_still_refused(fx):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder("scoped-beside", {FIRST: (fx.scoped, UNSIGNED), GOOD: (fx.bare, None),
                                         LAST: (fx.scoped, None)})
    status = fx.status(folder)
    assert [part["scope"] for part in status["parts"]] == ["view"], status
    assert status["refused"] == [{"file": FIRST, "code": "E-KB-SIGNATURE"}, {"file": GOOD, "code": "E-KB-MERGE"}]
    assert [answer.value for answer in fx.ask(folder) if answer.refused] == []


TWO = {FIRST: "E-KB-MERGE", GOOD: "E-KB-MERGE"}


@pytest.mark.parametrize("refused", [{}, {LAST: UNSIGNED}, {LAST: TRUNCATED}], ids=["alone", UNSIGNED, TRUNCATED])
def test_two_files_with_no_scope_are_both_left_out(fx, request, refused):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder("two " + request.node.callspec.id, {
        FIRST: (fx.bare, None), GOOD: (fx.bare, None), **{name: (fx.scoped, fault) for name, fault in refused.items()}})
    named = {**TWO, **{name: CODES[fault] for name, fault in refused.items()}}
    status = fx.status(folder)
    assert (status["parts"], status["refused"]) == (
        [], [{"file": file, "code": code} for file, code in sorted(named.items())]), status
    for (tool, _), answer in zip(CALLS, fx.ask(folder), strict=True):
        assert answer.refused and answer.value.startswith("tessr: error[E-KB-EMPTY]: "), (tool, answer.value)
        assert all(f"{file} ({code})" in answer.value for file, code in named.items()), (tool, answer.value)


def test_two_files_with_no_scope_beside_one_that_has_one_leave_it_served_alone(fx):
    # refs: AC-574, ADR-38.2.2
    status = fx.status(fx.folder("two-and-scoped", {FIRST: (fx.bare, None), GOOD: (fx.bare, None),
                                                    LAST: (fx.scoped, None)}))
    assert [(part["file"], part["scope"]) for part in status["parts"]] == [(LAST, "view")], status
    assert status["refused"] == [{"file": file, "code": code} for file, code in TWO.items()], status


def test_a_folder_with_no_file_left_serves_none_and_names_each(fx):
    # refs: ADR-38.2.2
    folder = fx.folder("none-left", {FIRST: (fx.bare, TRUNCATED), LAST: (fx.bare, UNSIGNED)})
    refused = [{"file": FIRST, "code": "E-KB-MEMBER"}, {"file": LAST, "code": "E-KB-SIGNATURE"}]
    status = fx.status(folder)
    assert (status["parts"], status["refused"]) == ([], refused), status
    for (tool, _), answer in zip(CALLS, fx.ask(folder), strict=True):
        assert answer.refused and answer.value.startswith("tessr: error[E-KB-EMPTY]: "), (tool, answer.value)
        assert FIRST in answer.value and LAST in answer.value, (tool, answer.value)


def test_the_merge_of_the_same_folder_writes_no_file(fx, tmp_path):
    # refs: AC-574, ADR-38.2.2
    folder = fx.folder("merged", {GOOD: (fx.bare, None), LAST: (fx.scoped, CHANGED)})
    out = tmp_path / "out.kb.zip"
    done = kbimport.cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out))
    assert done.returncode == 1 and "error[E-KB-" in done.stderr and not out.exists(), done.stdout + done.stderr
