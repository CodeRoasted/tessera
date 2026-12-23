"""The engine over a knowledge folder (ADR-30.2.6, 2.7): what it admits and what it refuses, asked through the MCP door
and the command line, each as its own process, over folders that hold no git and no clone.

- A file is served only when a key the trust file pins verifies its signature, or the trust file marks it trusted; a
  file whose bytes or manifest were swapped, and a file of a team the folder does not trust, are left out and named
  with their code in every answer's `knowledge_base.refused` (AC-583).
- One file left out changes no byte about the file served, outside `knowledge_base` (ADR-38.2.5).
- Two admitted files of one scope cannot be merged: none is served, and each is named `E-KB-MERGE`.
- Every row that writes, and `check`, is refused `E-KB-READONLY` (AC-582).
- What the file does not hold is `E-KB-ABSENT`, the same bytes whether the view withholds it or its repository never
  allocated it (AC-332).
- The folder is located `--kb`, then `TESSR_KB_DIR`, then `.tessera/kb/`, and is never written (AC-581)."""

from __future__ import annotations

import json
import os
import queue
import re
import shlex
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.kb import raw_zip, unzipped
from support.kbrepos import (ADR_1_TEXT, ADR_2_TEXT, CONFIG, LIB, TESSR, Sandbox, cites_dec1, foreign,
                             scoped_fixture, view_fixture)
from tessr.doors import mcp
from tessr.engine.imported import NO_TEXT, NOT_HERE

VIEW = ('schema = 1\n[views.public]\ninclude = ["adr", "lexicon"]\nexclude = ["ADR-2", "Vault"]\n'
        'dangling = "remove"\n')
"""A view that withholds: `ADR-2` and the Global entry `Vault` are not shown, nor the Registry `tasks`."""
NO_ADR_1 = 'schema = 1\n[views.public]\ninclude = ["*"]\nexclude = ["ADR-1"]\ndangling = "remove"\n'
"""A view that withholds `ADR-1` alone (AC-334)."""
OPEN_LIB = 'schema = 1\n[views.public]\ninclude = ["*"]\nopen = ["lib"]\ndangling = "remove"\n'
"""A view that shows everything and keeps open its Citations of the scope `lib` (AC-334)."""
NO_CITER = OPEN_LIB.replace('include = ["*"]', 'include = ["*"]\nexclude = ["ADR-1", "ADR-2"]')
"""`OPEN_LIB` withholding both roots that cite `lib`'s `DEC-1` (AC-333)."""
SHARED, UNKNOWN = foreign(LIB, "DEC-1"), foreign(LIB, "DEC-9")
"""`lib`'s `DEC-1`, which its store holds, and its `DEC-9`, which it does not, as a prompt writes them."""


@dataclass
class World:
    box: Sandbox
    root: Path
    clone: Path
    commit: str
    whole: Path
    view: Path
    withheld: Path
    publisher: kbimport.Key
    stranger: kbimport.Key
    folders: list[Path]

    def folder(self, name: str, files: list[Path], trust: str | None) -> Path:
        made = kbimport.folder(self.root / name / "kb", files, trust)
        self.folders.append(made)
        return made

    def trusting(self) -> str:
        return kbimport.trust({"upstream": self.publisher.line})

    def ask(self, folder: Path, *calls: tuple[str, dict[str, Any]]) -> list[kbimport.Answer]:
        return kbimport.session(self.box, folder.parent, list(calls), "--kb", str(folder))[1]

    def status(self, folder: Path) -> dict[str, Any]:
        done = kbimport.cli(self.box, folder.parent, "status", "--json", env={"TESSR_KB_DIR": str(folder)})
        assert done.returncode == 0, f"tessr status over {folder}: exit {done.returncode}\n{done.stdout}\n{done.stderr}"
        return json.loads(done.stdout)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("import")
    box = Sandbox(root / "box")
    made = World(box, root, root, "", root, root, root, kbimport.key(root / "keys", "publisher"),
                 kbimport.key(root / "keys", "stranger"), [])
    try:
        made.clone = view_fixture(box)
        made.commit = box.git(made.clone, "rev-parse", "HEAD")
        made.whole = kbimport.exported(box, made.clone, root / "out-all")
        made.view = kbimport.exported(box, made.clone, root / "out-view", "public", VIEW)
        made.withheld = kbimport.exported(box, made.clone, root / "out-withheld", "public", NO_ADR_1)
        for file in (made.whole, made.view, made.withheld):
            made.publisher.sign(kbimport.manifest_of(file))
        yield made
    finally:
        for folder in made.folders:
            kbimport.stop(box, folder)
        box.stop()


RESOLVE = ("resolve", {"address": "ADR-1"})


def code_of(answer: kbimport.Answer) -> str | None:
    """The code of a refusal as the door writes it, None for an answer."""
    if not answer.refused:
        return None
    found = re.match(r"tessr: error\[([A-Z0-9-]+)\]", answer.value)
    assert found is not None, f"a refusal the door did not write as one: {answer.value}"
    return found.group(1)


def test_a_signed_file_of_a_trusted_team_is_served_and_names_its_publisher(world):
    folder = world.folder("signed", [world.whole], world.trusting())
    answer, = world.ask(folder, RESOLVE)
    assert not answer.refused, answer.value
    base = answer.value["knowledge_base"]
    assert base["refused"] == [] and [part["publisher"] for part in base["parts"]] == ["upstream"], base
    assert base["parts"][0]["commit"] == world.commit == answer.value["coordinate"], (base, answer.value["coordinate"])


def test_a_file_whose_member_was_swapped_is_refused_on_its_digest(world):
    members = unzipped(world.whole.read_bytes())
    assert b"Public decision" in members["text.md"], "the fixture's text moved: this swap changes nothing"
    members["text.md"] = members["text.md"].replace(b"Public decision", b"Forged decision")
    folder = world.folder("swapped-member", [], world.trusting())
    (folder / world.whole.name).write_bytes(raw_zip(list(members.items())))
    shutil.copy(kbimport.manifest_of(world.whole).with_name(kbimport.manifest_of(world.whole).name + ".sig"), folder)
    answer, = world.ask(folder, RESOLVE)
    assert code_of(answer) == "E-KB-EMPTY" and "all.kb.zip (E-KB-MEMBER)" in answer.value, answer.value
    status = world.status(folder)
    assert status["parts"] == [] and status["refused"] == [{"file": "all.kb.zip", "code": "E-KB-MEMBER"}], status


def test_a_file_swapped_for_another_under_the_same_name_is_refused_on_its_signature(world):
    """The other file is whole and was signed by the trusted key, under its own manifest: the signature beside the
    name is the first file's, and verifies no other manifest."""
    folder = world.folder("swapped-file", [], world.trusting())
    shutil.copy(world.view, folder / world.whole.name)
    shutil.copy(kbimport.manifest_of(world.whole).with_name(kbimport.manifest_of(world.whole).name + ".sig"), folder)
    answer, = world.ask(folder, RESOLVE)
    assert code_of(answer) == "E-KB-EMPTY" and "all.kb.zip (E-KB-SIGNATURE)" in answer.value, answer.value
    assert world.status(folder)["refused"] == [{"file": "all.kb.zip", "code": "E-KB-SIGNATURE"}]


