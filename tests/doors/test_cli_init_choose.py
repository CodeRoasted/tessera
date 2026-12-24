"""The third answer of `tessr init`, a folder that can be held and that Enter does not declare (ADR-draft-77aa66-1.2.4):
the folder, then one line for each point it lacks with its count and its bar. The far apart numbers copy a real
project's, given by its issues."""

from __future__ import annotations

import tomllib

import pytest

from support.firstminute import (CONFIG, DOORS_NEXT, NOTHING, README, clone_of, named, session, shown, verdict)
from support.terminal import POSIX_ONLY

SPECS = named(f"docs/specs/{n:04}-x.md" for n in range(1, 7))
FAR = (2775, 2981, 4238, 5185, 8815, 11502, 11970, 12166, 12302, 12416, 12750, 12800, 13073, 15292, 19308, 24543, 32437,
       43651, 60078, 76331)
"""Twenty numbers from 2775 to 76331."""
DESIGN = named(f"design/{n}-x.md" for n in FAR)
RANGE = "20 of the 73557 numbers from 2775 to 76331 are used (half is needed)."
NO_PROOF = ("0 titled with their number, 0 linked by it (3 are needed): nothing shows that these numbers are the "
            "documents' own.")
NO_PREFIX = "no folder name, file name or link gives their prefix."
SEVERAL = {**named(f"keps/sig-a/{n}-x/README.md" for n in range(1, 11)),
           **named(f"keps/sig-b/{n}-y/README.md" for n in range(11, 19))}


def can_hold(folder: str) -> str:
    return f"tessr can hold {folder}, and Enter does not declare it:"


def reasons(asked) -> list[str]:
    """The lines between the first and the offer, without their indent."""
    end = next((at for at, line in enumerate(asked.answer) if line.startswith("Two parts of tessr work here")), None)
    assert end is not None, f"no offer follows the reasons:\n{asked.shown()}"
    return [line.strip() for line in asked.answer[1:end]]


@POSIX_ONLY
def test_a_folder_with_no_proof_and_no_prefix_says_both_and_enter_writes_nothing(world):
    # refs: AC-draft-77aa66-4
    repo = clone_of(world, {**README, **SPECS})
    asked = session(world, repo)
    assert asked.first == can_hold("docs/specs") and reasons(asked) == [NO_PROOF, NO_PREFIX], asked.shown()
    assert asked.questions == [NOTHING], asked.shown()
    assert asked.code == 0 and [line for line in asked.after if line] == ["nothing written", DOORS_NEXT], asked.shown()
    assert not (repo / ".tessera").exists()


@POSIX_ONLY
def test_numbers_far_apart_are_said_to_be_given_elsewhere_and_no_adoption_is_named(world):
    # refs: AC-draft-77aa66-4
    asked = session(world, clone_of(world, {**README, **DESIGN}))
    assert asked.first == can_hold("design"), asked.shown()
    far = [line for line in reasons(asked) if line.startswith(RANGE)]
    assert len(far) == 1 and "tessr mint would give 76332" in far[0], asked.shown()
    assert "tessr adopt" not in asked.text, asked.shown()
    assert asked.code == 0 and "nothing written" in asked.after, asked.shown()


def test_records_at_the_root_far_apart_say_the_same_and_defaults_draft_nothing(world):
    # refs: AC-draft-77aa66-4
    """The shape of a real project: `slip-<n>.md` at the repository root, titled and prefixed, so that the range is the
    one point it lacks."""
    repo = clone_of(world, {**README, **{f"slip-{n}.md": f"# SLIP-{n} : X\n\nText.\n" for n in FAR}})
    said = verdict(world, repo)
    assert (said["answer"], said["fact"]) == ("choose", "range"), said
    assert any(line.strip().startswith(RANGE) and "76332" in line for line in said["lines"]), said
    assert not any("titled with their number" in line or line.strip() == NO_PREFIX for line in said["lines"]), said
    refused = world.tessr(repo, "init", "--defaults")
    assert refused.code == 1 and "error[E-INIT-EMPTY]" in refused.err, shown(refused)
    assert not (repo / ".tessera").exists(), shown(refused)


def test_a_recognised_name_does_not_excuse_numbers_far_apart(world):
    # refs: AC-draft-77aa66-4, AC-draft-77aa66-5
    """Counterexample: the folder's name is known, which gives the prefix and the proof, and 21 beside 102 still leaves
    the range to its owner."""
    repo = clone_of(world, {**README, **named(["docs/adr/0021-a.md", "docs/adr/0102-b.md"])})
    said = verdict(world, repo)
    assert (said["answer"], said["fact"], said["folder"]) == ("choose", "range", "docs/adr"), said
    assert any(line.strip().startswith("2 of the 82 numbers from 21 to 102 are used (half is needed).")
               for line in said["lines"]), said


