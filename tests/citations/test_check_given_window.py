"""The window between a landing and its recording, and the ways a given number could reach a second document
(AC-draft-a47165-7, AC-draft-a47165-8, AC-draft-a47165-12, AC-draft-a47165-17): a branch or a push that takes an
unrecorded document away, a configuration merged on an old green that hides it, two documents landed with one number, a
`next:` that would hand a number over, and the limits the contract states. Nothing here reads a clock or the network."""

from __future__ import annotations

import pytest

from support.given import (CONFIG, COUNTS, DOCUMENTS, EXCLUDING, MOVES, PLAIN, PREFIX, SECOND, SECOND_DOCUMENT, coded,
                           config, findings, given, node_of, passes, ran, refused, told)
from support.recording_git import recorded, recording, subcommand_at
from support.routes import command_lines
from support.world import run_bounded

UNRECORDED, TAKEN, UNBOUND = "E-ENTRY-UNRECORDED", "E-ENTRY-TAKEN", "E-ENTRY-UNBOUND"
AT = "text/4033-x.md"
SELF = "# Itself\n\nThe document that landed first with this number.\n"
"""`text/4033-x.md` here: it cites nothing, so no finding but the number's own can stand beside the ones judged."""
TEMPLATE = "rfc-{n:04}-{title}.md"
TO_TEMPLATE = tuple((path, path.replace("text/", "text/rfc-")) for path in DOCUMENTS)
TO_FOLDER = tuple((path, path.replace("text/", "rfcs/")) for path in DOCUMENTS)
HIDING = {
    "exclude": ({CONFIG: config(storage=EXCLUDING)}, ()),
    "file-name": ({CONFIG: config(template=TEMPLATE)}, TO_TEMPLATE),
    "folder": ({CONFIG: config(path="rfcs")}, TO_FOLDER),
    "key-removed": ({CONFIG: config(COUNTS)}, ()),
}
"""Each change of the configuration that makes `text/4033-x.md` no candidate of a Registry whose numbers are given, with
the moves its own documents need: the edits and the renames of one commit."""


def among(result, code: str, part: str):
    """The one finding of `code` whose message names `part`, others beside it or not."""
    found = [item for item in findings(result) if item.code == code and part in item.message]
    assert result.code == 1 and len(found) == 1, f"expected one {code} naming {part}: {told(result)}"
    return found[0]


# A branch that takes the unrecorded document away (AC-draft-a47165-7).

LEAVING = {
    "deleted": ({AT: None}, ()),
    "renamed": ({}, ((AT, "text/4033-y.md"),)),
    "renamed-to-another-number": ({}, ((AT, "text/4037-x.md"),)),
    "replaced": ({AT: None, "text/4033-other.md": PLAIN}, ()),
    **HIDING,
}


@pytest.mark.parametrize("change", LEAVING)
def test_ac_draft_a47165_7_a_branch_that_takes_an_unrecorded_document_away_is_refused(world, change):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.branch("pr", *LEAVING[change])
    finding = among(fixture.check_merge("pr"), UNRECORDED, AT)
    assert finding.next.startswith("wait until main records it") and finding.next.endswith("tessr sync"), finding
    # What the `next:` asks: `main` records it, and the check runs again.
    fixture.record()
    assert fixture.rows()[4033][1] == "4033-x.md"
    answer = fixture.check_merge("pr")
    assert UNRECORDED not in told(answer), told(answer)
    if change == "deleted":
        refused(answer, (UNBOUND, AT))
    elif change == "renamed":
        passes(answer, notices=0)


def test_ac_draft_a47165_7_a_branch_that_removes_the_registry_is_refused(world):
    fixture = given(world, text=config(more=SECOND), documents=SECOND_DOCUMENT)
    fixture.land({AT: SELF})
    whole = config(more=SECOND)
    start = whole.index("[registries.rfcs]")
    fixture.branch("pr", {CONFIG: whole[:start] + whole[whole.index("[registries.dec]"):]})
    finding = among(fixture.check_merge("pr"), UNRECORDED, AT)
    assert finding.next.startswith("wait until main records it") and finding.next.endswith("tessr sync"), finding
    fixture.record()
    assert UNRECORDED not in told(fixture.check_merge("pr"))


