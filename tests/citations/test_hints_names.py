"""The prompt hint's name class and its labelled line (ADR-22.2, ADR-23.2.1, UG-6.3, RUL-152): AC-201's clauses on the
longest name and the path rule, and AC-202's clauses on the notice, each on the fixture both name: a Global registry
binding `Tasks`, `Registry`, `Global registry` and `Ledger`, beside `DOC-14` titled "The LSP door and editors", `DOC-15`
titled `a` and twenty `é`, `DR-5` titled "Wire format" and no `DR-50`, and `DEC-1`, `DEC-2` and `DEC-3`, the first two
titled with 40 bytes, the third "Short"; and on a copy of it whose Global registry also binds `Archive`, its Entry
retired. Every prefix of the fixture (`DEC`, `DOC`, `DR`, `GLOBAL`) is one this repository does not declare: this file
is in the repository's own citation tree, where a declared prefix would cite one of its entries, or one it never
allocated.

The notice shows a match only with its label, counts every match of the note as `<N> relevant`, and counts those it
leaves out as ` (+<k> more)`, measured with the notice within its 96 bytes; the near-miss groups are counted first and
never cut. Every clause runs the CLI. A name item is read from `tessr system hint - --json` (its class and span); a notice
from the hook's `systemMessage`, compared whole to a golden written from the criterion, its length in bytes asserted
where the criterion states it, and read beside the hook's note so that every notice the file prints is also held to
the bound: never longer than the note."""

from __future__ import annotations

from pathlib import Path

from support.hint import hook_answer
from support.names import NAMES_HEADER, names_configuration
from support.world import World, write_lf
from tessr.foundation import notes

REGISTRIES = """\
schema = 14

[project]
name = "hint-names"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.doc]
prefix = "DOC"
title = "Guide chapters"
counter_start = 14

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[registries.dr]
prefix = "DR"
title = "Design records"
counter_start = 5

[registries.dr.storage]
kind = "directory"
path = "docs/dr"
"""
FORTY = ("Quarterly orchard harvest for red apples", "Seasonal granite quarry for grey cobbles")
MULTIBYTE = "a" + "é" * 20
"""41 bytes of UTF-8 whose 32nd byte is the second byte of an `é`: cut at 32 bytes, the label keeps 31."""
MINTS: tuple[tuple[str, str], ...] = (
    ("dec", FORTY[0]), ("dec", FORTY[1]), ("dec", "Short"), ("doc", "The LSP door and editors"), ("doc", MULTIBYTE),
    ("dr", "Wire format"), ("global", "Tasks"), ("global", "Registry"), ("global", "Global registry"),
    ("global", "Ledger"))
T11 = ("I'm leaving the desk for now, so once the next version of DOC-14 land, you can still do minor tasks to fix if "
       "any")


def _built(world: World, name: str) -> Path:
    repo = world.repo(name)
    names_configuration(world, repo, registries=REGISTRIES)
    (repo / "docs").mkdir()
    write_lf(repo / "docs/names.md", NAMES_HEADER)
    world.commit_all(repo, "the hint names fixture's configuration")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    for registry, title in MINTS:
        minted = world.tessr(repo, "mint", registry, title, "--json")
        assert minted.code == 0, f"mint {registry} {title!r}: {minted.out}{minted.err}"
    world.commit_all(repo, "DEC-1 to DEC-3, DOC-14, DOC-15, DR-5 and the four names")
    return repo


def fixture(world: World) -> tuple[Path, dict[str, str]]:
    """A copy of the fixture, and the Address of each of its four names, read from `tessr brief <name>`."""
    repo = world.from_template("repo", "hint-names-fixture", _built)
    addresses = {}
    for name in ("Tasks", "Registry", "Global registry", "Ledger"):
        answer = world.tessr(repo, "brief", name, "--json")
        assert answer.code == 0, answer.out + answer.err
        addresses[name] = answer.json()["resolved"]["address"]
    assert all(address.startswith("GLOBAL-") for address in addresses.values()), addresses
    assert len(set(addresses.values())) == 4, addresses
    return repo, addresses



