"""A Citation keeps its meaning or is questioned (ADR-6.2, *A pending change is read against `HEAD`* and *An answer is a line of the
tree*): every history of two edits on the real program (`support/keptmeaning.py`), then what each refusal says and where its
printed line leads."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.keptmeaning import Histories, land
from support.landedrepo import FIRST, SECOND, commit, document, errors, landed, write
from support.world import write_lf


@pytest.mark.parametrize("between", ["nothing", "fix", "fix and commit"])
def test_after_every_two_edits_of_the_pages_a_green_line_names_the_section_it_was_written_for(world, between):
    # refs: AC-draft-bcc7b7-7
    histories = Histories(world)
    histories.write_lines()
    histories.commit("the lines")
    assert histories.judged() == ([], [])
    histories.edit(0)
    if between != "nothing":
        histories.fix()
    if between == "fix and commit":
        histories.commit("the first edit")
    histories.edit(1)
    back = {(("put", 0, 1), ("move", 0, 1)), (("move", 0, 1), ("put", 0, 1))} if between == "fix" else set()
    for _ in ("as edited", "once repaired"):
        assert histories.judged(put_back=(left := set(back))) == ([], []) and not left, "what stays silent, and no more"
        histories.fix()


@pytest.mark.parametrize("how", ["merge", "squash", "rebase"])
def test_a_line_of_an_older_branch_keeps_its_section_or_is_refused_after_every_two_edits_that_landed(world, how):
    # refs: AC-draft-bcc7b7-7
    histories = Histories(world)
    world.git(histories.repo, "switch", "-q", "-c", "work")
    histories.write_lines()
    histories.commit("the lines")
    world.git(histories.repo, "switch", "-q", "main")
    for n in (0, 1):
        histories.edit(n)
        histories.commit(f"edit {n}")
    world.git(histories.repo, "switch", "-q", "work")
    world.git(histories.repo, "merge", "-q", "--no-edit", "main")
    assert histories.judged("HEAD") == ([], [])
    histories.fix()
    assert histories.judged() == ([], [])
    histories.answered()
    histories.commit("the answers")
    land(world, histories.repo, how)
    assert histories.judged("HEAD") == ([], []) and histories.all


PLAN = "plan.md"
LINE = "We follow DEC-1.2 here.\n"
ALPHA, BETA, GAMMA, NEW, OTHER = ((name, f"The text of {name}.") for name in ("Alpha", "Beta", "Gamma", "New", "Other"))
QUESTION = ('if you meant "Other": add to this line a word that no such line holds; if you meant "Beta": take this citation out; where '
            "the file takes no word: commit without this line, then write it again with the address you mean")


def started(world) -> Path:
    """`DEC-1` holds Alpha and Beta, `DEC-2` holds Gamma, and the plan cites Beta: landed, green, the commit hook installed."""
    repo = landed(world, {**pages((ALPHA, BETA), (GAMMA,)), PLAN: LINE})
    assert errors(world, repo) == []
    return repo


def pages(first: tuple, second: tuple) -> dict[str, str]:
    return {FIRST: document(*first), SECOND: document(*second, title="Second")}


def cites(repo: Path) -> str:
    return (repo / PLAN).read_text("utf-8")


def done(world, repo: Path, *argv: str) -> None:
    ran = world.tessr(repo, *argv)
    assert ran.code == 0, ran.out + ran.err


def finding(world, repo: Path, code: str) -> dict:
    """The one finding of the tree, which `tessr fix` leaves and the commit hook refuses."""
    assert errors(world, repo) == [(code, f"{PLAN}:1:11")]
    [error] = world.tessr(repo, "check", "--json").json()["errors"]
    before = cites(repo)
    world.tessr(repo, "fix")
    assert cites(repo) == before
    refused = commit(world, repo, "refused")
    assert refused.returncode == 1 and code in refused.stdout, refused.stdout
    world.git(repo, "reset", "-q")
    return error


def asked(world, repo: Path) -> None:
    """The line is asked about, `Other` or `Beta`, and each answer that the question prints ends it, through the hook."""
    error = finding(world, repo, "E-CITE-STALE")
    assert '"Other"' in error["message"] and '"Beta"' in error["message"] and "HEAD" in error["message"], error
    assert error["next"] == QUESTION
    kept, head = cites(repo), world.git(repo, "rev-parse", "HEAD")
    for answer in ([kept.replace("here", "here now")], ["We follow it here.\n"], ["Nothing yet.\n", kept]):
        for text in answer:
            write_lf(repo / PLAN, text)
            landing = commit(world, repo, "an answer")
            assert landing.returncode == 0, landing.stdout
        assert errors(world, repo, "--tree", "HEAD") == []
        world.git(repo, "reset", "-q", "--soft", head)


def test_a_section_replaced_after_the_repair_is_asked_about(world):
    # refs: AC-draft-bcc7b7-7
    repo = started(world)
    write(repo, pages((NEW, ALPHA, BETA), (GAMMA,)))
    done(world, repo, "fix")
    assert cites(repo) == LINE.replace("1.2", "1.3")
    write(repo, pages((NEW, ALPHA, OTHER), (GAMMA,)))
    asked(world, repo)


def test_a_section_moved_then_replaced_in_one_change_is_asked_about(world):
    # refs: AC-draft-bcc7b7-7
    repo = started(world)
    write(repo, pages((ALPHA,), (GAMMA, BETA)))
    done(world, repo, "fix", "renumber", "DEC-1.2=DEC-2.2")
    assert cites(repo) == LINE.replace("1.2", "2.2") and errors(world, repo) == []
    write(repo, pages((ALPHA,), (GAMMA, OTHER)))
    asked(world, repo)
    write(repo, {**pages((ALPHA,), (GAMMA, OTHER, BETA)), PLAN: LINE.replace("1.2", "2.3")})
    assert errors(world, repo) == []


@pytest.mark.parametrize("there", ["another section", "no section"])
def test_a_line_of_an_older_branch_is_never_led_to_a_target_that_lost_the_section(world, there):
    # refs: AC-draft-bcc7b7-7
    repo = started(world)
    world.git(repo, "switch", "-q", "-c", "work")
    write(repo, {"late.md": "So DEC-1.2 holds.\n"})
    assert commit(world, repo, "late").returncode == 0
    world.git(repo, "switch", "-q", "main")
    write(repo, pages((ALPHA,), (GAMMA, BETA)))
    done(world, repo, "fix", "renumber", "DEC-1.2=DEC-2.2")
    assert commit(world, repo, "the move").returncode == 0
    write(repo, {**pages((ALPHA,), (GAMMA, OTHER) if there == "another section" else (GAMMA,)), PLAN: "Nothing cited.\n"})
    assert commit(world, repo, "replaced").returncode == 0
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "switch", "-q", "work")
    world.git(repo, "merge", "-q", "--no-verify", "--no-edit", "main")
    checked = world.tessr(repo, "check", "--json")
    [error] = checked.json()["errors"]
    assert checked.code == 1 and error["location"] == "late.md:1:4", error
    if there == "another section":
        assert error["code"] == "E-CITE-DROPPED" and all(f'"{name}"' in error["message"] for name in ("Beta", "Other")), error
        assert "DEC-2.2" in error["message"], error
        assert error["next"] == "cite the address that now holds what you meant, or remove the citation"
    for argv in (("fix",), ("sync",)):
        world.tessr(repo, *argv)
        if there == "another section":
            assert (repo / "late.md").read_text("utf-8") == "So DEC-1.2 holds.\n", argv
        assert len(errors(world, repo)) == 1, argv
    write(repo, {"late.md": "So it holds.\n"})
    assert commit(world, repo, "taken out").returncode == 0


def test_an_address_that_its_author_wrote_by_hand_is_no_question(world):
    # refs: AC-draft-bcc7b7-7, AC-646
    """With the pages as they were; with the section taken out, and a section of another document cited."""
    repo = started(world)
    write(repo, {PLAN: LINE.replace("1.2", "1.1")})
    assert errors(world, repo) == []
    write(repo, {**pages((ALPHA,), (GAMMA,)), PLAN: LINE.replace("1.2", "2.1")})
    assert errors(world, repo) == []


def test_an_address_written_by_hand_where_the_title_stands_twice_is_no_question(world):
    # refs: AC-draft-bcc7b7-7, AC-646
    """The cited section stands, below a new one of its title: it is not gone, and its author alone can say which one is meant."""
    repo = started(world)
    write(repo, pages((ALPHA, ("Beta", "Another text."), BETA), (GAMMA,)))
    assert [code for code, _ in errors(world, repo)] == ["E-CITE-IDENTITY"]
    write(repo, {PLAN: LINE.replace("1.2", "1.3")})
    assert errors(world, repo) == []
    assert commit(world, repo, "the right address").returncode == 0


TWIN, THIRD = ("Beta", "Another text."), ("Beta", "A third text.")


@pytest.mark.parametrize("head, shifted, end", [
    ((ALPHA, BETA), (NEW, ALPHA, BETA), (NEW, ALPHA, OTHER, BETA, TWIN)),
    ((ALPHA, BETA), (NEW, ALPHA, BETA), (NEW, ALPHA, OTHER, TWIN, THIRD)),
    ((ALPHA, BETA, TWIN), (NEW, ALPHA, BETA, TWIN), (NEW, ALPHA, OTHER, TWIN)),
    ((ALPHA, BETA, TWIN), (NEW, ALPHA, BETA, TWIN), (NEW, ALPHA, OTHER, BETA, TWIN)),
    ((ALPHA, BETA), (NEW, ALPHA, BETA), (NEW, ALPHA, ("Other", BETA[1])))],
    ids=["moved on beside one of its title", "replaced beside two of its title", "replaced, one of its title in HEAD",
         "moved on, one of its title in HEAD", "another title over its text"])
def test_a_line_that_names_a_section_of_another_title_is_asked_about_wherever_the_cited_title_stands(world, head, shifted, end):
    # refs: AC-draft-bcc7b7-7
    """Its title stands, but not at the Address of the line: only an Address that holds the title is its author's choice of one."""
    repo = landed(world, {**pages(head, (GAMMA,)), PLAN: LINE})
    write(repo, pages(shifted, (GAMMA,)))
    world.tessr(repo, "fix")  # where two sections have the title, it asks, and the author writes the address
    write(repo, {PLAN: LINE.replace("1.2", "1.3")})
    assert errors(world, repo) == []
    write(repo, pages(end, (GAMMA,)))
    found = world.tessr(repo, "check", "--json").json()["errors"]
    assert len(found) == 1, found
    [error] = found
    assert error["location"] == f"{PLAN}:1:11" and '"Other"' in error["message"] and '"Beta"' in error["message"], error


