"""The command line that explains itself, read from the build as shipped (ADR-32.2.2 to ADR-32.2.9): every help page
of a command ends with its examples and its `see:` line (AC-397), read from its one entry of the examples Registry
(AC-398, AC-399); `tessr explain` defines the words a newcomer met (AC-404, AC-406, AC-407); every declared name a help
or an example's output writes is one of the shipped words (AC-408); nothing shipped writes an address of Tessera's own
documents (AC-409). Each page is enumerated from the parser, never from a list written here."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from support.world import REPO, SRC, World, local_repo_with, package_copy, run_bounded, write_lf
from tessr.doors import cli
from tessr.doors.cli import LOADING, UNPAINTED, _parser
from tessr.doors.manual import cases, entries, entry_of
from tessr.foundation.words import read_words, shipped_words
from tessr.foundation.errors import CATALOG

WIDTH = 79
EXAMPLES = SRC / "tessr/manual/examples"
CASES = SRC / "tessr/manual/cases"
"""The folder of the cases Registry (ADR-32.2.5), which ships beside the examples; absent until its first entries."""
WORDS = SRC / "tessr/manual/words.md"
LEXICON = REPO / "docs/lexicon.md"
FOREIGN = re.compile(r"\b(?:ADR|UG|AC|RUL|MEAS|AUD|BASE|TASK)-[0-9]")
"""An id of a Registry of Tessera's repository that does not ship (ADR-32.2.1, AC-409)."""
UNSHIPPED = re.compile(FOREIGN.pattern.replace("TASK", "TASK|UGD|KBG|DNOTE"))
"""The same, for the files of the manual."""
UNWRAPPED = tuple(f"  {shell}: {line}" for shell, line in LOADING.items())
"""The loading lines `tessr system completion -h` prints whole, which AC-357 rules run as printed: the one exception to
the width of a help line besides `see:`, a contract question for the criteria (AC-397 against AC-357)."""


def pages() -> list[tuple[str, cli._Parser]]:
    """Every help page of a command, as the parser declares it: each command and subcommand, `fix` alone among those
    that hold subcommands, and each action with a help of its own, in the order of `tessr help --all`."""
    found, pending = [], [_parser()]
    while pending:
        parser = pending.pop(0)
        pending[:0] = list(parser.commands.values())
        declared = parser.declared
        if declared is not None and not (declared.subcommands and not declared.acts):
            found.append((parser.location(), parser))
    return found


GROUPS = ("setup", "registry", "ledger", "system", "system engine", "system index")