@pytest.mark.parametrize("settled", ["moved-away", "adopted"])
def test_ac_draft_a47165_7_a_number_landed_twice_is_granted_to_neither(world, settled):
    fixture = given(world)
    fixture.land({AT: SELF})
    fixture.land({"text/4033-other.md": PLAIN})
    refused(fixture.check_main(), (TAKEN, AT), (TAKEN, "text/4033-other.md"))
    assert fixture.brief_main(4033).code == 1
    both = (AT, "text/4033-other.md")
    plan = ran(fixture.tessr(fixture.a, "sync", "--plan"), "sync --plan of a contested number")
    assert all(path in told(plan) for path in both), told(plan)
    answer = fixture.tessr(fixture.a, "sync")
    assert answer.code == 1 and all(path in told(answer) for path in both), told(answer)
    assert fixture.recorded() == [], "a contested number is a person's to give"
    if settled == "moved-away":
        fixture.land({}, (("text/4033-other.md", "text/4034-other.md"),))
        fixture.record()
        assert {number: fixture.rows()[number][1] for number in fixture.recorded()} == \
            {4033: "4033-x.md", 4034: "4034-other.md"}
    else:
        fixture.land({AT: None})
        assert fixture.tessr(fixture.a, "sync").code == 1
        assert fixture.recorded() == [], "the history never chooses a holder, not even the one document left"
        ran(fixture.tessr(fixture.on_main(fixture.a), "adopt", "text/4033-other.md"), "a person's choice")
        assert fixture.rows()[4033][1] == "4033-other.md"
    passes(fixture.check_main(), notices=0)


# No `next:` hands a number over (AC-draft-a47165-8).

def moved(old: str, new: str) -> dict[str, str | None]:
    """`old` renamed to `new` with one line edited, which git proves no move of."""
    return {old: None, new: DOCUMENTS[old] + "\nOne line edited.\n"}


SWAPPED = {"text/0001-one.md": None, **moved("text/0002-two.md", "text/0001-two.md")}
RENAMED = moved("text/0001-one.md", "text/0001-uno.md")


def test_ac_draft_a47165_8_a_file_at_a_number_whose_document_left_is_asked_which_it_is(world):
    fixture = given(world)
    answer = fixture.check_merge(fixture.branch("pr", SWAPPED))
    [finding] = [item for item in findings(answer) if item.path == "text/0001-two.md"]
    assert answer.code == 1 and finding.code == TAKEN, told(answer)
    for part in ("RFC-1", "text/0001-one.md", "RFC-2"):
        assert part in finding.message, finding
    assert "if it is RFC-1, renamed and edited: tessr relink RFC-1 text/0001-two.md" in finding.next, finding
    assert "git mv text/0001-two.md text/<number>-two.md" in finding.next, finding


def test_ac_draft_a47165_8_the_first_choice_run_as_printed_keeps_the_number_with_its_document(world):
    fixture = given(world)
    clone = fixture.of_branch(fixture.branch("pr", RENAMED))
    answer = fixture.check(clone)
    [finding] = [item for item in findings(answer) if item.path == "text/0001-uno.md"]
    first = "tessr relink RFC-1 text/0001-uno.md"
    assert f"if it is RFC-1, renamed and edited: {first}" in finding.next, finding
    assert "git mv text/0001-uno.md text/<number>-uno.md" in finding.next, finding
    ran(fixture.tessr(clone, *first.split()[1:]), first)
    fixture.commit(clone, {})
    passes(fixture.check(clone), notices=0)
    assert " text/0001-uno.md:" in node_of(fixture.tessr(clone, "brief", "RFC-1"))