@pytest.mark.parametrize("head, shifted, end", [
    ((ALPHA, BETA, TWIN), (NEW, ALPHA, BETA, TWIN), (NEW, ALPHA, TWIN)),
    ((ALPHA, BETA), (ALPHA, TWIN, BETA), (ALPHA, TWIN, ("Beta", "The text of Beta, said better.")))],
    ids=["its namesake slides to the address", "its text is edited"])
def test_a_line_whose_address_holds_the_cited_title_over_another_text_is_asked_about_once(world, head, shifted, end):
    # refs: AC-draft-bcc7b7-7
    """Two sections have the title: the author writes the Address of the right one, then the page changes again in the same change.
    Each printed answer ends the question in one step, and it is not asked again once landed."""
    repo = landed(world, {**pages(head, (GAMMA,)), PLAN: LINE})
    kept, parent = LINE.replace("1.2", "1.3"), world.git(repo, "rev-parse", "HEAD")
    write(repo, {**pages(shifted, (GAMMA,)), PLAN: kept})
    assert errors(world, repo) == []
    write(repo, pages(end, (GAMMA,)))
    error = finding(world, repo, "E-CITE-STALE")
    assert "gone" not in error["message"], error
    now, before, no_word = error["next"].split("; ")
    assert "DEC-1.3" in now and "HEAD" not in now and now.endswith(": add to this line a word that no such line holds"), error
    assert "HEAD" in before and "DEC-" not in before and before.endswith(": take this citation out"), error
    assert no_word.startswith("where the file takes no word: commit without this line"), error
    for answer in ([kept.replace("here", "here now")], ["We follow it here.\n"], ["Nothing yet.\n", kept]):
        for text in answer:
            write_lf(repo / PLAN, text)
            assert errors(world, repo) == [], text
            landing = commit(world, repo, "an answer")
            assert landing.returncode == 0, landing.stdout
        assert errors(world, repo, "--tree", "HEAD") == []
        world.git(repo, "reset", "-q", "--soft", parent)


def test_the_line_of_a_section_that_head_had_lost_already_takes_the_address_its_author_writes(world):
    # refs: AC-draft-bcc7b7-7, AC-646
    repo = started(world)
    write(repo, pages((ALPHA, OTHER), (GAMMA,)))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "past the hook")
    assert [code for code, _ in errors(world, repo)] == ["E-CITE-IDENTITY"]
    write(repo, {PLAN: LINE.replace("1.2", "1.1")})
    assert errors(world, repo) == []
