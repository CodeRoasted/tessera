"""What detection and `tessr setup declare` read of a folder's names (ADR-draft-77aa66-1.2.7): the text the names share
is a template it proposes, and a folder numbered in a format no Registry of the build holds is refused, in words that
name every format held."""

from __future__ import annotations

import re

import pytest

from support.firstminute import CONFIG, README, clone_of, named, shown

LETTERS = "abcdefghijklmnopqrstuvwxyz"
SHARED = {
    "rules": ("SA", [*(f"SA{n}.md" for n in range(1000, 1020)), "README.md"], "SA{n}.md", 20),
    "best-practices": ("BEST", [f"MASTG-BEST-{n:04}.md" for n in range(1, 13)], "MASTG-BEST-{n:04}.md", 12),
    "titled": ("SA", [f"SA{n}-{x}.md" for n, x in enumerate(LETTERS[:12], 1000)], "SA{n}-{title}.md", 12),
    "of the twelve": ("ADR", [f"{n:04}-{x}.md" for n, x in enumerate(LETTERS[:12], 1)], "{n:04}-{title}.md", 12),
}


@pytest.mark.parametrize("folder", SHARED)
def test_the_text_the_names_share_is_proposed_and_every_name_is_numbered_by_it(world, folder):
    # refs: AC-draft-77aa66-10
    """The last case is green before the build, and stays so: one of the twelve templates that numbers a folder in full
    is kept."""
    prefix, names, template, count = SHARED[folder]
    repo = clone_of(world, {**README, **named(f"t/{name}" for name in names)})
    planned = world.tessr(repo, "setup", "declare", "t", "--prefix", prefix, "--plan")
    assert planned.code == 0, shown(planned)
    lines = [line.lstrip("+").strip() for line in planned.out.splitlines()]
    assert f'file_name = "{template}"' in lines, shown(planned)
    assert any(line.startswith(f"{count} numbered") for line in lines), shown(planned)


NINE = {f"notes/n-{n:04}.txt": "A note\n" for n in range(1, 10)}
ORG = {f"jep/{n}/README.org": "A proposal\n" for n in range(1, 10)}


@pytest.mark.parametrize("plan", [(), ("--plan",)], ids=["written", "planned"])
@pytest.mark.parametrize(("folder", "files", "form", "first"), [("notes", NINE, ".txt", "n-0001.txt"),
                                                                ("jep", ORG, ".org", None)])
def test_a_folder_numbered_in_a_format_not_held_is_refused_and_writes_nothing(world, folder, files, form, first, plan):
    # refs: AC-draft-77aa66-10
    repo = clone_of(world, {**README, **files})
    refused = world.tessr(repo, "setup", "declare", folder, "--prefix", "NOTE", *plan)
    assert refused.code == 1 and not (repo / CONFIG).exists(), shown(refused)
    line, following = refused.err.splitlines()[:2]
    said = re.fullmatch(rf"tessr: error\[E-DECLARE-FORMAT\]: {folder}: the folder's numbered files are in a format tessr "
                        rf"does not read as documents; expected numbered files ending in (.+), found 9 ending in "
                        rf"{re.escape(form)} \((.+) …\)\.?", line)
    assert said and ".md" in said[1] and (first is None or said[2] == first), shown(refused)
    assert following.strip() == (f"next: if they are the documents to number, give them a name ending in {said[1]}; if "
                                 "not, name the folder that holds them: tessr setup declare <folder> --prefix <PREFIX>"), \
        shown(refused)


def test_a_document_that_can_be_numbered_decides_and_a_readme_does_not(world):
    # refs: AC-draft-77aa66-10
    readme = clone_of(world, {**README, **NINE, "notes/README.md": "# Notes\n"}, "readme")
    refused = world.tessr(readme, "setup", "declare", "notes", "--prefix", "NOTE")
    assert refused.code == 1 and "error[E-DECLARE-FORMAT]: notes:" in refused.err, shown(refused)
    beside = clone_of(world, {**README, **NINE, "notes/overview.md": "# Overview\n"}, "beside")
    done = world.tessr(beside, "setup", "declare", "notes", "--prefix", "NOTE")
    assert done.code == 0 and (beside / CONFIG).is_file(), shown(done)


@pytest.mark.parametrize("others", [
    {f"notes/diagram-{n}.png": "x" for n in range(1, 10)} | {"notes/a.md": "# A\n", "notes/b.md": "# B\n"},
    {"notes/n-0001.txt": "One\n"}, {f"notes/{x}.txt": "A note\n" for x in LETTERS[:9]}],
    ids=["images", "one numbered file", "no number"])
def test_what_is_no_folder_of_another_format_is_declared(world, others):
    # refs: AC-draft-77aa66-10
    """Green before the build, and to stay so: images beside documents, one numbered file where two are needed, and
    files that state no number."""
    done = world.tessr(clone_of(world, {**README, **others}), "setup", "declare", "notes", "--prefix", "NOTE")
    assert done.code == 0, shown(done)


@pytest.mark.parametrize("form", [".rst", ".adoc"])
def test_a_format_is_refused_exactly_while_the_build_does_not_hold_it(world, form):
    # refs: AC-draft-77aa66-10
    """The formats held are read from the refusal of a format no build holds, `.txt`, so the test follows the build."""
    texts = world.tessr(clone_of(world, {**README, **NINE}, "texts"), "setup", "declare", "notes", "--prefix", "NOTE")
    assert "error[E-DECLARE-FORMAT]" in texts.err, shown(texts)
    held = form in texts.err.partition("; expected ")[2].partition(", found ")[0]
    repo = clone_of(world, {**README, **{f"notes/n-{n:04}{form}": "A note\n" for n in range(1, 10)}})
    done = world.tessr(repo, "setup", "declare", "notes", "--prefix", "NOTE")
    assert ("error[E-DECLARE-FORMAT]" in done.err) == (not held) and (done.code == 0) == held, shown(done)