def tessr(world: World, cwd: Path, *argv: str, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    proc = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=cwd, env={**world.env, **(env or {})},
                       capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    return proc.returncode, proc.stdout, proc.stderr


def test_ac399_each_help_page_has_exactly_one_entry_and_each_entry_a_page():
    titles = [title for title, _ in pages()]
    held = [entry.title for entry in entries()]
    assert sorted(held) == sorted(set(held)), f"two entries share a title: {sorted(held)}"
    assert sorted(held) == sorted(titles), (f"pages with no entry {sorted(set(titles) - set(held))}; entries of no "
                                            f"page {sorted(set(held) - set(titles))}")


@pytest.mark.parametrize("entry", entries(), ids=lambda entry: entry.file)
def test_ac399_each_entry_has_the_shape_the_help_and_the_replay_read(entry):
    assert entry.defects == (), f"{entry.file}: {entry.defects}"
    assert entry.examples, f"{entry.file}: no example"


@pytest.mark.parametrize("title, parser", pages(), ids=lambda value: value if isinstance(value, str) else "")
def test_ac397_ac398_each_help_ends_with_its_entrys_first_examples_then_its_see_line(title, parser):
    text = parser.painted_help(UNPAINTED)
    lines = text.split("\n")[:-1]
    entry = entry_of(title)
    assert entry is not None, title
    shown = entry.examples[:3]
    tail = ["examples:"]
    for at, example in enumerate(shown):
        tail += [*([""] if at else []), f"  # {example.title}", f"  {example.command}"]
    tail += ["", f"see: src/tessr/manual/examples/{entry.file} in Tessera's source repository"]
    assert lines[-len(tail):] == tail, f"{title}:\n{text}"
    assert lines[-len(tail) - 1] == "", f"{title}: no blank line before examples:\n{text}"
    assert (REPO / "src/tessr/manual/examples" / entry.file).is_file()
    paragraph = text.split("\n\n")[2].split("\n")
    assert 1 <= len(paragraph) <= 8 and paragraph[0] and not paragraph[0].startswith(("positional", "options:",
                                                                                         "actions:")), (title, text)
    wide = [line for line in lines[:-1] if len(line) > WIDTH and line not in UNWRAPPED]
    assert wide == [], f"{title}: lines over {WIDTH} characters: {wide}"


def test_ac397_help_prints_the_same_bytes_as_h_and_a_group_prints_neither_section(world: World, tmp_path: Path):
    for title, _ in pages():
        words = title.split()[1:]
        assert tessr(world, tmp_path, "help", *words) == tessr(world, tmp_path, *words, "-h"), title
    for group in GROUPS:
        code, out, _ = tessr(world, tmp_path, *group.split(), "-h")
        assert code == 0 and "examples:" not in out and "see:" not in out, (group, out)


def test_ac398_a_changed_title_in_a_copy_of_the_package_is_printed_and_changes_the_build(world: World, tmp_path: Path):
    source = package_copy(tmp_path / "copy")
    entry = entry_of("tessr mint")
    path = source / "tessr/manual/examples" / entry.file
    text = path.read_text("utf-8")
    title = entry.examples[0].title
    write_lf(path, text.replace(f"## 2. {title}\n", "## 2. A title changed in the copy\n", 1))
    env = {"PYTHONPATH": str(source)}
    code, out, _ = tessr(world, tmp_path, "mint", "-h", env=env)
    assert code == 0 and "  # A title changed in the copy\n" in out and f"  # {title}\n" not in out, out
    assert tessr(world, tmp_path, "--version", env=env)[1] != tessr(world, tmp_path, "--version")[1]


NEWCOMER = ("stamp", "coordinate", "digest", "ledger head", "epoch", "floor", "reset witness", "durable", "bound",
            "pending", "unbound", "followed", "relinked", "removed", "released", "retired", "withdrawn", "draft",
            "drafting", "unfinished", "grandfathered", "debt", "folder outcome", "label", "shape", "door", "global registry",
            "check arm", "land", "default branch", "outside-policy", "coverage", "E-CITE-IDENTITY", "E-CITE-HISTORY")
"""AC-407's words, typed as `tessr` prints them."""


@pytest.mark.parametrize("word", NEWCOMER)
def test_ac407_each_word_a_newcomer_met_is_explained(world: World, tmp_path: Path, word: str):
    code, out, err = tessr(world, tmp_path, "explain", word)
    assert (code, err) == (0, "") and len(out.splitlines()) >= 2, (word, out, err)


@pytest.mark.parametrize("word, name", [("epoch", "Registry epoch"), ("released", "Released number"),
                                        ("floor", "Reset floor"), ("shape", "Entry shape")])
def test_ac407_a_word_one_name_holds_prints_that_names_entry(world: World, tmp_path: Path, word: str, name: str):
    assert tessr(world, tmp_path, "explain", word) == tessr(world, tmp_path, "explain", name)


REVIEWS = """\
schema = 15

[project]
name = "labels"

[registries.review]
prefix = "REV"
title = "Reviews"
counter_start = 1

[registries.review.storage]
kind = "directory"
path = "docs/reviews"
"""


def test_ac407_the_meanings_hold_the_labels_the_product_prints(world: World, tmp_path: Path):
    """The labels are read from what the commands print, never listed here: each witness line of a reset's plan opens
    with its own, and `tessr check` names the arms it ran."""
    repo = local_repo_with(world, {}, REVIEWS, "labels")
    assert world.tessr(repo, "mint", "review", "One").code == 0
    world.commit_all(repo, "one review")
    planned = world.tessr(repo, "ledger", "reset", "review", "--floor", "3", "--plan")
    assert planned.code == 0, planned.err
    witnesses = re.findall(r"^\s*([A-Z][0-9]+) ", planned.out, re.M)
    arms = world.tessr(repo, "check", "--json").json()["arms_run"]
    assert len(witnesses) > 1 and len(arms) > 1, (planned.out, arms)
    for word, labels in (("reset witness", witnesses), ("check arm", arms)):
        meaning = tessr(world, tmp_path, "explain", word)[1]
        assert [label for label in labels if not re.search(rf"\b{label}\b", meaning)] == [], (word, meaning)


def test_ac407_withdrawn_prints_the_entry_of_retired_and_superseded_leads_to_it(world: World, tmp_path: Path):
    printed = tessr(world, tmp_path, "explain", "withdrawn")
    assert printed[0] == 0 and printed == tessr(world, tmp_path, "explain", "Retired"), printed
    code, out, err = tessr(world, tmp_path, "explain", "superseded")
    assert (code, out) == (1, "") and "error[E-EXPLAIN-UNKNOWN]" in err, err
    assert "  did you mean: tessr explain Retired" in err.splitlines(), err


def test_ac404_stamp_is_explained_by_any_of_its_names_with_its_users_by_an_independent_scan(world: World,
                                                                                         tmp_path: Path):
    printed = tessr(world, tmp_path, "explain", "stamp")
    assert printed == tessr(world, tmp_path, "explain", "STAMP") == tessr(world, tmp_path, "explain",
                                                                            "Coordinate stamp")
    lines = printed[1].splitlines()
    assert lines[0] == "Coordinate stamp (also: Stamp)", lines
    used = " ".join(line.strip() for line in lines if line.startswith(("used by:", "  ")))
    found = []
    for title, parser in pages():
        texts = [parser.painted_help(UNPAINTED).split("\nexamples:\n")[0]]
        texts += ["\n".join([*example.stdout, *example.stderr]) for example in entry_of(title).examples]
        if any("stamp" in re.findall(r"[a-z0-9]+", text.lower()) for text in texts):
            found.append(title)
    assert used == "used by: " + ", ".join(found), (used, found)


def test_ac406_form_is_refused_naming_its_three_names(world: World, tmp_path: Path):
    code, out, err = tessr(world, tmp_path, "explain", "form")
    assert (code, out) == (1, "") and "error[E-EXPLAIN-UNKNOWN]" in err, err
    for name in ("Document form", "Registry form", "Row form"):
        assert f'  did you mean: tessr explain "{name}"' in err.splitlines(), err


def test_ac406_explain_alone_lists_every_primary_name_then_every_code(world: World, tmp_path: Path):
    code, out, err = tessr(world, tmp_path, "explain")
    lines = out.splitlines()
    names = [word.name for word in shipped_words()]
    held = [f"{case.id} {case.title}" for case in cases()]
    assert code == 0 and err == "" and sorted(lines[:len(names)]) == sorted(names) \
        and lines[len(names):] == [*sorted(CATALOG), *held], (err, out)


def shown_texts() -> list[tuple[str, str]]:
    """Every text AC-408 and AC-409 scan: each help page, and each `console` and `stderr` block of each entry."""
    found = [(title, parser.painted_help(UNPAINTED)) for title, parser in pages()]
    for entry in entries():
        found += [(f"{entry.file}: {example.title}", "\n".join([example.command, *example.stdout, *example.stderr]))
                  for example in entry.examples]
    return found


PLANTED_NAME = "Planted-name"
"""A declared name the shipped words file lacks, added to the lexicon's names by the test itself, so the plant proves the
scan whatever names the lexicon holds (the public half's cut leaves some out, ADR-33.2.10)."""


def unshipped_names(texts: list[tuple[str, str]], shipped: set[str], every: set[str]) -> list[str]:
    found = []
    for where, text in texts:
        for name in sorted(every - shipped):
            if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text):
                found.append(f"{where}: {name}")
    return found


