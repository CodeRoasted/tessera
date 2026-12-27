"""Beside the titles of rewritten work: every other text that a stranger may have written and a `next:` could repeat, a
title in another finding, the name of a file, of a branch or a declared one (ADR-26.2.24.14). Each stands
there only where it is plain."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from support.rewritten import REGISTRIES
from support.strangers import escaped, quoted, unprinted
from support.world import World, configured, local_repo_with, run_bounded, strict_policy, write_lf

TITLED = REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')
PLAIN = "It's A & B (C/D), E:F - G_h?"
STRANGE = ['Say "go" \\ now', "One; two", "One\u201d two", "One\x1b[2Jtwo", "A" * 81]
"""Titles that are not plain, one of each kind."""


def errors(world: World, repo: Path, code: str, *argv: str) -> list[dict]:
    """The findings `code` of `check <argv>`, and nothing unprintable in the same command's text."""
    told = run_bounded(["tessr", "check", *argv], cwd=repo, env=world.env, capture_output=True)
    assert not unprinted(told.stdout + told.stderr), told
    return [error for error in world.tessr(repo, "check", *argv, "--json").json()["errors"] if error["code"] == code]


# -- a title -------------------------------------------------------------------------------------------------------------------------

HEADED = REGISTRIES + """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""


def test_a_citation_older_than_the_readable_history_names_its_title_only_where_it_is_plain(world):
    # refs: AC-draft-f3c4e1-1, AC-125, ADR-26.2.24.14
    titles = [PLAIN, *STRANGE]
    repo = world.repo("old")
    for folder in (".tessera", "docs/dec"):
        (repo / folder).mkdir(parents=True)
    write_lf(repo / ".tessera/registries.toml", configured(HEADED, "").replace("schema = 15\n", "schema = 8\n", 1))
    write_lf(repo / "docs/dec/DEC-1.md", "# DEC-1 — Old\n" + "".join(
        f"\n## {number}. {title}\n\nText {number}.\n" for number, title in enumerate(titles, start=1)))
    write_lf(repo / "notes.md", "".join(f"Line {number} is DEC-1.{number}.\n" for number in range(1, len(titles) + 1)))
    world.commit_all(repo, "under a schema this build does not read")
    world.write_config(repo, HEADED, remote="")
    world.commit_all(repo, "the bump")
    for argv in (("setup", "converge"), ("adopt", "docs/dec")):
        assert world.tessr(repo, *argv).code == 0
    found = errors(world, repo, "E-CITE-HISTORY", "--tree", "HEAD")
    assert len(found) == len(titles), found
    for number, (error, title) in enumerate(zip(found, titles), start=1):
        meant = f'"{title}"' if title == PLAIN else f"what DEC-1.{number} holds there"
        assert error["next"] == f"if it meant {meant}: tessr fix confirm DEC-1.{number}; else cite the section it meant"
        assert f"DEC-1.{number} holds {quoted(title)}" in error["message"], error


@pytest.mark.parametrize("title", ["Shard", PLAIN, *STRANGE],
                         ids=["word", "plain", "quotes", "semicolon", "typographic", "escape", "long"])
def test_a_document_that_states_a_pending_id_names_the_title_granted_only_where_it_is_plain(world, title):
    # refs: AC-draft-f3c4e1-1, AC-30, ADR-26.2.24.14
    repo = local_repo_with(world, {"docs/dec/DEC-1-first.md": "# DEC-1 — First\n\nBody.\n"}, TITLED, adopt=("docs/dec",))
    world.git(repo, "switch", "-q", "-c", "work")
    minted = world.tessr(repo, "mint", "dec", title, "--json")
    assert minted.code == 0, minted.out
    (repo / minted.json()["path"]).unlink()
    path = "docs/dec/DEC-2-other.md"
    write_lf(repo / path, "# DEC-2 — Another title\n\nBody.\n")
    world.git(repo, "add", "-A")
    error, = errors(world, repo, "E-ENTRY-UNREGISTERED", "--tree", "staged")
    named = "" if title in STRANGE else f', "{title}"'
    assert error["next"] == (f"if it is DEC-2{named}: tessr relink DEC-2 {path}; if it is a new document: take DEC-2 out of "
                             "its name and its first line, adopt it with this, then change each citation of DEC-2 that means it: "
                             "tessr adopt <its path> --plan")
    recorded = title.replace("\x1b", " ")  # a Ledger holds a title on one line, a space for each control character (ADR-5.2)
    ending = f"; DEC-2 was granted as {quoted(recorded)}"
    assert error["found"].endswith(ending) is (title in STRANGE), error


def test_the_line_below_did_you_mean_holds_the_title_with_its_own_quotes_as_they_are(world):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.8, ADR-26.2.24.14
    """It stands there alone between its quotes, so only what a line cannot show is escaped."""
    titles = [PLAIN, *STRANGE, "One\u00a0two"]
    repo = local_repo_with(world, {f"docs/dec/DEC-{number}.md": f"# DEC-{number} — {title}\n\nBody.\n"
                                   for number, title in enumerate(titles, start=1)},
                           strict_policy(REGISTRIES, "dec"), adopt=("docs/dec",))
    for number, title in enumerate(titles, start=1):
        done = run_bounded(["tessr", "brief", f"DEC-00{number}"], cwd=repo, env=world.env, capture_output=True)
        lines = done.stderr.decode("utf-8").split("\n")
        at = lines.index(f"  did you mean: tessr brief DEC-{number}")
        assert lines[at + 1] == f'{" " * 16}"{escaped(title)}"' and not unprinted(done.stderr), lines


# -- a file's name ---------------------------------------------------------------------------------------------------------------------

NAMES = {"docs/dec/plain.md": "docs/dec/plain.md", "docs/dec/two words.md": '"docs/dec/two words.md"',
         **({f"docs/dec/{'a' * 188}.md": f"docs/dec/{'a' * 188}.md"} if os.name != "nt" else {}),  # past the longest path of Windows
         "docs/dec/it's.md": '"docs/dec/it\'s.md"',
         **dict.fromkeys(("docs/dec/a;b.md", "docs/dec/a''b.md", "docs/dec/a&&b.md", "docs/dec/a\u201db.md",
                          "docs/dec/a\u00a0b.md", "docs/dec/a$b.md"), "the file named above")}
"""Each name with what `put … back` holds in its place."""


def test_an_entry_whose_file_is_gone_names_it_only_where_the_name_is_plain(world):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    repo = local_repo_with(world, {name: f"# Document {number}\n\nBody {number}.\n" for number, name in enumerate(NAMES)},
                           REGISTRIES, adopt=("docs/dec",))
    for name in NAMES:
        (repo / name).unlink()
    world.commit_all(repo, "they are gone")
    found = {error["location"]: error for error in errors(world, repo, "E-ENTRY-UNBOUND", "--tree", "HEAD")}
    assert set(found) == set(NAMES)
    wrong = {name: found[name]["next"] for name, shown in NAMES.items()
             if not found[name]["next"].startswith(f"to restore it: put {shown} back; to bind it to another file: tessr relink ")}
    assert not wrong, wrong


# -- a branch's --------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("branch, shown", [("trunk", "trunk"), ("trunk;x", "the branch named above"),
                                           ("trunk$x", "the branch named above"), ("tr\u201dunk", "the branch named above")],
                         ids=["plain", "semicolon", "dollar", "typographic"])
def test_a_default_branch_is_named_in_a_next_only_where_its_name_is_plain(world, branch, shown):
    # refs: ADR-26.2.24.14
    repo = world.repo("branch")
    world.git(repo, "commit", "-q", "--allow-empty", "-m", "root")
    world.git(repo, "branch", "-m", branch)
    world.git(repo, "switch", "-q", "-c", "work")
    world.write_config(repo, REGISTRIES, remote="")
    path = repo / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace('default_branch = "main"', f'default_branch = "{branch}"'))
    for argv in (("status",), ("check",)):
        done = run_bounded(["tessr", *argv], cwd=repo, env=world.env, capture_output=True)
        text = (done.stdout + b"\n" + done.stderr).decode("utf-8")
        steps = [line for line in text.split("\n") if line.startswith("  next: ")]
        assert len(steps) == 1 and re.search(rf"(that commit|commit of \.tessera) on {shown} \(merge ", steps[0]), (argv, text)


# -- a declared name ---------------------------------------------------------------------------------------------------------------------

GLOBAL = """
[global]
key = "names"
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""