def _archived(world: World, name: str) -> Path:
    """The fixture, then `Archive` bound in its Global registry and committed, and its Entry retired."""
    repo = _built(world, name)
    minted = world.tessr(repo, "mint", "global", "Archive", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "the name Archive")
    archive = world.tessr(repo, "brief", "Archive", "--json")
    assert archive.code == 0, archive.out + archive.err
    retired = world.tessr(repo, "retire", "--now", archive.json()["resolved"]["address"], "--force", "--json")
    assert retired.code == 0 and retired.json()["state"] == "retired", retired.out + retired.err
    return repo


def archived(world: World) -> tuple[Path, str]:
    """A copy of the fixture whose Global registry binds `Archive`, its Entry retired, and that Entry's Address."""
    repo = world.from_template("repo", "hint-names-archived-fixture", _archived)
    answer = world.tessr(repo, "brief", "Archive", "--json")
    assert answer.code == 0, answer.out + answer.err
    address = answer.json()["resolved"]["address"]
    assert address.startswith("GLOBAL-"), address
    return repo, address

def items(world: World, repo: Path, prompt: str) -> list[tuple[str, str, str]]:
    """Each item of `tessr system hint - --json`: its Address, its class and its span."""
    result = world.tessr(repo, "system", "hint", "-", "--json", stdin=prompt.encode("utf-8"))
    assert result.code == 0 and result.err == "", f"tessr system hint {prompt!r}: exit {result.code}\n{result.out}{result.err}"
    return [(item["address"], item["class"], item["span"]) for item in result.json()["items"]]


def notice(world: World, repo: Path, prompt: str) -> str:
    """The hook's `systemMessage` for `prompt` (`support.hint.hook_answer`: the engine started, the deadline lifted),
    once it is shown one line, never longer than the hook's note."""
    printed = hook_answer(world, repo, prompt)
    line, note = printed["systemMessage"], printed["hookSpecificOutput"]["additionalContext"]
    assert "\n" not in line, line
    assert len(line.encode("utf-8")) <= len(note.encode("utf-8")), f"the notice is longer than the note:\n{line}\n{note}"
    return line


def suggested(world: World, repo: Path, argument: str) -> list[str]:
    """The addresses "did you mean" offers for `tessr brief <argument>` (AC-293)."""
    result = world.tessr(repo, "brief", argument, "--json")
    assert result.code == 1, f"tessr brief {argument}: exit {result.code}, expected a refusal\n{result.out}"
    return [item["address"] for item in result.error().get("suggestions", [])]


# -- AC-201 ---------------------------------------------------------------------------------------------------------

def test_ac201_a_name_matches_in_any_case_its_span_as_written(world):
    repo, address = fixture(world)
    for written in ("tasks", "TASKS", "Tasks"):
        assert items(world, repo, f"the {written} today") == [(address["Tasks"], "name", written)], written


def test_ac201_the_longest_name_wins(world):
    repo, address = fixture(world)
    assert items(world, repo, "is the global registry declared?") == [
        (address["Global registry"], "name", "global registry")], "a name inside a longer one matched"
    assert items(world, repo, "a registry beside the global registry") == [
        (address["Global registry"], "name", "global registry"), (address["Registry"], "name", "registry")]
    assert items(world, repo, "a Registry beside the global registry") == [
        (address["Global registry"], "name", "global registry"), (address["Registry"], "name", "Registry")], \
        "the item of Registry does not span the first registry"


def test_ac201_a_name_next_to_a_path_character_names_nothing(world):
    repo, address = fixture(world)
    for prompt in ("minor tasks/stuff to fix", "open docs/tasks.md", "see tasks\\old", "read tasks.md"):
        assert items(world, repo, prompt) == [], prompt
    assert items(world, repo, "list the tasks.") == [(address["Tasks"], "name", "tasks")], \
        "a name ending a sentence was read as a file name"
    for prompt in ("under docs/tasks", "under old\\tasks"):
        assert items(world, repo, prompt) == [], f"{prompt}: a separator before the name alone does not refuse it"