@pytest.mark.parametrize("case", ["another-key-pinned", "no-team"])
def test_a_file_of_a_team_the_folder_does_not_trust_is_refused(world, case):
    trust = {"another-key-pinned": kbimport.trust({"upstream": world.stranger.line}),
             "no-team": kbimport.trust()}[case]
    folder = world.folder(f"untrusted-{case}", [world.whole], trust)
    answer, = world.ask(folder, RESOLVE)
    assert code_of(answer) == "E-KB-EMPTY" and "all.kb.zip (E-KB-SIGNATURE)" in answer.value, answer.value
    shown = f"tessr kb merge {folder.as_posix()} --out {folder.parent.as_posix()}/merged.kb.zip"
    restart = f"tessr system engine stop --kb {folder.as_posix()}"
    assert f"\n  next: fix each file this merge refuses: {shown}, then stop the folder's engine: {restart}" in \
        answer.value, answer.value
    again = kbimport.cli(world.box, folder.parent, *shlex.split(shown)[1:])
    assert again.returncode == 1 and "error[E-KB-SIGNATURE]" in again.stderr, (again.returncode, again.stderr)
    assert not (folder.parent / "merged.kb.zip").exists(), "the next line's merge wrote a file"
    status = world.status(folder)
    assert status["mode"] == "knowledge-base" and status["parts"] == [], status
    assert status["refused"] == [{"file": "all.kb.zip", "code": "E-KB-SIGNATURE"}], status


def test_an_unsigned_file_the_trust_file_marks_trusted_is_served_as_trusted(world):
    folder = world.folder("marked", [], kbimport.trust(trusted=("all.kb.zip",)))
    shutil.copy(world.whole, folder)
    answer, = world.ask(folder, RESOLVE)
    assert not answer.refused, answer.value
    assert [part["publisher"] for part in answer.value["knowledge_base"]["parts"]] == ["trusted"], answer.value


CALLS = [("kinds", {}), ("list", {"registry": "adr"}), ("resolve", {"address": "ADR-1.1"}),
         ("cites", {"address": "ADR-1"}), ("citers", {"address": "ADR-2"}), ("brief", {"address": "ADR-1"}),
         ("brief", {"address": "Ledger", "short": True})]


def test_a_part_left_out_is_named_refused_and_changes_no_byte_about_the_part_served(world):
    alone = world.folder("alone", [world.whole], world.trusting())
    beside = world.folder("beside", [world.whole], world.trusting())
    shutil.copy(world.view, beside)  # a second file, no signature beside it: left out
    one, two = world.ask(alone, *CALLS), world.ask(beside, *CALLS)
    for (tool, arguments), single, both in zip(CALLS, one, two):
        assert not single.refused and not both.refused, (tool, single.value, both.value)
        assert both.value["knowledge_base"]["refused"] == [{"file": "public.kb.zip", "code": "E-KB-SIGNATURE"}], (
            tool, both.value["knowledge_base"])
        assert single.value["knowledge_base"]["refused"] == []
        assert both.value["knowledge_base"]["parts"] == single.value["knowledge_base"]["parts"], tool
        less = [{key: value for key, value in answer.items() if key != "knowledge_base"}
                for answer in (single.value, both.value)]
        assert less[0] == less[1], f"{tool} {arguments} differs about the part served when another is left out"


def test_two_admitted_files_of_one_scope_are_not_merged_none_is_served_and_each_is_named(world):
    folder = world.folder("two", [world.whole, world.view], world.trusting())
    answers = world.ask(folder, *CALLS)
    assert [code_of(answer) for answer in answers] == ["E-KB-EMPTY"] * len(CALLS), [a.value for a in answers]
    assert all("all.kb.zip (E-KB-MERGE), public.kb.zip (E-KB-MERGE)" in answer.value for answer in answers)
    status = world.status(folder)
    assert status["parts"] == [], status
    assert status["refused"] == [{"file": "all.kb.zip", "code": "E-KB-MERGE"},
                                 {"file": "public.kb.zip", "code": "E-KB-MERGE"}], status


def test_ac582_check_and_every_writing_command_are_refused_read_only(world):
    folder = world.folder("readonly", [world.whole], world.trusting())
    checked, = world.ask(folder, ("check", {}))
    assert code_of(checked) == "E-KB-READONLY", checked.value
    shown = Path(os.path.realpath(folder)).as_posix()  # as the engine writes the folder, with `/` (`kbfolder.resolved`)
    assert "each part was judged at its export" in checked.value and shown in checked.value, checked.value
    before = sorted((entry.name, entry.read_bytes()) for entry in folder.iterdir())
    refused = {}
    for argv in (["mint", "adr", "A title"], ["retire", "ADR-1", "--reason", "x"], ["sync"], ["system", "fetch"],
                 ["draft", "start"], ["check"], ["fix", "--plan"]):
        done = kbimport.cli(world.box, folder.parent, *argv, env={"TESSR_KB_DIR": str(folder)})
        if done.returncode != 1 or "error[E-KB-READONLY]" not in done.stderr or "a clone of" not in done.stderr:
            refused[" ".join(argv)] = (done.returncode, done.stdout, done.stderr)
    assert not refused, f"commands not refused E-KB-READONLY, exit 1, over an import: {refused}"
    assert sorted((entry.name, entry.read_bytes()) for entry in folder.iterdir()) == before, "the folder was written"


def test_ac337_the_tree_of_an_import_is_its_parts_commit_and_any_other_is_refused(world):
    folder = world.folder("tree", [world.whole], world.trusting())
    first, = world.ask(folder, RESOLVE)
    identity = first.value["knowledge_base"]["parts"][0]["identity"]
    named = ["default", world.commit, identity]
    answers = world.ask(folder, *[("resolve", {"address": "ADR-1", "tree": tree}) for tree in named],
                        *[(tool, {**arguments, "tree": tree}) for tree in ("worktree", "staged", "HEAD", "main")
                          for tool, arguments in (RESOLVE, ("brief", {"address": "ADR-1"}),
                                                  ("list", {"registry": "adr"}))])
    assert [code_of(answer) for answer in answers[:3]] == [None, None, None], [a.value for a in answers[:3]]
    assert all(answer.value["coordinate"] == world.commit for answer in answers[:3])
    assert [code_of(answer) for answer in answers[3:]] == ["E-KB-TREE"] * 12, [a.value for a in answers[3:]]
    assert all(world.commit in answer.value for answer in answers[3:]), "an E-KB-TREE that does not name the commit"


NEVER = "ADR-" + "99"
"""An Address the fixture never allocated, written in two pieces: whole, it would cite this repository's own."""
ABSENT = ("ADR-2", "ADR-2.1", NEVER, "JOB-1", "NOPE-1", "Vault", "nothing of that name")
"""Withheld by the view (`ADR-2`, `Vault`, the Registry of `JOB-1`), never allocated, of no declared prefix, no name."""
DENIED = ("E-RESOLVE-UNKNOWN", "E-RESOLVE-SECTION", "E-RESOLVE-ADDRESS", "E-BRIEF-TERM", "no registry here has the prefix")
"""What no answer over an import holds (AC-332): a clone's refusal codes, and the words that a prefix is no Registry's,
which over a file would tell a withheld Registry from one never declared."""
NAMES = ("Vault", "nothing of that name")
"""The arguments of `ABSENT` that are no Address by their shape: one name the view withholds, one never declared. A
refusal's `found` writes them between double quotes and an Address bare, as the clone's refusals do."""


HIGHEST = "; the highest ADR it holds is ADR-3"
"""The clause `E-KB-ABSENT` adds for an argument of the prefix `ADR`, which the view fixture's file shows `ADR-1` and
`ADR-3` of (AC-332): the `highest` that `kinds` gives `adr`."""
CLAUSED = ("ADR-2", "ADR-2.1", NEVER)
"""The arguments of `ABSENT` whose prefix is that of a Registry the file shows an Entry of."""