def test_ac_draft_a47165_8_a_pending_number_from_before_the_key_goes_to_no_other_document(world):
    fixture = given(world, text=config(COUNTS))
    for title in ("First", "Second", "Third"):
        ran(fixture.tessr(fixture.a, "mint", "rfcs", title), "a mint, before the key")
    assert fixture.recorded() == [4031, 4032, 4033]
    fixture.land({CONFIG: config()}, message="the numbers come from elsewhere")
    fixture.branch("pr", {"text/4033-other.md": PLAIN})
    clone = fixture.refresh(fixture.b)
    world.git(clone, "checkout", "-q", "pr")
    answer = fixture.check(clone)
    [finding] = refused(answer, (TAKEN, "text/4033-other.md"))
    assert "tessr relink" not in told(answer) and "spent" in finding.next, told(answer)
    before = fixture.shared()
    assert fixture.tessr(clone, "relink", "RFC-4033", "text/4033-other.md").code == 1
    assert not (clone / MOVES).exists() and fixture.shared() == before


@pytest.mark.parametrize("change", [SWAPPED, RENAMED, {"text/0001-one.md": None, "text/0001-new.md": PLAIN}],
                         ids=["swapped", "renamed-and-edited", "replaced"])
def test_ac_draft_a47165_8_no_next_that_is_one_command_changes_the_document_an_id_names(world, change):
    """Each `next:` that is one command alone, run as printed in a clone of its own: whatever the id then names begins
    with the heading of the document it named at `main`."""
    fixture = given(world)
    fixture.branch("pr", change)
    answer = fixture.check(fixture.of_branch("pr"))
    assert answer.code == 1 and [item for item in findings(answer) if item.code == TAKEN], told(answer)
    alone = [item.next for item in findings(answer) if command_lines(item.next) == [item.next]]
    for command in alone:
        clone = fixture.of_branch("pr")
        run_bounded(["sh", "-c", command], cwd=clone, env=world.env, capture_output=True)
        for number, path in ((1, "text/0001-one.md"), (2, "text/0002-two.md")):
            brief = fixture.tessr(clone, "brief", f"{PREFIX}-{number}")
            named = [other.as_posix() for other in sorted((clone / "text").iterdir())
                     if f" text/{other.name}:" in node_of(brief)] if brief.code == 0 else []
            for file in named:
                heading = open(file, encoding="utf-8").readline()
                assert heading == DOCUMENTS[path].splitlines(keepends=True)[0], \
                    f"{command!r} gave {PREFIX}-{number} to {file}"


# A document that landed under a wrong number (AC-draft-a47165-12).

WRONG = "text/4303-x.md"
CORRECTION = (("text/4303-x.md", AT),)
RETIREMENT = f"retire\t{PREFIX}-4303\t0\t\tIts number is 4033\n"


def corrected(fixture) -> str:
    """The branch `fix`: the file renamed to 4033 and 4303 retired, as the command writes it."""
    clone = fixture.of_branch(fixture.branch("fix", {}, CORRECTION))
    ran(fixture.tessr(clone, "retire", "RFC-4303", "--force", "--reason", "Its number is 4033"), "retire 4303")
    fixture.commit(clone, {}, message="retire the wrong number")
    fixture.world.git(clone, "push", "-q", "origin", "fix")
    return "fix"


def test_ac_draft_a47165_12_a_wrong_number_is_corrected_in_one_pull_request_and_stays_taken(world):
    fixture = given(world)
    fixture.land({WRONG: SELF})
    fixture.record()
    alone = fixture.check_merge(fixture.branch("alone", {}, CORRECTION))
    assert alone.code == 1 and findings(alone), told(alone)
    passes(fixture.check_merge(corrected(fixture)))
    fixture.merge("fix")
    fixture.record()
    fixture.bound(4033, AT)
    assert "retired" in node_of(fixture.brief_main(4303))
    ran(fixture.tessr(fixture.on_main(fixture.a), "retire", "RFC-4303", "--by", "RFC-4033", "--now"), "the successor")
    assert "4033" in fixture.rows()[4303], fixture.rows()[4303]
    answer = fixture.check_merge(fixture.branch("later", {"text/4303-later.md": PLAIN}))
    [finding] = refused(answer, (TAKEN, "text/4303-later.md"))
    assert "spent" in finding.next, finding