@pytest.mark.reads_repository
def test_ac408_every_declared_name_a_help_or_an_output_writes_is_a_shipped_word():
    shipped = {name for word in shipped_words() for name in word.names}
    every = shipped | {name for word in read_words(LEXICON.read_text("utf-8")) for name in word.names}
    texts = shown_texts()
    assert unshipped_names(texts, shipped, every) == []
    planted = [*texts, ("tessr mint", f"a help that writes {PLANTED_NAME}")]
    assert unshipped_names(planted, shipped, every | {PLANTED_NAME}) == [f"tessr mint: {PLANTED_NAME}"]


def test_ac409_no_help_output_or_code_meaning_writes_an_address_of_tesseras_own_documents():
    found = [f"{where}: {match.group(0)}" for where, text in shown_texts() for match in FOREIGN.finditer(text)]
    found += [f"{code}: {match.group(0)}" for code, known in CATALOG.items() for match in FOREIGN.finditer(known.meaning)]
    assert found == []


def test_ac409_no_file_of_the_manual_holds_an_id_of_a_registry_that_does_not_ship():
    """Code included. The scan is proven first on an id in a code span."""
    def held(text: str) -> list[str]:
        return [match.group(0) for match in UNSHIPPED.finditer(text)]

    assert held(f"See `{'ADR'}-12` and EX-3.") == ["ADR-1"]
    files = sorted(path for path in (SRC / "tessr/manual").rglob("*") if path.is_file())
    assert files and [f"{path.name}: {found}" for path in files for found in held(path.read_text("utf-8"))] == []


@pytest.mark.parametrize("name", ["mcp", "lsp"])
def test_ac409_the_door_helps_end_with_their_see_line_and_name_no_chapter(name):
    text = dict(pages())[f"tessr system {name}"].painted_help(UNPAINTED)
    assert text.split("\n")[-2].startswith("see: ") and "UG-" not in text and "chapter" not in text, text


def test_the_manual_holds_no_file_but_the_words_the_entries_and_the_cases():
    held = sorted(path.relative_to(SRC / "tessr/manual").as_posix() for path in (SRC / "tessr/manual").rglob("*")
                  if path.is_file())
    shipped = ["words.md", *(f"examples/{path.name}" for path in EXAMPLES.glob("*.md")),
               *(f"cases/{path.name}" for path in CASES.glob("UC-*.md"))]
    assert held == sorted(shipped), held