def test_ac332_what_a_view_withholds_and_what_was_never_allocated_are_refused_with_the_same_bytes(world):
    folder = world.folder("view", [world.view], world.trusting())
    shown, kinds = world.ask(folder, RESOLVE, ("kinds", {}))
    assert not shown.refused and shown.value["knowledge_base"]["parts"][0]["withholds"] is True, shown.value
    adr = next(row for row in kinds.value["registries"] if row["registry"] == "adr")
    assert adr["highest"] == "ADR-3", adr
    for tool in ("resolve", "brief", "cites", "citers"):
        answers = world.ask(folder, *[(tool, {"address": argument}) for argument in ABSENT])
        texts: dict[tuple[bool, bool], set[str]] = {}
        for argument, answer in zip(ABSENT, answers):
            assert code_of(answer) == "E-KB-ABSENT", f"{tool} {argument}: {answer.value}"
            assert not any(code in answer.value for code in DENIED), answer.value
            assert "did you mean" not in answer.value and "Secret plan" not in answer.value, answer.value
            written = f'"{argument}"' if argument in NAMES else argument
            assert f"found {written}.\n" in answer.value, f"{tool} {argument}: {answer.value}"
            sentence = f"{argument} {NOT_HERE}{HIGHEST if argument in CLAUSED else ''}"
            assert sentence in answer.value and answer.value.count("the highest") == (argument in CLAUSED), \
                f"{tool} {argument}: the sentence, with the highest clause only of a prefix the file shows an " \
                f"Entry of, is not {sentence!r}:\n{answer.value}"
            texts.setdefault((argument in NAMES, argument in CLAUSED), set()).add(
                answer.value.replace(argument, "<argument>"))
        for (named, claused), said in texts.items():
            assert len(said) == 1, (f"{tool} tells a withheld {'name' if named else 'node'} from one never "
                                    f"allocated{' of a shown prefix' if claused else ''}:\n" + "\n".join(sorted(said)))
        claused, = texts[(False, True)]
        address, = texts[(False, False)]
        name, = texts[(True, False)]
        assert claused.replace(HIGHEST, "") == address, f"{tool}: more than the clause tells a prefix:\n{claused}\n" \
                                                        f"{address}"
        assert name == address.replace("found <argument>.", 'found "<argument>".'), \
            f"{tool} says more of a name than of an address:\n{name}\n{address}"
        next_line = next(line.strip() for line in address.splitlines() if line.strip().startswith("next:"))
        assert next_line == ("next: search for its topic with find, by words; a number near it names another "
                             "document, so offer none in its place"), \
            f"{tool}: the next line sends to find by words and names neither hint nor list (AC-332): {next_line!r}"


def test_ac332_a_list_and_the_kinds_of_a_view_hold_only_what_it_shows(world):
    folder = world.folder("view-lists", [world.view], world.trusting())
    kinds, listed, withheld = world.ask(folder, ("kinds", {}), ("list", {"registry": "adr"}),
                                        ("list", {"registry": "tasks"}))
    assert [row["registry"] for row in kinds.value["registries"]] == ["adr", "lexicon"], kinds.value["registries"]
    assert all(row["counter"] is None for row in kinds.value["registries"]), kinds.value["registries"]
    assert [entry["address"] for entry in listed.value["entries"]] == ["ADR-1", "ADR-3"], listed.value["entries"]
    assert code_of(withheld) == "E-KB-ABSENT", withheld.value


def test_ac332_find_answers_no_hit_of_a_withheld_entry_and_counts_the_shown_entries_alone(world):
    folder = world.folder("view-find", [world.view], world.trusting())
    query = ("find", {"registry": "adr", "words": ["secret", "plan"]})
    listed, found = world.ask(folder, ("list", {"registry": "adr"}), query)
    _, (in_clone,) = kbimport.session(world.box, world.clone, [query])
    assert "ADR-2" in [hit["entry"] for hit in in_clone.value["hits"]], "the clone finds the withheld decision"
    assert not found.refused and found.value["hits"] == [], found.value
    shown = [entry["state"] for entry in listed.value["entries"]]
    registry = found.value["stages"][0]
    assert registry["entries"] == len(shown) == 2 and sum(registry["by_state"].values()) == len(shown), registry
    assert in_clone.value["stages"][0]["entries"] == 3, in_clone.value["stages"][0]
    assert all(row["entries"] <= len(shown) for row in found.value["stages"]), found.value["stages"]


def test_the_import_tool_adds_a_file_until_the_engine_stops_and_refuses_a_second_part(world):
    folder = world.folder("by-hand", [], world.trusting())
    signature = kbimport.manifest_of(world.whole).with_name(kbimport.manifest_of(world.whole).name + ".sig")
    assert signature.exists()
    before, imported, again, resolved, second, still = world.ask(
        folder, ("kinds", {}), ("import", {"path": str(world.whole)}), ("import", {"path": str(world.whole)}),
        RESOLVE, ("import", {"path": str(world.view)}), RESOLVE)
    assert code_of(before) == "E-KB-EMPTY" and "no *.kb.zip file" in before.value, before.value
    assert "E-KB-ABSENT" not in before.value, before.value
    assert not imported.refused, imported.value
    assert [part["commit"] for part in imported.value["imported"]] == [world.commit], imported.value
    assert imported.value["imported"][0]["publisher"] == "upstream", imported.value
    assert again.value == imported.value, "the same file imported again answers otherwise"
    assert not resolved.refused and resolved.value["address"] == "ADR-1", resolved.value
    assert code_of(second) == "E-KB-MERGE" and "all.kb.zip" in second.value, second.value
    assert still.value == resolved.value, "a refused second import changed what is served"
    assert sorted(entry.name for entry in folder.iterdir()) == ["trust.toml"], "the import wrote the folder"


def test_a_file_imported_by_hand_is_verified_by_a_pinned_key_whatever_the_trust_file_marks_trusted(world):
    folder = world.folder("by-hand-unsigned", [], kbimport.trust(trusted=("all.kb.zip",)))
    lonely = world.root / "lonely"
    lonely.mkdir()
    shutil.copy(world.whole, lonely)
    answer, = world.ask(folder, ("import", {"path": str(lonely / "all.kb.zip")}))
    assert code_of(answer) == "E-KB-SIGNATURE", answer.value


def test_inside_a_clone_import_naming_no_folder_is_refused_and_a_door_given_kb_serves_the_folder(world):
    folder = world.folder("beside-a-clone", [world.whole], world.trusting())
    _, answers = kbimport.session(world.box, world.clone, [("import", {"path": str(world.whole)}),
                                                           ("resolve", {"address": "ADR-1"})])
    assert code_of(answers[0]) == "E-KB-IN-CLONE", answers[0].value
    assert not answers[1].refused and "knowledge_base" not in answers[1].value, answers[1].value
    _, (launched,) = kbimport.session(world.box, world.clone, [RESOLVE], "--kb", str(folder))
    assert not launched.refused and [part["commit"] for part in launched.value["knowledge_base"]["parts"]] == [
        world.commit], f"the door started in the clone with --kb {folder} answered {launched.value}"
    typed = kbimport.cli(world.box, world.clone, "kb", "import", str(world.whole))
    assert typed.returncode == 1 and "error[E-KB-IN-CLONE]" in typed.stderr, (typed.returncode, typed.stderr)
    named = kbimport.cli(world.box, world.clone, "status", "--json", env={"TESSR_KB_DIR": str(folder)})
    assert named.returncode == 0 and json.loads(named.stdout)["mode"] != "knowledge-base", named.stdout