def test_a_declared_name_is_repeated_in_a_next_only_where_it_is_plain(world):
    # refs: ADR-26.2.24.14, ADR-23.2.10
    names = {"Vault": "the name Vault", "Engine room": 'the name "Engine room"', "C+D": "the name above", "Vault&&Key": "the name above"}
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n", "docs/names.md":
                                   "# Names\n\n| Name | Meaning |\n|---|---|\n" + "".join(f"| {name} | a thing |\n" for name in names)},
                           REGISTRIES + GLOBAL)
    write_lf(repo / "notes.md", "".join(f"See WORD-{number}.\n" for number in range(1, len(names) + 1)))
    world.git(repo, "add", "-A")
    found = errors(world, repo, "E-CITE-NAME-NUMBER", "--tree", "staged")
    assert sorted(error["next"] for error in found) == sorted(f"write {named} in its place" for named in names.values()), found


# -- what gives way to words is named above ---------------------------------------------------------------------------------

LABELLED = REGISTRIES + """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{SYNTAX}"
required = true
"""


@pytest.mark.parametrize("syntax, shown", [
    ("{label}. ", '"<label>. "'), ("({label}) ", '"(<label>) "'), ("Partie {label} \u2014 ", None), ("\u00a7{label} \u2014 suite ", None),
    ("{label}: ", None), ("{label}; ", None), ("{label} \u2014 ", None),
], ids=["plain", "between-marks", "a-word", "words", "colon", "semicolon", "dash"])
def test_the_syntax_of_a_label_stands_in_a_next_where_it_is_plain_and_else_above_it(world, syntax, shown):
    # refs: ADR-26.2.24.14, AC-49
    """An honest syntax, with the dash that a French title takes: its reader still has to learn what to write. What stands
    around the label is a text as any other, with a letter or with none."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\n## Two\n\nBody.\n"}, LABELLED.replace("{SYNTAX}", syntax))
    error, = errors(world, repo, "E-FORM-LABEL")
    if shown is not None:
        assert error["next"] == f"write the label as {shown} (number) in this heading", error
    else:
        assert error["next"] == "write the label as the syntax named above (number) in this heading", error
        assert f'"{syntax}"' in f"{error['message']}; {error['found']}", error
