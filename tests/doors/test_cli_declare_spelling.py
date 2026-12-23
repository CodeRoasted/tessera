"""AC-516, AC-526, AC-527 and AC-546 (ADR-4.2, ADR-26.2.26.2; RUL-203.8, RUL-210.9): `tessr setup declare` and `tessr
init` propose the width, the separator and the space from the tokens the tree holds, and print what they counted.

Placement: the draft of a clone of a scratch remote that holds no configuration. A fixture's prefix is spelled from `P`
(`support.ids`), `@` standing for it in a text. Determinism: every file and number is fixed."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from support.ids import CONFIG, P, citers, written
from support.view import ok

KEYS = ("id_width", "id_separator", "cite_separator")


def spelled(text: str) -> str:
    return text.replace("@", P)


def undeclared(world, files: dict[str, str]) -> Path:
    """A clone of a remote whose main holds `files` and no configuration."""
    remote, seed = world.bare(), world.repo("seed")
    written(world, seed, {spelled(rel): spelled(text) for rel, text in files.items()})
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, "clone")


def declare(world, repo: Path, folder: str, prefix: str) -> tuple[dict, list[str]]:
    """What `tessr setup declare` writes of the three keys and `cite_policy`, and its lines on how ids are written."""
    said = ok(world.tessr(repo, "setup", "declare", folder, "--prefix", prefix), "declare").out
    table, = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"].values()
    return {key: table[key] for key in (*KEYS, "cite_policy") if key in table}, [line.strip() for line in said.splitlines()]


def beginning(lines: list[str], start: str) -> list[str]:
    return [line for line in lines if line.startswith(start)]


def adopted(world, repo: Path) -> None:
    """The declaration landed on main, then `tessr init`, which adopts the folder."""
    world.commit_all(repo, "Declare")
    world.git(repo, "push", "-q", "origin", "main")
    ok(world.tessr(repo, "init"), "init")


def proposals(*tokens: str) -> dict[str, str]:
    files = {f"proposals/{n:04}-p{n}.md": f"# P{n}\n" for n in range(1, 6)}
    return {**files, "docs/notes.md": "# Notes\n\n" + "\n\n".join(tokens) + "\n"}


def test_ac516_a_width_is_proposed_when_more_tokens_have_it_than_none(world):
    keys, lines = declare(world, undeclared(world, proposals("SE-0001", "SE-0002", "SE-0003", "SE-4")), "proposals", "SE")
    assert keys == {"id_width": 4}, keys
    line, = beginning(lines, "ids: written at 4 digits, as SE-")
    assert "3 of 4 tokens of SE" in line, line


def test_ac516_a_width_most_tokens_do_not_have_is_not_proposed(world):
    keys, lines = declare(world, undeclared(world, proposals("SE-0001", "SE-2", "SE-3", "SE-4")), "proposals", "SE")
    assert (keys, beginning(lines, "ids: written at")) == ({}, []), lines
    keys, _ = declare(world, undeclared_again(world, proposals("SE-0001", "SE-0002")), "proposals", "SE")
    assert keys == {"id_width": 4}, "the neighbour that is proposed"


def undeclared_again(world, files: dict[str, str]) -> Path:
    """A second tree of the same world, in a repository of its own."""
    seed, remote = world.repo("seed-2"), world.bare("remote-2.git")
    written(world, seed, files)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, "clone-2")


def codes(*tokens: str) -> dict[str, str]:
    """Five errors, their files named by their number: no template of a draft reads a name such as `E0277.md`."""
    files = {f"errors/{n:04}-e{n}.md": f"# Error {n}\n" for n in (1, 2, 3, 277, 282)}
    return {**files, "docs/notes.md": "# Notes\n\n" + "\n\n".join(tokens) + "\n"}


def test_ac526_the_empty_separator_is_proposed_by_the_majority_with_the_width_of_that_form(world):
    repo = undeclared(world, codes("E0001", "E0002", "E0003", "E0277", "E0282", "E-1"))
    keys, lines = declare(world, repo, "errors", "E")
    assert keys == {"id_width": 4, "id_separator": ""}, keys
    line, = beginning(lines, "ids: written without a separator, as E")
    assert "5 of 6 tokens of E" in line, line


def test_ac526_one_token_without_a_separator_among_dashed_ones_proposes_nothing(world):
    keys, lines = declare(world, undeclared(world, codes("E0001", "E-1", "E-2", "E-3", "E-277", "E-282")), "errors", "E")
    assert (keys, beginning(lines, "ids: written without")) == ({}, []), lines
    repo = undeclared_again(world, codes("E0001", "E0002"))
    assert declare(world, repo, "errors", "E")[0].get("id_separator") == "", "the neighbour that is proposed"


def test_ac527_both_spellings_never_propose_either(world):
    files = {f"notes/NOTE-{n:03}-n{n}.md": f"# N{n}\n" for n in range(1, 5)}
    text = "NOTE1\n\nNOTE2\n\nNOTE3\n\nNOTE-1\n\nNOTE-2\n"
    keys, _ = declare(world, undeclared(world, {**files, "docs/n.md": text}), "notes", "NOTE")
    assert keys == {"id_separator": ""}, keys


RECORDS = {f"docs/decisions/{n:04}-{slug}.md": f"# Record {slug}\n" for n, slug in enumerate("abcde", start=1)}
CITING = ("@ 1", "@ 2", "@ 3", "[@ 4](decisions/0004-d.md)", "@ 2", "@-0005")


def cited(*lines: str) -> dict[str, str]:
    return {**RECORDS, "docs/notes.md": "# Notes\n\n" + "\n\n".join(lines) + "\n"}


SPACED = f"ids: also cited with a space, as {P} "


def counted(lines: list[str], *quantities: str) -> None:
    """One line names each of `quantities`, and writes no id as proposed."""
    found = [line for line in lines if all(re.search(rf"(?<!\d){quantity}\b", line) for quantity in quantities)]
    assert len(found) == 1 and not beginning(lines, SPACED), lines


def test_ac546_three_numbers_each_an_entry_propose_the_space_and_each_token_then_cites(world):
    repo = undeclared(world, cited(*CITING))
    keys, lines = declare(world, repo, "docs/decisions", P)
    assert keys == {"id_width": 4, "cite_separator": "space"}, keys
    line, = beginning(lines, SPACED)
    assert re.search(r"\b5 tokens\b.*\b4 numbers\b", line), line
    adopted(world, repo)
    ok(world.tessr(repo, "check"), "check")
    assert [citers(world, repo, f"{P}-{n}") for n in (1, 2, 4)] == [
        {f"{P}-0001": [("docs/notes.md", 3)]}, {f"{P}-0002": [("docs/notes.md", 5), ("docs/notes.md", 11)]},
        {f"{P}-0004": [("docs/notes.md", 9)]}]


def test_ac546_one_token_of_no_entry_holds_the_key_and_the_line_counts_it(world):
    """As slips' one placeholder `SLIP 9999` holds back its 43 right citations."""
    repo = undeclared(world, cited(*CITING, "@ 9"))
    keys, lines = declare(world, repo, "docs/decisions", P)
    assert keys == {"id_width": 4}, keys
    counted(lines, "6 tokens", "5 numbers", "1 number")
    adopted(world, repo)
    checked = ok(world.tessr(repo, "check", "--json"), "check").json()
    assert checked["errors"] == [], checked["errors"]