def test_ac581_the_folder_is_found_by_option_then_variable_then_default_and_never_written(world):
    home = world.root / "located"
    default = kbimport.folder(home / ".tessera" / "kb", [world.whole], world.trusting())
    named = world.folder("located-named", [world.view], world.trusting())
    world.folders.append(default)
    (home / "deep" / "er").mkdir(parents=True)
    cache = world.root / "cache"
    env = {"XDG_CACHE_HOME": str(cache)}
    kept = {folder: sorted((entry.name, entry.read_bytes(), entry.stat().st_mtime_ns) for entry in folder.iterdir())
            for folder in (default, named)}
    # Each folder as the engine writes it, every link resolved, with `/` (`kbfolder.resolved`).
    shown = {folder: Path(os.path.realpath(folder)).as_posix() for folder in (default, named)}
    try:
        for cwd in (home, home / "deep" / "er"):
            done = kbimport.cli(world.box, cwd, "status", "--json", env=env)
            assert done.returncode == 0, done.stderr
            status = json.loads(done.stdout)
            assert status["mode"] == "knowledge-base" and status["folder"] == shown[default], status
            assert [part["view"] for part in status["parts"]] == ["all"], status
        done = kbimport.cli(world.box, home, "status", "--json", env={**env, "TESSR_KB_DIR": str(named)})
        assert json.loads(done.stdout)["folder"] == shown[named], done.stdout
        _, answers = kbimport.session(world.box, home, [RESOLVE], "--kb", str(named),
                                      env={**env, "TESSR_KB_DIR": str(default)})
        assert answers[0].value["knowledge_base"]["parts"][0]["withholds"] is True, "--kb did not win over the variable"
        text = kbimport.cli(world.box, home, "status", env=env)
        assert text.stdout.splitlines()[:2] == ["mode: knowledge-base", f"folder: {shown[default]}"], (
            text.stdout)
        for folder in (default, named):
            assert sorted((entry.name, entry.read_bytes(), entry.stat().st_mtime_ns)
                          for entry in folder.iterdir()) == kept[folder], f"{folder} was written"
        states = sorted(path.relative_to(cache).as_posix() for path in cache.rglob("engine.json"))
        assert len(states) == 2 and all(re.fullmatch(r"tessera/kb/[0-9a-f]{16}/engine\.json", state)
                                        for state in states), states
    finally:
        for folder in (default, named):
            kbimport.cli(world.box, home, "system", "engine", "stop", env={**env, "TESSR_KB_DIR": str(folder)})


def test_ac337_the_doors_instructions_over_an_import_are_one_fixed_text_naming_no_part(world):
    """AC-337, amended on 2026-12-19: each source lists the nine tools it serves, `check` left out over the folder and
    `import` in the clone."""
    whole = world.folder("says-whole", [world.whole], world.trusting())
    view = world.folder("says-view", [world.view], world.trusting())
    over_whole, _ = kbimport.session(world.box, whole.parent, [], "--kb", str(whole))
    over_view, _ = kbimport.session(world.box, view.parent, [], "--kb", str(view))
    over_clone, _ = kbimport.session(world.box, world.clone, [])
    fixed = f"{over_clone['instructions']}\n\n{mcp.IMPORTED}"
    assert over_whole["instructions"] == over_view["instructions"] == fixed, (over_whole, over_view)
    assert world.commit not in fixed and "upstream" not in fixed and "committed 2026" not in fixed, fixed
    assert "knowledge base" not in over_clone["instructions"], over_clone["instructions"]
    clone_tools, folder_tools = (kbimport.tools(world.box, cwd, *launch)
                                 for cwd, launch in ((world.clone, ()), (whole.parent, ("--kb", str(whole)))))
    shared = ["hint", "resolve", "cites", "citers", "brief", "list", "kinds", "find"]
    assert [tool["name"] for tool in folder_tools] == [*shared, "import"], folder_tools
    assert [tool["name"] for tool in clone_tools] == [*shared[:5], "check", *shared[5:]], clone_tools
    assert [tool for tool in clone_tools if tool["name"] != "check"] == folder_tools[:-1], \
        "each tool both lists hold is the same bytes in both"
    assert "It is read-only: it serves no check, and every writing command is refused." in fixed, fixed


class Door:
    """One `tessr system mcp --kb <folder>` process: each line it writes kept as it wrote it, read on a thread."""

    def __init__(self, box: Sandbox, folder: Path):
        self.errors = folder.parent / f"door-{id(self)}.err"
        with open(self.errors, "wb") as errors:
            self.proc = subprocess.Popen([*TESSR, "system", "mcp", "--client", kbimport.CLIENT, "--kb", str(folder)],
                                         cwd=folder.parent, env=box.env, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=errors)
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(line) for line in self.proc.stdout], daemon=True).start()

    def send(self, message: dict[str, Any]) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8") + b"\n")
        self.proc.stdin.flush()

    def line(self, seconds: float, awaited: str) -> bytes:
        try:
            return self.lines.get(timeout=seconds)
        except queue.Empty:
            raise AssertionError(f"the door wrote nothing within {seconds} s, awaited: {awaited}; its error stream: "
                                 f"{self.errors.read_text('utf-8', 'replace')}") from None

    def close(self) -> None:
        self.proc.stdin.close()
        self.proc.wait(timeout=60)
        self.proc.stdout.close()


MODERN = {mcp.VERSION_KEY: mcp.CURRENT_REVISION, mcp.CAPABILITIES_KEY: {}}
WAIT = 60


def handshakes(box: Sandbox, folder: Path) -> tuple[list[bytes], Door]:
    """Each handshake revision's `initialize` and `tools/list`, then the current revision's `server/discover` and
    `tools/list`, each in a door of its own, as the door wrote them; and the first door, left open."""
    said: list[bytes] = []
    doors = []
    for revision in mcp.HANDSHAKE_REVISIONS:
        door = Door(box, folder)
        doors.append(door)
        door.send({"id": 0, "method": "initialize", "params": {"protocolVersion": revision, "capabilities": {},
                                                               "clientInfo": {"name": "t", "version": "0"}}})
        said.append(door.line(WAIT, f"initialize {revision}"))
        door.send({"method": "notifications/initialized"})
        door.send({"id": 1, "method": "tools/list"})
        said.append(door.line(WAIT, f"tools/list {revision}"))
    door = Door(box, folder)
    doors.append(door)
    door.send({"id": 0, "method": "server/discover", "params": {"_meta": MODERN}})
    said.append(door.line(WAIT, "server/discover"))
    door.send({"id": 1, "method": "tools/list", "params": {"_meta": MODERN}})
    said.append(door.line(WAIT, "tools/list, current revision"))
    for other in doors[1:]:
        other.close()
    return said, doors[0]


@pytest.mark.skipif(os.name == "nt", reason="the import is held on a named pipe, which Windows' file system has not")
def test_ac581_the_handshake_waits_for_nothing_and_a_tool_call_waits_for_the_import(world):
    folder = world.folder("held", [], world.trusting())
    shutil.copy(world.whole, folder / world.whole.name)
    signed = kbimport.manifest_of(world.whole)
    signature = signed.with_name(signed.name + ".sig")
    held = folder / signature.name
    # The engine's import reads the file's signature after the trust file and before it verifies or merges anything:
    # a named pipe no one writes holds the import there until the test writes the signature into it.
    os.mkfifo(held)
    released = False

    def release(waiting: bool) -> None:
        """The signature written into the pipe, once: waiting for the import to open it, or, after a failure, only
        when it already has, so no engine is left holding its import."""
        nonlocal released
        if released:
            return
        released = True
        try:
            descriptor = os.open(held, os.O_WRONLY if waiting else os.O_WRONLY | os.O_NONBLOCK)
        except OSError:
            return
        with open(descriptor, "wb") as pipe:
            pipe.write(signature.read_bytes())

    try:
        before, door = handshakes(world.box, folder)
        door.send({"id": 2, "method": "tools/call", "params": {"name": "brief", "arguments": {"address": "ADR-1"}}})
        with pytest.raises(queue.Empty):
            door.lines.get(timeout=0.5)
        release(waiting=True)
        answer = json.loads(door.line(WAIT, "brief, once the import was released"))
        door.close()
    finally:
        release(waiting=False)
    assert "error" not in answer and not answer["result"].get("isError"), answer
    base = json.loads(answer["result"]["content"][0]["text"])["knowledge_base"]
    assert [part["publisher"] for part in base["parts"]] == ["upstream"], base
    after, door = handshakes(world.box, folder)
    door.close()
    assert before == after, (before, after)
    assert all(b"error" not in line for line in before), before