def test_ac201_a_background_task_s_output_path_names_nothing(world):
    repo, _ = fixture(world)
    assert items(world, repo, "/tmp/x/tasks/b0tipj4fx.output") == []


# -- AC-202 ---------------------------------------------------------------------------------------------------------

def test_ac202_the_t11_prompt_labels_the_address_and_the_name(world):
    repo, _ = fixture(world)
    assert notice(world, repo, T11) == 'tessr: 2 relevant: DOC-14 "The LSP door and editors"; "tasks"'
    assert notice(world, repo, T11.replace("minor tasks to fix", "minor tasks/stuff to fix")) == \
        'tessr: 1 relevant: DOC-14 "The LSP door and editors"'


def test_ac202_a_near_miss_beside_a_name(world):
    repo, _ = fixture(world)
    near = suggested(world, repo, "DR-50")
    assert near, "the fixture offers no suggestion for DR-50"
    expected = f'tessr: 1 relevant: "ledger"; did you mean {", ".join(near)} (for "DR-50")'
    assert notice(world, repo, "what does DR-50 say about the ledger?") == expected


def test_ac202_a_longest_name_is_one_labelled_item(world):
    repo, _ = fixture(world)
    assert notice(world, repo, "is the global registry declared?") == 'tessr: 1 relevant: "global registry"'


def test_ac202_a_near_miss_group_is_counted_before_the_matches(world):
    """`DEC-1` with its label fits in 72 bytes without the group, and takes the notice to 105 bytes with it."""
    repo, _ = fixture(world)
    near = suggested(world, repo, "DR-50")
    assert near, "the fixture offers no suggestion for DR-50"
    group = f'did you mean {", ".join(near)} (for "DR-50")'
    line = notice(world, repo, "what does DR-50 say about DEC-1 and the ledger?")
    assert line == f'tessr: 2 relevant: "ledger" (+1 more); {group}', line
    assert len('tessr: 2 relevant: "ledger"; DEC-1 "Quarterly orchard harvest for re…"'.encode("utf-8")) == 72
    assert len(f'tessr: 2 relevant: "ledger"; DEC-1 "Quarterly orchard harvest for re…"; {group}'.encode("utf-8")) \
        == 105, group


def test_ac202_a_match_left_out_does_not_stop_a_later_one(world):
    repo, _ = fixture(world)
    assert [len(title.encode("utf-8")) for title in FORTY] == [40, 40]
    line = notice(world, repo, "DEC-1 DEC-2 DEC-3 and the tasks in the ledger")
    assert line == 'tessr: 5 relevant: DEC-1 "Quarterly orchard harvest for re…"; "tasks"; "ledger" (+2 more)', line
    assert len(line.encode("utf-8")) == 91, line
    with_dec2 = ('tessr: 5 relevant: DEC-1 "Quarterly orchard harvest for re…"; DEC-2 "Quarterly orchard harvest for '
                 're…"; "tasks"; "ledger" (+1 more)')
    with_dec3 = 'tessr: 5 relevant: DEC-1 "Quarterly orchard harvest for re…"; DEC-3 "Short"; "tasks"; "ledger" (+1 more)'
    assert (len(with_dec2.encode("utf-8")), len(with_dec3.encode("utf-8"))) == (136, 106)


def test_ac202_a_label_is_cut_at_32_bytes_on_a_code_point_boundary(world):
    repo, _ = fixture(world)
    assert MULTIBYTE.encode("utf-8")[31:33] == "é".encode("utf-8"), "byte 32 does not split a code point"
    line = notice(world, repo, "read DOC-15")
    label = "a" + "é" * 15
    assert len(label.encode("utf-8")) == 31
    assert line == f'tessr: 1 relevant: DOC-15 "{label}{notes.ELLIPSIS}"', line