@pytest.mark.parametrize("lines, quantities", [(("@ 1", "@ 2", "@-0005"), ("2 tokens", "2 numbers")),
                                               (("@ 1", "@ 1", "@ 2", "@ 2", "@-0005"), ("4 tokens", "2 numbers"))])
def test_ac546_two_numbers_are_below_the_bar_however_often_written(world, lines, quantities):
    keys, said = declare(world, undeclared(world, cited(*lines)), "docs/decisions", P)
    assert keys == {"id_width": 4}, keys
    counted(said, *quantities)


def test_ac546_no_token_with_a_space_prints_no_line_about_one(world):
    keys, lines = declare(world, undeclared(world, cited("@-0001", "@-0005")), "docs/decisions", P)
    assert (keys, [line for line in lines if "with a space" in line]) == ({"id_width": 4}, []), lines


def test_ac546_a_token_without_a_separator_beside_them_proposes_neither_either_nor_the_empty_one(world):
    keys, _ = declare(world, undeclared(world, cited(*CITING, "@3")), "docs/decisions", P)
    assert keys == {"id_width": 4, "cite_separator": "space"}, keys


def test_ac546_init_proposes_it_beside_a_prefix_the_names_state(world):
    files = {rel.replace("decisions/0", "decisions/@-0"): text for rel, text in cited(*CITING).items()}
    files["docs/notes.md"] = files["docs/notes.md"].replace("decisions/0", "decisions/@-0")
    lines = ok(world.tessr(undeclared(world, files), "init", "--plan"), "init --plan").out.splitlines()
    assert f'prefix = "{P}"' in lines and 'cite_separator = "space"' in lines, lines
    line, = beginning([line.strip() for line in lines], SPACED)
    assert re.search(r"\b5 tokens\b.*\b4 numbers\b", line), line


def test_ac546_beside_a_drafted_strict_the_space_is_counted_and_never_proposed(world):
    files = {rel.replace("decisions/0", "decisions/@-0"): text for rel, text in cited(*CITING).items()}
    files["docs/notes.md"] = files["docs/notes.md"].replace("decisions/0", "decisions/@-0")
    history = {f"docs/history/adr-v1/{n:04}-v{n}.md": f"# @ {n}: Old {n}\n" for n in (1, 2)}
    lines = ok(world.tessr(undeclared(world, {**files, **history}), "init", "--plan"), "init --plan").out.splitlines()
    assert 'cite_policy = "strict"' in lines and not [line for line in lines if line.startswith(KEYS)], lines
    counted([line.strip() for line in lines], r"\d+ tokens", "4 numbers")