def test_ac_draft_a47165_12_the_right_number_held_by_another_document_is_refused(world):
    fixture = given(world)
    fixture.land({WRONG: SELF})
    fixture.land({"text/4033-other.md": PLAIN})
    fixture.record()
    [finding] = refused(fixture.check_merge(corrected(fixture)), (TAKEN, AT))
    assert "text/4033-other.md" in finding.message, finding


def test_ac_draft_a47165_12_before_the_recording_the_correction_is_refused(world):
    """The line is written as the command would write it: the command itself has no Entry to retire yet."""
    fixture = given(world)
    fixture.land({WRONG: SELF})
    fixture.branch("fix", {MOVES: RETIREMENT}, CORRECTION)
    among(fixture.check_merge("fix"), UNRECORDED, WRONG)


# What landed and left `main` before its recording (AC-draft-a47165-17).

def hidden(fixture, change: str) -> tuple[str, str]:
    """`cfg` made first and green, `text/4033-x.md` landed at C1, then `cfg` merged on that green at C2, the file still
    on `main`; or, for `git-rm`, the file deleted by a push straight to `main`. C1 and C2."""
    if change != "git-rm":
        passes(fixture.check(fixture.of_branch(fixture.branch("cfg", *HIDING[change]))), notices=0)
    first = fixture.land({AT: SELF})
    second = fixture.land({AT: None}) if change == "git-rm" else fixture.merge("cfg")
    assert (AT in fixture.world.git(fixture.host, "ls-files").splitlines()) is (change != "git-rm")
    return first, second


@pytest.mark.parametrize("change", ["git-rm", *HIDING])
def test_ac_draft_a47165_17_a_landing_hidden_before_its_recording_is_seen_and_recorded(world, change):
    fixture = given(world)
    # `B` judged `main` before any of it, `fresh` never did: no answer depends on what a clone saw.
    passes(fixture.check_main(), notices=0)
    first, second = hidden(fixture, change)
    fixture.land({"unrelated.txt": "A later commit.\n"})
    answers = [fixture.check_main(), fixture.check(fixture.fresh(), "default")]
    for answer in answers:
        found = findings(answer)
        assert answer.code == 1 and [item.code for item in found] == [UNRECORDED], told(answer)
        for part in (AT, first[:7], second[:7]):
            assert part in found[0].message, f"{part} missing: {told(answer)}"
    assert answers[0].err == answers[1].err

    other = {"file-name": "text/rfc-4033-other.md", "folder": "rfcs/4033-other.md"}.get(change, "text/4033-other.md")
    restored = {CONFIG: config()} if change == "exclude" else {}
    fixture.branch("other", {other: PLAIN, **restored})
    answer = fixture.check_merge("other")
    [taken] = [item for item in findings(answer) if item.code == TAKEN]
    assert taken.path == other and AT in taken.message, told(answer)

    fixture.record()
    assert fixture.rows()[4033][:2] == ["active", "4033-x.md"], fixture.rows()[4033]
    assert UNRECORDED not in told(fixture.check_main())
    if change == "git-rm":
        refused(fixture.check_main(), (UNBOUND, AT))
    assert (TAKEN, other) in coded(fixture.check_merge("other"))


def test_ac_draft_a47165_17_the_finding_stands_at_the_very_commit_that_deleted_the_file(world):
    fixture = given(world)
    hidden(fixture, "git-rm")
    refused(fixture.check_main(), (UNRECORDED, AT))


def test_ac_draft_a47165_17_a_registry_that_drops_the_key_mints_nothing_before_what_is_due(world):
    fixture = given(world)
    hidden(fixture, "key-removed")
    clone = fixture.on_main(fixture.a)
    before = fixture.shared()
    answer = fixture.tessr(clone, "mint", "rfcs", "Next")
    assert answer.code == 1 and [item.code for item in findings(answer)] == [UNRECORDED], told(answer)
    assert fixture.shared() == before
    fixture.record()
    ran(fixture.tessr(clone, "mint", "rfcs", "Next"), "a mint once the number is recorded")
    assert fixture.recorded() == [4033, 4034]


