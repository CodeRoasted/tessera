"""The Horizon does not move past a refused Citation of a section (ADR-6.2): behind it, no line says what it was written for, so a
question that Debt or the ignore list sets aside would be answered by whatever its Address holds there."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.caused import ignoring, item
from support.landedrepo import CONFIG, FIRST, REGISTRIES, SECOND, commit, document, errors, landed, unhooked, write

PLAN = "plan.md"
SCOPE, DELETE, KEEP = ("Scope", "What it holds."), ("We delete backups", "After a day."), ("We keep backups for ever", "All of them.")
HISTORY, IGNORE = "old.md", ".tessera/ignore.toml"
IGNORED = ignoring(item("E-CITE-IDENTITY", PLAN, "DEC-1.2"))


def accepted(world, files: dict[str, str], *, page=(SCOPE, KEEP), ignored: str | None = None) -> tuple[Path, str]:
    """`files` cite `DEC-1`, whose second section is `We delete backups`; then the page is `page`, and every finding is accepted:
    landed, `check` green. The repository and that commit."""
    registries = f'{REGISTRIES}\n[citations]\nhistory = ["{HISTORY}"]\n'
    repo = landed(world, {FIRST: document(SCOPE, DELETE), **files}, registries)
    if PLAN in files and ignored is None:
        write(repo, {CONFIG: f'{registries}debt = ["{PLAN}"]\n'})
    write(repo, {FIRST: document(*page), **({} if ignored is None else {IGNORE: ignored})})
    at = unhooked(world, repo, "the section is another", push=True)
    assert errors(world, repo) == []
    return repo, at


def moved(world, repo: Path, commit_id: str) -> dict:
    """The refusal of a move to `commit_id`, the same with `--plan`, which writes nothing."""
    before = (repo / CONFIG).read_bytes()
    asked = [world.tessr(repo, "setup", "horizon", commit_id, *plan, "--json") for plan in ((), ("--plan",))]
    assert [(one.code, one.json().get("error", {})) for one in asked] == [(1, asked[0].json().get("error", {}))] * 2, asked[0].out
    assert (repo / CONFIG).read_bytes() == before
    return asked[0].json()["error"]


@pytest.mark.parametrize("how", ["debt", "ignore list"])
def test_a_move_past_an_accepted_question_is_refused_until_it_is_answered_and_landed(world, how):
    # refs: AC-draft-bcc7b7-5
    repo, at = accepted(world, {PLAN: "We do DEC-1.2 here.\n"}, ignored=None if how == "debt" else IGNORED)
    error = moved(world, repo, at)
    assert error["code"] == "E-CHECK-START", error
    assert all(said in error["message"] for said in (f"{PLAN}:1:7", "DEC-1.2", '"We delete backups"')), error
    [asked] = [item for item in world.tessr(repo, "check", "--json").json()["debt" if how == "debt" else "ignored"]]
    assert asked["code"] == "E-CITE-IDENTITY", asked
    answer, then = asked["next"], error["next"]
    assert then.startswith(answer) and "land" in then[len(answer):], (answer, then)
    write(repo, {CONFIG: (repo / CONFIG).read_text("utf-8") + f'\n[horizon]\nstart = "{at}"\n'})
    assert [code for code, _ in errors(world, repo)] == ["E-CHECK-START"]
    refused = commit(world, repo, "by hand")
    assert refused.returncode == 1 and "E-CHECK-START" in refused.stdout, refused.stdout
    world.git(repo, "reset", "-q", "--hard")
    confirmed = world.tessr(repo, "fix", "confirm", "DEC-1.2")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    if how == "debt":  # paid: an entry of either list that accepts nothing is refused
        write(repo, {CONFIG: (repo / CONFIG).read_text("utf-8").replace(f'debt = ["{PLAN}"]\n', "")})
    else:
        (repo / IGNORE).unlink()
    answered = unhooked(world, repo, "answered", push=True)
    done = world.tessr(repo, "setup", "horizon", answered)
    assert done.code == 0, done.out + done.err


def test_a_move_past_an_accepted_citation_of_a_section_that_is_not_there_is_refused(world):
    # refs: AC-draft-bcc7b7-5
    """Behind the Horizon it would mean the first section that is ever put there."""
    repo, at = accepted(world, {PLAN: "We do DEC-1.9 here.\n"}, page=(SCOPE, DELETE))
    assert [item["code"] for item in world.tessr(repo, "check", "--json").json()["debt"]] == ["E-CITE-SECTION"]
    assert moved(world, repo, at)["code"] == "E-CHECK-START"


@pytest.mark.parametrize("files", [{PLAN: "We do DEC-9 here.\n"}, {PLAN: "See DEC-2, and DEC-9.\n"}, {HISTORY: "We did DEC-1.2 here.\n"}],
                         ids=["an id that no Ledger gave", "a whole Entry", "a history file"])
def test_an_accepted_citation_that_means_the_same_on_both_sides_stops_no_move(world, files):
    # refs: AC-draft-bcc7b7-5
    repo, at = accepted(world, files)
    if "DEC-2" in files.get(PLAN, ""):  # the other id is the first finding that Debt needs
        world.git(repo, "rm", "-q", SECOND)
        at = unhooked(world, repo, "its document is gone", push=True)
    done = world.tessr(repo, "setup", "horizon", at)
    assert done.code == 0, done.out + done.err


def test_a_question_of_a_later_commit_than_the_one_named_stops_no_move(world):
    # refs: AC-draft-bcc7b7-5
    repo, at = accepted(world, {PLAN: "We do DEC-1.2 here.\n"})
    done = world.tessr(repo, "setup", "horizon", world.git(repo, "rev-parse", f"{at}~1"))
    assert done.code == 0, done.out + done.err


@pytest.mark.parametrize("lines", [6, 8])
def test_a_move_past_many_questions_names_five_and_counts_the_others(world, lines):
    # refs: AC-draft-bcc7b7-5
    repo, at = accepted(world, {PLAN: "".join(f"{n}. We do DEC-1.2 here.\n" for n in range(1, lines + 1))})
    said = moved(world, repo, at)["message"]
    assert [f"{PLAN}:{n}:" in said for n in range(1, lines + 1)] == [True] * 5 + [False] * (lines - 5), said
    assert f"{lines - 5} more" in said, said