def test_one_folder_of_several_says_last_how_many_it_leaves(world):
    # refs: AC-draft-77aa66-4
    said = verdict(world, clone_of(world, {**README, **SEVERAL}))
    assert said["answer"] == "choose" and said["lines"][0] == can_hold("keps/sig-a"), said
    end = next(at for at, line in enumerate(said["lines"]) if line.startswith("Two parts of tessr work here"))
    assert said["lines"][end - 1].strip().startswith("it holds 10 of the 18 numbered documents read."), said


@POSIX_ONLY
def test_the_folder_is_one_answer_away_and_a_path_that_is_none_is_asked_again(world):
    # refs: AC-draft-77aa66-4, AC-draft-77aa66-6
    repo = clone_of(world, {**README, **SPECS})
    declared = world.tessr(repo, "setup", "declare", "docs/gone", "--prefix", "GONE")
    assert "E-DECLARE-PATH" in declared.err, shown(declared)
    reason = declared.err.partition("E-DECLARE-PATH]: ")[2].splitlines()[0].partition("; expected")[0]
    asked = session(world, repo, [("Type adr", "docs/gone"), ("Type adr", "docs/specs"), ("prefix", "SPEC")])
    assert asked.code == 0, asked.shown()
    assert asked.questions[:2] == [NOTHING, NOTHING] and reason in asked.text, asked.shown()
    rest = [question.strip() for question in asked.questions[2:]]
    assert rest[0].startswith("Project name [corpus]") and rest[1].startswith("Scope ["), asked.shown()
    key = rest.index("key [specs]")
    assert key >= 2 and rest[key + 1].startswith("prefix") and "[" not in rest[key + 1], asked.shown()
    assert rest[key + 2].startswith("title ["), asked.shown()
    table = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["specs"]
    assert (table["prefix"], table["storage"]["path"]) == ("SPEC", "docs/specs"), table


SHAPES = {
    "proposals-by-pull-request": ([f"text/{n:04}-x.md" for n in (1, 2, 3, 8, 16, 34, 48, 71, 86, 1023, 4032)], "text",
                                  "range", "11 of the 4032 numbers from 1 to 4032 are used (half is needed)."),
    "two-documents-of-one-number": ([f"text/{name}.md" for name in (
        "0001-transform-attribute", "0003-block-params", "0003-cli-ember-doctor", *(f"{n:04}-x" for n in range(10, 30)))],
        "text", "own", NO_PROOF),
    "names-that-share-their-text": ([f"techniques/android/MASTG-TECH-{n:04}.md" for n in (*range(1, 40), 100)],
                                    "techniques/android", "range",
                                    "40 of the 100 numbers from 1 to 100 are used (half is needed)."),
}
"""Names of real projects' files, cut to their smallest shape, with the first fact and a line each must print."""


@pytest.mark.parametrize("shape", SHAPES)
def test_the_shape_of_a_real_project_to_be_chosen_by_its_owner(world, shape):
    # refs: AC-draft-77aa66-4
    paths, folder, fact, line = SHAPES[shape]
    said = verdict(world, clone_of(world, {**README, **named(paths)}))
    assert (said["answer"], said["fact"]) == ("choose", fact) and said["lines"][0] == can_hold(folder), said
    assert any(shown_line.strip().startswith(line) for shown_line in said["lines"]), said


def test_a_prefix_that_links_disagree_on_is_said_to_be_barred_and_never_missing(world):
    # refs: AC-draft-77aa66-4
    """The records of AC-draft-77aa66-5, three links under their own number, and a fourth that names another's."""
    files = named(f"notes/records/{n:04}-{'abcdefghijkl'[n - 1]}.md" for n in range(1, 13))
    links = " ".join(f"[{text}](notes/records/{name}.md)" for text, name in (
        ("REC 2", "0002-b"), ("REC-3", "0003-c"), ("REC 0004", "0004-d"), ("REC 9", "0004-d")))
    said = verdict(world, clone_of(world, {**files, "README.md": f"# The project\n\n{links}\n"}))
    assert (said["answer"], said["fact"]) == ("choose", "prefix"), said
    assert any(line.strip().startswith("links disagree on their prefix: README.md:") for line in said["lines"]), said
    assert not any("gives their prefix" in line for line in said["lines"]), said