def many_commits(fixture, commits: int) -> None:
    """`commits` commits on `main`, written at once: the first lands `text/4033-x.md`, the last but one deletes it, and
    three between them change the configuration."""
    lines: list[str] = []
    for number in range(commits):
        lines += ["commit refs/heads/main", "committer Test <test@example.invalid> 1790000000 +0000", "data 1", "c"]
        if number == 0:
            lines.append(f"from {fixture.tip()}")
        changed = {"notes.txt": f"{number}\n"}
        if number == 0:
            changed[AT] = SELF
        if number in (commits // 4, commits // 2, 3 * commits // 4):
            changed[CONFIG] = config(storage=f'exclude = ["99{number}*.md"]\n')
        if number == commits - 2:
            lines.append(f"D {AT}")
        for path, text in changed.items():
            lines += [f"M 100644 inline {path}", f"data {len(text.encode('utf-8'))}", text]
    done = run_bounded(["git", "fast-import", "--quiet"], cwd=fixture.remote, env=fixture.world.env,
                       input="\n".join(lines).encode("utf-8") + b"\n", capture_output=True)
    assert done.returncode == 0, done.stderr


def logs_of(world, clone, name: str) -> list[int]:
    """The `git log` processes of a first `tessr check` in `clone`, then of a second one."""
    env, log = recording(world, name)
    counts = []
    for _ in range(2):
        before = len(recorded(log))
        world.tessr(clone, "check", env=env)
        counts.append(sum(1 for argv in recorded(log)[before:]
                          if (at := subcommand_at(argv)) is not None and argv[at] == "log"))
    return counts


def test_ac_draft_a47165_17_five_hundred_commits_cost_five_git_logs_once(world, monkeypatch):
    """Counted over the same history read by a Registry that counts, whose own `git log` runs are not this read's."""
    fixture = given(world)
    many_commits(fixture, 500)
    clone = fixture.fresh()
    first, second = logs_of(world, clone, "given-log")
    among(fixture.check(clone, "default"), UNRECORDED, AT)
    monkeypatch.setattr("support.given.KEY", COUNTS)
    counted = given(world, name="counted-")
    many_commits(counted, 500)
    first_counted, second_counted = logs_of(world, counted.fresh(), "counted-log")
    assert first - first_counted <= 5, (first, first_counted)
    assert second - second_counted <= 0, (second, second_counted)


# The stated limits (AC-draft-a47165-7, AC-draft-a47165-17): what the record says is not seen.

@pytest.mark.parametrize("limit", ["forced-back", "pulled-under", "moved-unchanged"])
def test_ac_draft_a47165_17_the_three_cases_the_contract_says_are_not_seen(world, limit):
    """Each ends with the number free, and another document passes with it. A change that closes one of the three makes
    this fail, and the record's section 2.2 then says less than the product does."""
    fixture = given(world)
    late = fixture.fresh("late")
    before = fixture.tip()
    fixture.land({AT: SELF})
    refused(fixture.check_main(), (UNRECORDED, AT))
    if limit == "forced-back":
        world.git(fixture.host, "push", "-q", "--force", "origin", f"{before}:refs/heads/main")
    elif limit == "pulled-under":
        fixture.land({AT: None})
        fixture.commit(late, {"unrelated.txt": "An older line of commits.\n"})
        world.git(late, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
        world.git(late, "push", "-q", "origin", "main")
    else:
        fixture.land({}, ((AT, "text/4037-x.md"),))
    fixture.branch("other", {"text/4033-other.md": PLAIN})
    [notice] = [line for line in passes(fixture.check_merge("other")) if "text/4033-other.md" in line]
    assert "RFC-4033" in notice, notice