def test_ac581_over_a_trust_file_that_cannot_be_read_initialize_is_refused_e_kb_trust(world):
    folder = world.folder("untrusting", [world.whole], 'schema = 1\nsurprise = true\n')
    door = Door(world.box, folder)
    door.send({"id": 0, "method": "initialize", "params": {"protocolVersion": mcp.HANDSHAKE_DEFAULT,
                                                           "capabilities": {}, "clientInfo": {"name": "t"}}})
    answer = json.loads(door.line(WAIT, "initialize"))
    door.close()
    assert "E-KB-TRUST" in json.dumps(answer.get("error")), answer


def hinted(answers: list[kbimport.Answer]) -> list[dict[str, Any]]:
    for answer in answers:
        assert not answer.refused, answer.value
        assert answer.value["partial"] is False and answer.value["fetched"] is None, answer.value
        assert not any(code in json.dumps(answer.value) for code in DENIED), answer.value
    return [answer.value for answer in answers]


def summary(answer: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [(item["address"], item["class"], item["span"]) for item in answer["items"]]


def test_ac334_the_hint_answers_addresses_names_and_titles_as_the_clone_never_a_nodes_text(world):
    folder = world.folder("hint", [world.whole], world.trusting())
    texts = ("Is the Ledger in ADR-1.2 or in adr-1?", "the Ledgers book", "the ledgers", "/Ledger",
             "what does the public decision say?")
    asked = [("hint", {"text": text}) for text in texts]
    first, alias, plural, path, title = hinted(world.ask(folder, *asked))
    assert summary(first)[:2] == [("ADR-1.2", "address", "ADR-1.2"), ("WORD-1", "name", "Ledger")], first
    _, over_clone = kbimport.session(world.box, world.clone, asked[:1])
    held = {key: value for key, value in first.items() if key not in kbimport.OUTSIDE}
    assert held == {key: value for key, value in over_clone[0].value.items() if key not in kbimport.OUTSIDE}, (
        first, over_clone[0].value)
    assert summary(alias) == [("WORD-1", "name", "Ledgers book")], alias
    assert summary(plural) == [("WORD-1", "name", "ledgers")], plural
    assert path["items"] == [], path
    assert [(item["address"], item["class"]) for item in title["items"]] == [("ADR-1", "title")], title
    lines = [line for text in (ADR_1_TEXT, ADR_2_TEXT) for line in text.splitlines() if len(line) > 20]
    for answer in (first, alias, plural, title):
        for item in answer["items"]:
            assert {"address", "title", "class", "span", "why"} <= set(item), item
            assert not any(line in json.dumps(item, ensure_ascii=False) for line in lines), item


def test_the_hint_bounds_its_items_and_reads_a_text_to_its_end_over_an_import(world):
    # refs: AC-334
    folder = world.folder("hint-bounds", [world.whole], world.trusting())
    seven = "ADR-1, ADR-2, ADR-3, JOB-1, JOB-2, WORD-1 and WORD-2"
    late = "x " * 199_997 + "\nADR-1"
    assert len(late.encode("utf-8")) == 400_000
    bounded, whole = hinted(world.ask(folder, ("hint", {"text": seven}), ("hint", {"text": late})))
    assert len(bounded["items"]) == 5 and bounded["not_shown"] == 2, bounded
    assert summary(whole) == [("ADR-1", "address", "ADR-1")] and whole["not_shown"] == 0, whole


def test_ac334_a_withheld_node_is_no_hint_item_by_its_address_its_title_or_a_near_match(world):
    folder = world.folder("hint-withheld", [world.withheld], world.trusting())
    texts = ("ADR-1 and ADR-1.2", "the public decision", "adr-1", "Adr-1.1 and ADR-001", "ADR-2 public decision")
    answers = hinted(world.ask(folder, *[("hint", {"text": text}) for text in texts]))
    for text, answer in zip(texts, answers):
        named = [item for item in answer["items"] if item["address"].upper().startswith("ADR-1")
                 and item["class"] != "unresolved"]
        assert not named, f"hint {json.dumps(text)} names the withheld ADR-1: {named}"
        assert "Public decision" not in json.dumps(answer), answer
    assert summary(answers[4]) == [("ADR-2", "address", "ADR-2")], answers[4]


def test_ac334_the_tools_listed_over_a_knowledge_folder_hold_no_lookup(world):
    folder = world.folder("hint-tools", [world.whole], world.trusting())
    names = [tool["name"] for tool in kbimport.tools(world.box, folder.parent, "--kb", str(folder))]
    assert "hint" in names and "lookup" not in names, names


POST_HINT = """import json, sys, time
from pathlib import Path
from tessr.doors.client import Client
kb = Path(sys.argv[1]) if sys.argv[1] else None
client = Client(kb or Path.cwd(), kb=kb)
for body in json.loads(sys.argv[2]):
    print(json.dumps(client.within("POST", "/v1/hint", {**body, "tree": "default"}, time.monotonic() + 120)))
"""
"""Each hint request of the second argument sent to the engine of the knowledge folder the first names, else to that of
the clone it runs in: what the hook door sends, as no other door sends `given`."""


def test_the_hint_over_an_import_reads_the_pointers_given_as_the_clone_does(world):
    # refs: AC-draft-dfc1fc-4
    folder = world.folder("given", [world.whole], world.trusting())
    absent = "-".join(("ADR", "900"))  # never granted and near no number, written so that this file does not cite it
    text = f"read ADR-1, ADR-2, JOB-1 and {absent}"

    def answers(cwd: Path, kb: str, bodies: list[dict[str, Any]]) -> list[dict[str, Any]]:
        done = world.box.run(cwd, [sys.executable, "-P", "-c", POST_HINT, kb, json.dumps(bodies)])
        replies = [json.loads(line) for line in done.stdout.splitlines()]
        assert [reply[0] for reply in replies] == [200] * len(bodies), replies
        return [outside(reply[1]) for reply in replies]

    world.ask(folder, ("hint", {"text": text}))  # each engine started, and the box stopping the folder's at the end
    [typed] = answers(world.clone, "", [{"text": text}])
    assert [item["address"] for item in typed["items"]] == ["ADR-1", "ADR-2", "JOB-1", absent], typed
    line = f'- ADR-1 "{typed["items"][0]["title"]}"'
    bodies = [{"text": text, "given": given} for given in ([], [line])]
    over_clone, over_import = answers(world.clone, "", bodies), answers(folder.parent, str(folder), bodies)
    assert over_import == over_clone
    assert [[item["address"] for item in answer["items"]] for answer in over_clone] == [
        ["ADR-1", "ADR-2", "JOB-1"], ["ADR-2", "JOB-1"]], over_clone

def test_the_hint_over_an_import_names_no_id_whose_registry_it_does_not_show(world):
    # refs: AC-332
    """`JOB-1`, its Registry withheld, and `CR-5`, whose prefix no Registry of the repository has, answer alike."""
    folder = world.folder("hint-undeclared", [world.view], world.trusting())
    withheld, undeclared = hinted(world.ask(folder, ("hint", {"text": "about JOB-1"}), ("hint", {"text": "about CR-5"})))
    assert (withheld["items"], undeclared["items"]) == ([], []), (withheld, undeclared)


def test_ac332_the_hint_answers_a_withheld_address_as_one_never_allocated(world):
    folder = world.folder("hint-view", [world.view], world.trusting())
    never = "ADR-" + "7"
    withheld, allocated = hinted(world.ask(folder, ("hint", {"text": "about Vault and ADR-2"}),
                                           ("hint", {"text": f"about Nothing and {never}"})))
    assert [(item["address"], item["class"], item["why"], item["highest"], item["entry"])
            for item in withheld["items"]] == [("ADR-2", "unresolved", NOT_HERE + HIGHEST, "ADR-3", None)], withheld
    assert not any(character.isdigit() for character in NOT_HERE)
    swapped = json.dumps(withheld, sort_keys=True).replace("ADR-2", never).replace("Vault", "Nothing")
    assert swapped == json.dumps(allocated, sort_keys=True), (withheld, allocated)


def outside(answer: dict[str, Any]) -> dict[str, Any]:
    """An answer less the fields ADR-30.2.6 states differ between a clone and an import."""
    return {key: value for key, value in answer.items() if key not in kbimport.OUTSIDE}


def classed(answer: dict[str, Any]) -> list[tuple[str, str, str | None]]:
    return [(item["address"], item["class"], item["why"]) for item in answer["items"]]


RENAMED = "ITEM"
"""The prefix the renamed copy gives `tasks` (AC-334)."""


@pytest.fixture(scope="module")
def renamed(world):
    """A copy of the view fixture whose `tasks` prefix was changed from `JOB` to `TASK` (ADR-1.2), its tokens rewritten
    by `tessr fix` and its Ledger converged, then `adr` read under the cite policy `strict`; the view `all` of that
    commit, signed, in a folder of its own. The clone and the folder."""
    box = world.box
    clone = view_fixture(box, "renamed")
    config = clone / CONFIG
    text = config.read_text("utf-8")
    declared = '[registries.tasks]\nprefix = "JOB"'
    assert text.count(declared) == 1 and text.count("[registries.adr]\n") == 1, text
    box.write(config, text.replace(declared, f'[registries.tasks]\nprefix = "{RENAMED}"'))
    box.git(clone, "add", "-A")
    box.tessr(clone, "fix")
    box.commit_all(clone, f"the tasks' prefix is {RENAMED}")
    box.push(clone)
    box.tessr(clone, "setup", "converge")
    text = config.read_text("utf-8")
    box.write(config, text.replace("[registries.adr]\n", '[registries.adr]\ncite_policy = "strict"\n'))
    box.commit_all(clone, "adr is read strict")
    box.push(clone)
    box.tessr(clone, "system", "fetch")
    file = kbimport.exported(box, clone, world.root / "out-renamed")
    world.publisher.sign(kbimport.manifest_of(file))
    declared = {row["registry"]: row["declared"] for row in json.loads(kbimport.manifest_of(file).read_bytes())[
        "registries"]}
    assert declared["tasks"]["former"] == ["JOB"] and declared["adr"]["cite_policy"] == "strict", declared
    return clone, world.folder("renamed", [file], world.trusting())


def test_ac334_a_span_in_a_former_prefix_is_read_through_the_files_grammar_as_the_clone_reads_it(world, renamed):
    clone, folder = renamed
    texts = ("see JOB-1", "JOB-2 and JOB-3", "see JOB-9")
    asked = [("hint", {"text": text}) for text in texts]
    held, two, never = hinted(world.ask(folder, *asked))
    _, over_clone = kbimport.session(world.box, clone, asked)
    assert classed(held) == [(f"{RENAMED}-1", "near", 'did you mean, for "JOB-1"')], held
    assert [item["title"] for item in held["items"]] == ["First task"], held
    assert classed(two)[0] == (f"{RENAMED}-2", "near", 'did you mean, for "JOB-2"'), two
    assert classed(two)[1][:2] == ("JOB-3", "unresolved") and classed(two)[1][2].startswith(
        f"reads as {RENAMED}-3, the entry is pending in this tree"), ("JOB-3 is allocated, its row on no default branch", two)
    for text, answer, clone_answer in zip(texts[:2], (held, two), over_clone[:2]):
        assert outside(answer) == outside(clone_answer.value), (text, answer, clone_answer.value)
    assert classed(never) == [("JOB-9", "unresolved", NOT_HERE)], never
    assert classed(over_clone[2].value)[0][2].startswith(f"reads as {RENAMED}-9, "), (
        "the clone names the counter, the one stated difference (AC-332)", over_clone[2].value)
    said = json.dumps([held, two, never])
    assert "no registry here has the prefix" not in said, said


def test_ac334_a_padded_address_answers_as_the_clone_answers_it_under_each_cite_policy(world, renamed):
    """`relaxed`: the view fixture's file, where `ADR-001` is `ADR-1`; `strict`: the renamed copy's, where `ADR-001`
    names nothing and is read as `ADR-1` by "did you mean". A padded span whose reading the file holds no node for is
    named by `E-KB-ABSENT`'s sentence, where the clone names a counter (AC-332)."""
    texts = ("see ADR-001", "ADR-003 and ADR-001.2", "ADR-0001.1")
    never = "ADR-" + "009"
    asked = [("hint", {"text": text}) for text in (*texts, never)]
    relaxed = world.folder("hint-padded", [world.whole], world.trusting())
    clone, strict = renamed
    answers = {}
    for policy, cwd, folder in (("relaxed", world.clone, relaxed), ("strict", clone, strict)):
        over_import = hinted(world.ask(folder, *asked))
        _, over_clone = kbimport.session(world.box, cwd, asked)
        for text, answer, clone_answer in zip(texts, over_import, over_clone):
            assert outside(answer) == outside(clone_answer.value), (policy, text, answer, clone_answer.value)
        highest = next(row["highest"] for row in world.ask(folder, ("kinds", {}))[0].value["registries"]
                       if row["registry"] == "adr")
        assert classed(over_import[-1]) == [(never, "unresolved", f"{NOT_HERE}; the highest ADR it holds is {highest}")
                                            ], (policy, over_import[-1])
        answers[policy] = over_import
    assert classed(answers["relaxed"][0]) == [("ADR-1", "address", None)], answers["relaxed"][0]
    assert classed(answers["strict"][0]) == [("ADR-1", "near", 'did you mean, for "ADR-001"')], answers["strict"][0]
    assert [item["class"] for item in answers["strict"][1]["items"]] == ["near", "near"], answers["strict"][1]


@pytest.fixture(scope="module")
def scoped(world):
    """AC-323's scoped fixture, `lib` fetched, at the variant whose `ADR-1` cites `lib`'s `DEC-1` alone, exported with
    `open = ["lib"]`, signed, in a folder of its own, and again withholding both roots that cite it. The clone, the
    folder, the file and the folder of the second file."""
    box = world.box
    clone = scoped_fixture(box)
    box.tessr(clone, "system", "fetch")
    commit = cites_dec1(box, clone)
    file = kbimport.exported(box, clone, world.root / "out-scoped", "public", OPEN_LIB, tree=commit)
    uncited = kbimport.exported(box, clone, world.root / "out-uncited", "public", NO_CITER, tree=commit)
    for made in (file, uncited):
        world.publisher.sign(kbimport.manifest_of(made))
    return (clone, world.folder("scoped", [file], world.trusting()), file,
            world.folder("uncited", [uncited], world.trusting()))


def test_ac334_a_foreign_address_is_an_item_when_a_shown_roots_citation_of_it_is_verified(world, scoped):
    clone, folder, file, _ = scoped
    lines = [json.loads(line) for line in unzipped(file.read_bytes())["citations.jsonl"].splitlines()]
    kept = [(line["root"], line["span"], line["verdict"]) for line in lines if line.get("scope") == LIB]
    assert ("ADR-1", SHARED, "verified") in kept, f"the exporter keeps no verified Citation of {SHARED}: {kept}"
    asked = [("hint", {"text": f"see {SHARED}"}), ("hint", {"text": f"see {UNKNOWN}"})]
    cited, uncited = hinted(world.ask(folder, *asked))
    _, over_clone = kbimport.session(world.box, clone, asked)
    assert summary(cited) == [(SHARED, "address", SHARED)], cited
    assert uncited["items"] == [] and uncited["not_shown"] == 0, uncited
    held, unheld = [outside(clone_answer.value) for clone_answer in over_clone]
    # The two differences AC-333 states: the clone gives the title in the scope's store, the import none;
    assert [item["title"] for item in cited["items"]] == [None], cited
    assert [item["title"] for item in held["items"]] == ["Shared rule"], held
    assert outside(cited) == {**held, "items": [{**item, "title": None} for item in held["items"]]}, (cited, held)
    # and a foreign Address the store does not hold has no item over the import.
    assert [(item["class"], item["span"], item["why"]) for item in unheld["items"]] == [
        ("unresolved", UNKNOWN, f"not in the scope {LIB}")], unheld


def test_adr30_2_6_a_retired_entrys_card_under_a_view_without_history_says_its_text_is_absent(world):
    """ADR-30.2.6: `ADR-3`, retired, is a card of the view, which keeps no history; `ADR-1`, shown, is none."""
    folder = world.folder("view-card", [world.view], world.trusting())
    resolved, brief, shown = world.ask(folder, ("resolve", {"address": "ADR-3"}), ("brief", {"address": "ADR-3"}),
                                       ("brief", {"address": "ADR-1"}))
    assert resolved.value["path"] is None and resolved.value["text_absent"] == NO_TEXT, resolved.value
    assert (brief.value["node"]["text"], brief.value["node"]["text_absent"]) == (None, NO_TEXT), brief.value["node"]
    assert shown.value["node"]["text"] and "text_absent" not in shown.value["node"], shown.value["node"]
    whole = world.folder("whole-card", [world.whole], world.trusting())
    kept, = world.ask(whole, ("brief", {"address": "ADR-3"}))
    assert "text_absent" not in kept.value["node"], f"a file that keeps the history holds no card: {kept.value['node']}"


def test_ac334_a_span_of_no_shown_prefix_or_case_gets_the_clones_near_items_and_an_absent_number_none(world):
    """ADR-30.2.6: a near item is drawn from the nodes the file shows; a span that reads as an Address of a shown
    Registry with no node in the file gets `E-KB-ABSENT`'s reason and no near item; in another case than the
    prefix's own, no item at all."""
    asked = [("hint", {"text": "adr-1"}), ("hint", {"text": "ADX-3"})]
    over_import = hinted(world.ask(world.folder("near", [world.whole], world.trusting()), *asked))
    _, over_clone = kbimport.session(world.box, world.clone, asked)
    held = {json.loads(line)["address"] for line in unzipped(world.whole.read_bytes())["nodes.jsonl"].splitlines()}
    for call, answer, clone_answer in zip(asked, over_import, over_clone):
        assert outside(answer) == outside(clone_answer.value), (call, answer, clone_answer.value)
        assert answer["items"] and all(item["class"] == "near" and item["address"] in held
                                       for item in answer["items"]), (call, answer)
    absent, = hinted(world.ask(world.folder("near-view", [world.view], world.trusting()), ("hint", {"text": "adr-2"})))
    assert absent["items"] == [], absent


ALLOWED = OPEN_LIB.replace('include = ["*"]', 'include = ["*"]\nexclude = ["ADR-2"]').replace('"remove"', '"allow"')
"""`OPEN_LIB` withholding `ADR-2` under `dangling = "allow"`: the file keeps a card of it, its Address and its title."""


def test_ac334_a_card_kept_under_allow_is_a_title_item_and_no_name_item(world, scoped):
    """The card is the exporter's own, read from the file it wrote: `ADR-2` with its title and no text."""
    clone, _, file, _ = scoped
    commit = json.loads(unzipped(file.read_bytes())["manifest.json"])["stamp"]["commit"]
    allowed = kbimport.exported(world.box, clone, world.root / "out-allowed", "public", ALLOWED, tree=commit)
    world.publisher.sign(kbimport.manifest_of(allowed))
    nodes = [json.loads(line) for line in unzipped(allowed.read_bytes())["nodes.jsonl"].splitlines()]
    card, = (node for node in nodes if node["address"] == "ADR-2")
    assert (card["title"], card["path"], card["text_bytes"]) == ("Secret plan", None, 0), f"ADR-2 is no card: {card}"
    assert b"It builds on" not in unzipped(allowed.read_bytes())["text.md"], "the file holds the withheld text"
    folder = world.folder("allowed", [allowed], world.trusting())
    calls = [("resolve", {"address": "ADR-2"}), ("brief", {"address": "ADR-2"}), ("cites", {"address": "ADR-2"}),
             ("cites", {"address": "ADR-1"}), ("list", {"registry": "adr"}), ("citers", {"address": "ADR-2"}),
             ("brief", {"address": "ADR-1"}), ("resolve", {"address": "ADR-1"})]
    resolved, brief, cites, citing, listed, citers, shown_brief, shown_resolved = world.ask(folder, *calls)
    for answer in (resolved, brief, cites, citing, listed, citers, shown_brief, shown_resolved):
        assert not answer.refused, f"a card the exporter wrote breaks an answer: {answer.value}"
    assert resolved.value["path"] is None and resolved.value["text_absent"] == NO_TEXT, resolved.value
    assert citers.value["citers"] and {row["path"] for row in citers.value["citers"]} == {
        "docs/adr/ADR-001-the-public-decision.md"}, f"citers of the card lists the edges allow keeps: {citers.value}"
    for answer in (cites, citing, listed, citers, shown_brief, shown_resolved):
        assert "text_absent" not in json.dumps(answer.value), f"text_absent is a card's alone: {answer.value}"
    _, in_clone = kbimport.session(world.box, clone, [(tool, {**arguments, "tree": commit}) for tool, arguments in
                                                      calls])
    for answer in in_clone:
        assert "text_absent" not in json.dumps(answer.value), f"no answer of a clone holds text_absent: {answer.value}"
    printed = kbimport.cli(world.box, folder.parent, "brief", "ADR-2", env={"TESSR_KB_DIR": str(folder)})
    assert printed.returncode == 0 and f"\n\n{NO_TEXT}\n" in printed.stdout and "== text" not in printed.stdout, \
        f"the command prints the sentence where a brief prints the text: {printed.stdout}{printed.stderr}"
    assert {key: resolved.value.get(key) for key in ("address", "id", "registry", "state", "path", "lines")} == {
        "address": "ADR-2", "id": "ADR-2", "registry": "adr", "state": "bound", "path": None, "lines": None}, \
        resolved.value
    assert cites.value["cites"] == [], cites.value
    row = {"address": "ADR-2", "code": None, "entry": "ADR-2", "line": None, "path": None, "registry": "adr",
           "state": "bound", "title": "Secret plan"}
    assert row in citing.value["cites"], citing.value
    assert brief.value["node"] == {"address": "ADR-2", "entry": "ADR-2", "lines": None, "path": None, "registry": "adr",
                                   "registry_title": brief.value["node"]["registry_title"], "state": "bound",
                                   "table_header": None, "text": None, "text_absent": NO_TEXT,
                                   "title": "Secret plan"}, brief.value["node"]
    assert {"address": "ADR-2", "line": None, "path": None, "state": "bound", "title": "Secret plan"} in \
        listed.value["entries"], listed.value
    assert "It builds on" not in json.dumps([answer.value for answer in (resolved, brief, cites, citing, listed)])
    titled, addressed = hinted(world.ask(folder, ("hint", {"text": "where is the secret plan kept?"}),
                                         ("hint", {"text": "see ADR-2"})))
    assert [(item["address"], item["class"], item["title"]) for item in titled["items"]] == [
        ("ADR-2", "title", "Secret plan")], titled
    assert not [item for item in titled["items"] + addressed["items"] if item["class"] == "name"], (titled, addressed)
    assert [(item["address"], item["class"]) for item in addressed["items"]] == [("ADR-2", "address")], addressed
    assert "It builds on" not in json.dumps([titled, addressed]), (titled, addressed)


def test_ac333_a_foreign_address_no_shown_root_verifies_is_no_item_where_the_clone_resolves_it(world, scoped):
    """AC-333's one foreign difference: `lib`'s `DEC-1` resolves in the clone's fetched store of `lib`, and the file that
    withholds both roots citing it vouches for it nowhere, so the import gives it no item; the rest of the answer is
    the clone's."""
    clone, _, _, uncited = scoped
    asked = [("hint", {"text": f"see {SHARED} and WORD-1"})]
    over_import, = hinted(world.ask(uncited, *asked))
    _, (over_clone,) = kbimport.session(world.box, clone, asked)
    assert summary(over_clone.value)[0] == (SHARED, "address", SHARED), over_clone.value
    assert summary(over_import) == summary(over_clone.value)[1:], (over_import, over_clone.value)
    assert outside(over_import) == {**outside(over_clone.value), "items": over_clone.value["items"][1:]}, (
        over_import, over_clone.value)



def test_ac569_over_a_file_that_withholds_the_brief_find_and_hint_read_its_nodes_alone(world):
    """AC-569, over the file `public.toml` writes (`ADR-2` and `Vault` withheld, `tasks` not shown): the brief of `ADR-1`
    names and counts no node the file does not hold; `find` of `adr` with the words `secret plan`, which only `ADR-2`'s
    title and the link the view cut hold together, answers no hit; and `hint` naming `ADR-2` and `ADR-1` names `ADR-1`
    alone with `not_shown` 0, its item for `ADR-2` the `unresolved` item of an Address never allocated, `ADR-7`'s. The
    same calls in the clone reach `ADR-2`, so the answers over the file prove something."""
    folder = world.folder("withheld-reads", [world.view], world.trusting())
    calls = [("brief", {"address": "ADR-1"}), ("find", {"registry": "adr", "words": ["secret", "plan"]}),
             ("hint", {"text": "see ADR-2 and ADR-1"})]
    brief, found, hint, never = world.ask(folder, *calls, ("hint", {"text": "see ADR-7"}))
    _, (clone_brief, clone_found, clone_hint) = kbimport.session(world.box, world.clone, calls)
    for answer in (brief, found, hint, never, clone_brief, clone_found, clone_hint):
        assert not answer.refused, answer.value
    items = [(item["address"], item["class"], item["title"]) for item in hint.value["items"]]
    assert items == [("ADR-1", "address", "Public decision"), ("ADR-2", "unresolved", None)], hint.value
    assert hint.value["not_shown"] == 0, hint.value
    unknown, = never.value["items"]
    assert (unknown["address"], unknown["class"]) == ("ADR-7", "unresolved"), never.value
    assert hint.value["items"][1]["why"] == unknown["why"], (
        f"the file's withheld ADR-2 is told as the never allocated ADR-7 is: {hint.value['items'][1]} {unknown}")
    assert ("ADR-2", "address") in [(item["address"], item["class"]) for item in clone_hint.value["items"]], (
        f"in the clone the hint resolves ADR-2: {clone_hint.value['items']}")
    held = {json.loads(line)["address"] for line in unzipped(world.view.read_bytes())["nodes.jsonl"].splitlines()}
    named = [cited["address"] for cited in brief.value["cites"]]
    named += [item["address"] for group in brief.value["cited_by"] for item in group["citers"]]
    assert named and set(named) <= held, f"the brief of ADR-1 names {named}; the file holds {sorted(held)}"
    assert brief.value["coverage"]["beyond"] == {"addresses": 0, "citers": 0}, brief.value["coverage"]
    assert brief.value["coverage"]["excluded"]["files"] is None, (
        f"a file that withholds carries no excluded count, so the brief counts none: {brief.value['coverage']}")
    in_clone = [cited["address"] for cited in clone_brief.value["cites"]]
    in_clone += [item["address"] for group in clone_brief.value["cited_by"] for item in group["citers"]]
    assert "ADR-2" in in_clone and not set(in_clone) <= held, (
        f"the clone's brief of ADR-1 names what the file withholds, so the brief over the file proves something: "
        f"{in_clone}")
    assert found.value["hits"] == [] and found.value["total"]["entries"] == 0, found.value
    assert "ADR-2" in [hit["address"] for hit in clone_found.value["hits"]], (
        f"in the clone the words reach ADR-2's title: {clone_found.value['hits']}")


def test_no_door_start_loads_the_markdown_parser_only_an_export_does(world):
    """ADR-19.2, amended again on 2026-12-14: `kb` imports `documents` for the residue gate alone, when an export runs
    it. Importing the CLI, the MCP door and every `kb` command's module loads no module of `documents`, and neither does
    the MCP door's process started over a knowledge folder and answering a call: the parser's import is paid by `tessr
    kb export` only, never by a door's start."""
    probe = ("import sys, tessr.doors.cli, tessr.doors.mcp, tessr.kb.text, tessr.kb.verify, tessr.kb.merge, "
             "tessr.kb.export, tessr.kb.view; print(' '.join(sorted(m for m in sys.modules if m.startswith('tessr.'))))")
    done = subprocess.run([TESSR[0], "-c", probe], cwd=world.root, env=world.box.env, capture_output=True,
                          encoding="utf-8", timeout=120)
    loaded = done.stdout.split()
    assert done.returncode == 0 and "tessr.kb.view" in loaded, (done.returncode, done.stderr)
    assert [name for name in loaded if name.startswith("tessr.documents")] == [], loaded
    folder = world.folder("door-start", [world.whole], world.trusting())
    messages = [{"jsonrpc": "2.0", "id": 0, "method": "initialize",
                 "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                            "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "kinds", "arguments": {}}}]
    door = subprocess.run([TESSR[0], "-X", "importtime", *TESSR[1:], "system", "mcp", "--client", kbimport.CLIENT,
                           "--kb", str(folder)], cwd=folder.parent, env=world.box.env,
                          input="".join(json.dumps(message) + "\n" for message in messages).encode("utf-8"),
                          capture_output=True, timeout=600)
    replies = {reply["id"]: reply for reply in map(json.loads, door.stdout.decode("utf-8").splitlines())
               if "id" in reply}
    assert 1 in replies and not replies[1]["result"].get("isError"), (door.stdout, door.stderr[-2000:])
    imported = re.findall(r"^import time:.*\| *(tessr\.\S+)$", door.stderr.decode("utf-8"), re.M)
    assert "tessr.doors.mcp" in imported, imported
    assert [name for name in imported if name.startswith("tessr.documents")] == [], imported