def test_ac202_matches_are_tried_names_then_titles_then_addresses(world):
    """Each pair of classes competes for the room left: the earlier class takes it, and a match of the later one is
    left out, counted."""
    repo, _ = fixture(world)
    line = notice(world, repo, "the tasks of the global registry, and the LSP door and editors")
    assert line == 'tessr: 3 relevant: "global registry"; "tasks"; DOC-14 "The LSP door and editors"', line
    assert len(line.encode("utf-8")) == 80, line
    line = notice(world, repo, "DEC-1, the tasks, and the LSP door and editors")
    assert line == 'tessr: 3 relevant: "tasks"; DOC-14 "The LSP door and editors" (+1 more)', line
    assert len(line.encode("utf-8")) == 71, line
    assert len('tessr: 3 relevant: "tasks"; DOC-14 "The LSP door and editors"; DEC-1 "Quarterly orchard harvest for '
               're…"'.encode("utf-8")) == 106


def test_ac202_a_match_that_brings_the_notice_to_96_bytes_is_shown_and_one_to_97_is_not(world):
    """The notice is measured whole, its ` (+<k> more)` included: showing the last match removes the count, and a
    notice that keeps one is measured with it."""
    repo, _ = fixture(world)
    alone = notice(world, repo, "DEC-1 DEC-3 and the global registry")
    assert alone == 'tessr: 3 relevant: DEC-1 "Quarterly orchard harvest for re…"; DEC-3 "Short"; "global registry"', \
        alone
    assert len(alone.encode("utf-8")) == 96, alone
    counted = notice(world, repo, "DEC-1 DEC-3, the global registry and the LSP door and editors")
    assert counted == ('tessr: 4 relevant: DEC-3 "Short"; "global registry"; DOC-14 "The LSP door and editors" '
                       "(+1 more)"), counted
    assert len(counted.encode("utf-8")) == 96, counted
    left = notice(world, repo, "DEC-1 DR-5 DEC-3 and the LSP door and editors")
    assert left == 'tessr: 4 relevant: DR-5 "Wire format"; DOC-14 "The LSP door and editors" (+2 more)', left
    assert len(left.encode("utf-8")) == 82, left
    with_dec3 = 'tessr: 4 relevant: DR-5 "Wire format"; DEC-3 "Short"; DOC-14 "The LSP door and editors" (+1 more)'
    assert len(with_dec3.encode("utf-8")) == 97, "the case no longer sits on the 97-byte edge it proves"


def test_ac202_a_retired_global_entry_is_counted_and_never_shown(world):
    repo, archive = archived(world)
    assert notice(world, repo, f"what was {archive}?") == "tessr: 1 relevant"
    near = suggested(world, repo, "DR-50")
    assert near, "the fixture offers no suggestion for DR-50"
    assert notice(world, repo, f"{archive} and DR-50") == \
        f'tessr: 1 relevant; did you mean {", ".join(near)} (for "DR-50")'


def test_ac202_a_retired_global_entry_s_note_line_names_it_by_its_primary_name(world):
    repo, archive = archived(world)
    result = world.tessr(repo, "system", "hint", f"what was {archive}?")
    assert result.code == 0 and result.err == "", result.out + result.err
    assert result.out == f'{notes.HEADER}\n- "Archive" (retired)\n', result.out
    assert notice(world, repo, f"what was {archive}?") == "tessr: 1 relevant"


def test_ac202_a_retired_entry_of_another_registry_keeps_its_title_as_its_label(world):
    repo, _ = archived(world)
    retired = world.tessr(repo, "retire", "--now", "DEC-3", "--force", "--json")
    assert retired.code == 0 and retired.json()["state"] == "retired", retired.out + retired.err
    assert notice(world, repo, "what was DEC-3?") == 'tessr: 1 relevant: DEC-3 "Short"'
