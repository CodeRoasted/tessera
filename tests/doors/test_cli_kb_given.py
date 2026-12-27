"""A knowledge file or a trust file that a person gives by its path is read through no link that stands in a git working tree
either (ADR-draft-32c1f8-13.2.9): `tessr kb text`, `verify` and `import`, and the import of the MCP door. The engine then
serves what it served. A link that stands outside a git working tree is followed."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from support.kbfolders import FILE, OURS, PRIVATE, TRUST, Files, ended, refusal
from support.kbimport import trust
from support.kblinks import IGNORED, OUTSIDE, SIGNATURE, TO_A_FILE, UNREACHABLE, Tree, refused, text_way_out
from support.world import SYMLINKS, write_lf

pytestmark = SYMLINKS

SERVED = "served"
"""The knowledge folder with no link, whose engine an import sends its file to."""
PINNED = (f'[files."{SERVED}.kb.zip"]\ntrusted = true\nsame_repository = true\n'
          f'[files."{FILE}"]\nscope = "theirs"\nsame_repository = true\n')
"""The two files are of one repository, so each keeps a Scope of its own."""


class Given:
    """The private file, signed, in the folder `private`, beside `trust.toml`, which pins its key; the knowledge folder that
    serves another and pins the same key; and `at`, the folder in which the commands run."""

    def __init__(self, tree: Tree, kind: str, at: Path):
        self.tree, self.at = tree, at
        self.private = tree.world.root / "outside" if kind == OUTSIDE else tree.path / "kept"
        _, line = tree.files.signed(self.private, PRIVATE)
        text = trust({"publisher": line}) + PINNED
        write_lf(self.private / TRUST, text)
        self.served = at / SERVED
        self.served.mkdir(parents=True)
        shutil.copyfile(tree.files.of(OURS), self.served / f"{SERVED}.kb.zip")
        write_lf(self.served / TRUST, text)

    def link(self, name: str, to: Path) -> None:
        os.symlink(to, self.at / name)

    def the_file(self) -> str:
        self.link(FILE, self.private / FILE)
        self.link(SIGNATURE, self.private / SIGNATURE)
        return FILE

    def a_folder_above(self) -> str:
        self.link("there", self.private)
        return f"there/{FILE}"

    def the_signature(self) -> str:
        shutil.copyfile(self.private / FILE, self.at / FILE)
        self.link(SIGNATURE, self.private / SIGNATURE)
        return FILE

    def parts(self) -> list[dict]:
        said = self.tree.run("status", "--json", named=self.served, cwd=self.at)
        assert said.code == 0, said
        return said.json()["parts"]


@pytest.fixture
def tree(world, monkeypatch, capsys):
    made = Tree(world, Files(world.root / "exported", monkeypatch, capsys))
    yield made
    ended(world)


def way_out(said: dict[str, str], link: str) -> bool:
    if link == "there":
        return said["next"].startswith("make ") and \
            said["next"].endswith("there a folder of the clone, not a link, then run the command again")
    return said["next"].startswith("if you made this link, copy the file itself to ") and \
        said["next"].endswith(f"{link}{TO_A_FILE}")


@pytest.mark.parametrize("kind", [OUTSIDE, IGNORED])
@pytest.mark.parametrize("shape, link", [("the_file", FILE), ("a_folder_above", "there"), ("the_signature", SIGNATURE)])
def test_a_file_given_by_a_path_that_holds_a_link_is_refused_and_not_served(tree, shape, link, kind):
    # refs: AC-draft-32c1f8-15
    given = Given(tree, kind, tree.path)
    name = getattr(given, shape)()
    tree.commit()
    before = given.parts()
    assert [part["file"] for part in before] == [f"{SERVED}.kb.zip"], f"the premise: {before}"
    commands = [("kb", "verify", "--trust", f"{SERVED}/{TRUST}"), ("kb", "import", "--kb", SERVED)]
    if link != SIGNATURE:
        commands += [("kb", "text"), ("kb", "verify")]
    text, wrong = os.readlink(tree.path / link).removeprefix("\\\\?\\"), []  # what Windows puts before an absolute path
    for command in commands:
        for path in (name, str(tree.path / name)):
            result = tree.run(*command, path)
            try:
                said = refused(result, link, text)
                assert way_out(said, link), said
            except AssertionError as error:
                wrong.append(f"--- tessr {' '.join(command)} {path}: {error}")
    [(failed, answer)] = tree.door("--kb", SERVED, tools=(("import", {"path": str(tree.path / name)}),))
    if not failed or refusal(answer)["code"] != UNREACHABLE or link not in refusal(answer)["found"]:
        wrong.append(f"--- the door: {answer}")
    if (after := given.parts()) != before:
        wrong.append(f"--- served since: {after}")
    assert not wrong, "\n".join(wrong)
    tree.silent()


@pytest.mark.parametrize("kind", [OUTSIDE, IGNORED])
def test_a_trust_file_given_by_its_path_is_no_link(tree, kind):
    # refs: AC-draft-32c1f8-15
    """The file beside it is one that the tree holds."""
    given = Given(tree, kind, tree.path)
    for name in (FILE, SIGNATURE):
        shutil.copyfile(given.private / name, tree.path / name)
    given.link(TRUST, given.private / TRUST)
    tree.commit()
    for path in (TRUST, str(tree.path / TRUST)):
        said = refused(tree.run("kb", "verify", FILE, "--trust", path), TRUST, str(given.private / TRUST))
        assert text_way_out(said["next"]), said
    tree.silent()


@pytest.mark.parametrize("shape", ["the_file", "a_folder_above", "the_signature"])
def test_outside_a_git_working_tree_each_command_follows_the_link(tree, shape):
    # refs: AC-draft-32c1f8-15
    given = Given(tree, OUTSIDE, tree.world.root / "work")
    name = getattr(given, shape)()
    given.link(TRUST, given.private / TRUST)
    printed = tree.run("kb", "text", name, cwd=given.at)
    assert printed.code == 0 and PRIVATE in printed.out, printed
    verified = tree.run("kb", "verify", name, "--trust", TRUST, cwd=given.at)
    assert verified.code == 0 and "publisher" in verified.out, verified
    imported = tree.run("kb", "import", "--kb", SERVED, name, cwd=given.at)
    assert imported.code == 0, imported
    briefed = tree.run("brief", "theirs" + "::" + "ADR-1", named=given.served, cwd=given.at)
    assert briefed.code == 0 and PRIVATE in briefed.out, briefed


def test_in_a_git_working_tree_a_file_given_by_its_path_with_no_link_is_read(tree):
    # refs: AC-draft-32c1f8-15
    given = Given(tree, IGNORED, tree.path)
    name = f"kept/{FILE}"
    tree.commit()
    ran = [tree.run("kb", "text", name), tree.run("kb", "verify", name, "--trust", f"kept/{TRUST}"),
           tree.run("kb", "import", "--kb", SERVED, name)]
    assert [each.code for each in ran] == [0, 0, 0], tree.said
    assert {part["file"] for part in given.parts()} == {f"{SERVED}.kb.zip", FILE}, tree.said


def test_an_import_keeps_the_names_of_the_files_left_out_for_a_link(tree):
    # refs: AC-draft-32c1f8-15
    given = Given(tree, IGNORED, tree.path)
    os.symlink(given.private / FILE, given.served / "z.kb.zip")
    tree.commit()

    def left() -> list[dict]:
        return tree.run("status", "--json", named=given.served).json()["refused"]

    assert left() == [{"file": "z.kb.zip", "code": UNREACHABLE}], tree.said
    imported = tree.run("kb", "import", "--kb", SERVED, f"kept/{FILE}")
    assert imported.code == 0 and FILE in {part["file"] for part in given.parts()}, imported
    assert left() == [{"file": "z.kb.zip", "code": UNREACHABLE}], tree.said
