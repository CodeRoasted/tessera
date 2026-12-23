"""What `check` and the commit hook say of a document that states the number it was given (AC-draft-a47165-4,
AC-draft-a47165-6, AC-draft-a47165-9, AC-draft-a47165-10, AC-draft-a47165-16, AC-draft-a47165-18): free on its pull
request, unrecorded once it lands, refused where another document has the number. Each pull request is judged as the CI
Action judges it, the merge into `main` as a detached `HEAD` in a fresh clone. Nothing here reads a clock or the
network."""

from __future__ import annotations

import pytest

from support.given import (DOCUMENTS, FROM, MOVES, OTHER, PLAIN, X, config, findings, given,
                           passes, ran, refused, told)
from support.recording_git import recording, remote_commands
from support.world import run_bounded, write_lf

ONE = DOCUMENTS["text/0001-one.md"]
UNRECORDED, TAKEN = "E-ENTRY-UNRECORDED", "E-ENTRY-TAKEN"


def hooked(fixture, clone, message: str = "through the hook"):
    """`git commit` in `clone` through the hooks `tessr setup hooks` wrote there: its exit and everything it printed."""
    done = run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env=fixture.world.env, capture_output=True,
                       encoding="utf-8")
    if clone not in fixture.world.clones:
        fixture.world.clones.append(clone)
    return done.returncode, done.stdout + done.stderr


# A free number, from a fork (AC-draft-a47165-4).

def from_a_fork(fixture) -> str:
    """The contributor's branch, `text/4033-x.md` committed with no `tessr` and no hook and pushed to a fork alone,
    then brought to the upstream as the host brings a pull request's head: the branch `pr`."""
    world = fixture.world
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(fixture.remote), str(fork))
    author = world.clone(fork, "contributor")
    world.git(author, "switch", "-q", "-c", "pr")
    fixture.commit(author, {"text/4033-x.md": X})
    world.git(author, "push", "-q", "origin", "pr")
    world.git(fixture.remote, "fetch", "-q", str(fork), "refs/heads/pr:refs/heads/pr")
    return "pr"


def test_ac_draft_a47165_4_a_pull_request_from_a_fork_passes_with_one_notice_and_no_fetch(world):
    fixture = given(world)
    clone = fixture.merge_of(from_a_fork(fixture))
    env, log = recording(world)
    answer = world.tessr(clone, "check", "--tree", "HEAD", env=env)
    [notice] = passes(answer, notices=1)
    assert "text/4033-x.md" in notice and "RFC-4033" in notice and fixture.tip()[:12] in notice, notice
    assert [line for line in answer.out.splitlines() + answer.err.splitlines() if "4033" in line] == [notice]
    assert remote_commands(log) == [], "a number above the Ledger's highest is no reason to fetch here"


@pytest.mark.parametrize("drafting", [False, True], ids=["plain", "drafting"])
def test_ac_draft_a47165_4_the_commit_hook_passes_with_the_same_notice(world, drafting):
    fixture = given(world)
    clone = fixture.a
    ran(fixture.tessr(clone, "setup", "hooks"), "setup hooks")
    world.git(clone, "switch", "-q", "-c", "work")
    if drafting:
        ran(fixture.tessr(clone, "draft", "start"), "draft start")
        world.git(clone, "add", "-A")
        assert hooked(fixture, clone)[0] == 0
    fixture.edit(clone, {"text/4033-x.md": X})
    code, said = hooked(fixture, clone)
    notices = [line for line in said.splitlines() if "notice[given]" in line]
    assert code == 0 and len(notices) == 1 and "text/4033-x.md" in notices[0] and "RFC-4033" in notices[0], said
    if drafting:
        assert "4033" not in (clone / MOVES).read_text("utf-8")


def test_ac_draft_a47165_4_an_adoption_before_the_landing_grants_nothing(world):
    fixture = given(world)
    clone = fixture.of_branch(fixture.branch("pr", {"text/4033-x.md": X}))
    before = fixture.shared()
    answer = ran(fixture.tessr(clone, "adopt", "text/4033-x.md"), "adopt before the landing")
    assert "RFC-4033" in answer.out and "main" in answer.out and "land" in answer.out, told(answer)
    assert fixture.shared() == before and fixture.recorded() == []


def test_ac_draft_a47165_4_adopt_on_commit_passes_over_the_registry(world):
    fixture = given(world, text=config(more="\n[policy]\nadopt_on_commit = true\n"))
    clone = fixture.a
    ran(fixture.tessr(clone, "setup", "hooks"), "setup hooks")
    world.git(clone, "switch", "-q", "-c", "work")
    before = fixture.shared()
    fixture.edit(clone, {"text/4033-x.md": X})
    code, said = hooked(fixture, clone)
    assert code == 0 and fixture.shared() == before, said


def test_ac_draft_a47165_4_a_landing_is_unrecorded_on_main_and_a_notice_elsewhere(world):
    fixture = given(world)
    head = fixture.head()
    fixture.land({"text/4033-x.md": X})
    [finding] = refused(fixture.check_main(), (UNRECORDED, "text/4033-x.md"))
    assert finding.next == "tessr sync", finding
    brief = ran(fixture.brief_main(4033), "brief of an unrecorded document")
    assert "text/4033-x.md" in brief.out and "unrecorded" in brief.out, told(brief)
    assert fixture.head() == head, "a landing alone moves no Ledger"
    answer = fixture.check_merge(fixture.branch("pr", {"text/4050-w.md": PLAIN}))
    notices = passes(answer, notices=2)
    assert sorted(path for path in ("text/4033-x.md", "text/4050-w.md") for line in notices if path in line) == \
        ["text/4033-x.md", "text/4050-w.md"], notices


def test_ac_draft_a47165_4_an_unrecorded_document_is_a_finding_of_a_commit_tree_alone(world):
    """On `main`'s tip itself: the working tree and the staged tree get the notice, the commit the finding."""
    fixture = given(world)
    fixture.land({"text/4033-x.md": X})
    clone = fixture.on_main(fixture.a)
    for tree in ("worktree", "staged"):
        [notice] = passes(fixture.check(clone, tree), notices=1)
        assert "text/4033-x.md" in notice, notice
    for tree in ("HEAD", "default"):
        refused(fixture.check(clone, tree), (UNRECORDED, "text/4033-x.md"))


# Two pull requests that state one number (AC-draft-a47165-6).

CITING = ONE + "\nAs RFC-4033 says.\n"


def two_pull_requests(fixture) -> None:
    fixture.branch("first", {"text/4033-x.md": X})
    fixture.branch("second", {"text/4033-other.md": OTHER, "text/0001-one.md": CITING})


def taken_by_the_first(finding) -> None:
    """The refusal of the second document: who holds the number, what the change left citing it, and both ways out."""
    for part in ("RFC-4033", "text/4033-x.md", "text/4033-other.md:3", "text/0001-one.md:5"):
        assert part in finding.message, f"{part!r} missing: {finding}"
    assert "git mv text/4033-other.md text/<number>-other.md" in finding.next, finding
    assert "if 4033 is the number it was given" in finding.next and "spent" in finding.next, finding


def test_ac_draft_a47165_6_two_open_pull_requests_pass_and_the_group_that_merges_both_does_not(world):
    fixture = given(world)
    two_pull_requests(fixture)
    passes(fixture.check_merge("first"), notices=1)
    passes(fixture.check_merge("second"), notices=1)
    refused(fixture.check_merge("first", "second"), (TAKEN, "text/4033-x.md"), (TAKEN, "text/4033-other.md"))


@pytest.mark.parametrize("recorded", [False, True], ids=["landed", "recorded"])
def test_ac_draft_a47165_6_the_second_is_refused_once_the_first_landed(world, recorded):
    fixture = given(world)
    two_pull_requests(fixture)
    fixture.merge("first")
    if recorded:
        fixture.record()
    answer = fixture.check_merge("second")
    [finding] = refused(answer, (TAKEN, "text/4033-other.md"))
    taken_by_the_first(finding)
    assert "tessr relink" not in told(answer) and "tessr adopt" not in told(answer), told(answer)


@pytest.mark.parametrize("order", ["merged", "pulled-under"])
def test_ac_draft_a47165_6_a_recorded_number_stays_the_firsts_whatever_order_the_history_shows(world, order):
    """`pulled-under`: a clone commits the second document on its own `main`, then `git pull` and `git push`, so the
    first-parent history shows the second landing alone, before the first."""
    fixture = given(world)
    two_pull_requests(fixture)
    if order == "merged":
        fixture.merge("first")
        fixture.record()
        fixture.merge("second")
    else:
        late = fixture.fresh("late")
        fixture.commit(late, {"text/4033-other.md": OTHER, "text/0001-one.md": CITING}, message="second")
        fixture.merge("first")
        fixture.record()
        world.git(late, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
        world.git(late, "push", "-q", "origin", "main")
        shown = world.git(late, "log", "--first-parent", "--format=%s", "origin/main").splitlines()
        assert "second" in shown and "merge first" not in shown, shown
    [finding] = refused(fixture.check_main(), (TAKEN, "text/4033-other.md"))
    assert "text/4033-x.md" in finding.message, finding
    fixture.bound(4033, "text/4033-x.md")
    fixture.record()
    assert fixture.rows()[4033][1] == "4033-x.md"


@pytest.mark.parametrize("corrected", [True, False], ids=["with-its-lines", "the-rename-alone"])
def test_ac_draft_a47165_6_the_rename_passes_and_a_line_left_behind_cites_the_first(world, corrected):
    """The stated limit: with the rename alone, both lines now cite the first document, and nothing says so."""
    fixture = given(world)
    two_pull_requests(fixture)
    fixture.merge("first")
    fixture.record()
    files = {"text/4034-other.md": OTHER.replace("4033", "4034"), "text/0001-one.md": CITING.replace("4033", "4034")}
    fixture.branch("third", files if corrected else {}, (("text/4033-other.md", "text/4034-other.md"),),
                   base="origin/second")
    clone = fixture.merge_of("third")
    passes(fixture.check(clone))
    brief = ran(fixture.tessr(clone, "brief", "RFC-4033"), "brief RFC-4033")
    for line in ("text/4034-other.md:3", "text/0001-one.md:5"):
        assert (line in brief.out) is not corrected, told(brief)


# A document that waits for its number (AC-draft-a47165-9).

WAITING = "text/0000-my-feature.md"
RENAME = f"rename it to the number it was given: git mv {WAITING} text/<number>-my-feature.md"


def test_ac_draft_a47165_9_a_file_at_zero_waits_on_a_branch_and_no_commit_tree_admits_it(world):
    fixture = given(world)
    clone = fixture.a
    world.git(clone, "switch", "-q", "-c", "work")
    fixture.edit(clone, {WAITING: PLAIN})
    for tree in ("worktree", "staged"):
        [notice] = passes(fixture.check(clone, tree), notices=1)
        assert WAITING in notice and FROM in notice, notice
    fixture.commit(clone, {})
    [finding] = refused(fixture.check(clone), ("E-FORM-NAME", WAITING))
    assert finding.next == RENAME, finding
    # The `next:` followed, the number given being 4033.
    fixture.commit(clone, {}, ((WAITING, "text/4033-my-feature.md"),))
    passes(fixture.check(clone), notices=1)


def test_ac_draft_a47165_9_a_file_at_zero_staged_on_main_is_refused(world):
    fixture = given(world)
    fixture.edit(fixture.a, {WAITING: PLAIN})
    [finding] = refused(fixture.check(fixture.a, "staged"), ("E-FORM-NAME", WAITING))
    assert finding.next == RENAME, finding


def test_ac_draft_a47165_9_two_files_at_zero_share_no_number(world):
    fixture = given(world)
    world.git(fixture.a, "switch", "-q", "-c", "work")
    fixture.edit(fixture.a, {"text/0000-a.md": PLAIN, "text/0000-b.md": OTHER.replace("RFC-4033", "it")})
    notices = passes(fixture.check(fixture.a, "staged"), notices=2)
    assert "text/0000-a.md" in "".join(notices) and "text/0000-b.md" in "".join(notices), notices


# A Citation of a number nothing here holds (AC-draft-a47165-10).

UNKNOWN = ONE + "\nSee RFC-4040.\n"
UNKNOWN_NEXT = ("if its document has not landed, cite it once it has, and write the id in backticks until then; else "
                "correct the id")


def test_ac_draft_a47165_10_a_citation_of_an_unheld_number_is_refused_and_names_no_highest_id(world):
    fixture = given(world)
    answer = fixture.check_merge(fixture.branch("pr", {"text/0001-one.md": UNKNOWN}))
    [finding] = refused(answer, ("E-CITE-UNKNOWN", "text/0001-one.md"))
    for part in ("rfcs", "RFC-4040", "main"):
        assert part in finding.message, finding
    assert "RFC-4030" not in told(answer) and "never allocated" not in told(answer), told(answer)
    assert finding.next == UNKNOWN_NEXT, finding


@pytest.mark.parametrize("cured", ["in-backticks", "brought-by-the-branch", "landed-by-another"])
def test_ac_draft_a47165_10_each_way_out_of_the_refusal_passes(world, cured):
    fixture = given(world)
    files = {"text/0001-one.md": UNKNOWN.replace("RFC-4040", "`RFC-4040`") if cured == "in-backticks" else UNKNOWN}
    if cured == "brought-by-the-branch":
        files["text/4040-other.md"] = PLAIN
    fixture.branch("pr", files)
    if cured == "landed-by-another":
        fixture.land({"text/4040-other.md": PLAIN})
    passes(fixture.check_merge("pr"), notices=0 if cured == "in-backticks" else 1)


# A branch older than the landing (AC-draft-a47165-16).

@pytest.mark.parametrize("recorded", [False, True], ids=["unrecorded", "recorded"])
def test_ac_draft_a47165_16_a_branch_made_before_the_landing_is_not_refused_for_it(world, recorded):
    fixture = given(world)
    fixture.branch("old", {"text/0002-two.md": DOCUMENTS["text/0002-two.md"] + "\nOne line more.\n"})
    fixture.land({"text/4033-x.md": X})
    if recorded:
        fixture.record()
    clone = fixture.of_branch("old")
    for answer in (fixture.check(clone), fixture.check(clone, "staged"), fixture.hook(clone)):
        passes(answer, notices=0)
        assert "4033" not in told(answer), told(answer)
    write_lf(clone / "text/0001-one.md", CITING)
    world.git(clone, "add", "-A")
    for answer in (fixture.check(clone, "staged"), fixture.hook(clone)):
        assert [(item.code, item.path) for item in findings(answer)] == [("E-CITE-PENDING", "text/0001-one.md")], \
            told(answer)
    passes(fixture.check_merge("old"), notices=0 if recorded else 1)


# A recorded document reverted, then landed again (AC-draft-a47165-18).

AGAIN = X + "\nLanded again, with an edit.\n"


def reverted(fixture) -> None:
    """`text/4033-x.md` landed, recorded, then reverted with its retirement, the retirement recorded."""
    fixture.land({"text/4033-x.md": X})
    fixture.record()
    clone = fixture.of_branch(fixture.branch("revert", {"text/4033-x.md": None}))
    refused(fixture.check(clone), ("E-ENTRY-UNBOUND", "text/4033-x.md"))
    ran(fixture.tessr(clone, "retire", "RFC-4033", "--force"), "the revert's retirement")
    fixture.commit(clone, {}, message="retire it")
    fixture.world.git(clone, "push", "-q", "origin", "revert")
    passes(fixture.check_merge("revert"), notices=0)
    fixture.merge("revert")
    fixture.record()
    assert fixture.rows()[4033][0] == "retired"


def test_ac_draft_a47165_18_a_document_landed_again_is_led_back_to_its_number(world):
    fixture = given(world)
    reverted(fixture)
    [notice] = passes(fixture.check_merge(fixture.branch("again", {"text/4033-x.md": AGAIN})), notices=1)
    assert "RFC-4033 is retired" in notice and "once it has landed" in notice, notice
    assert "tessr ledger restore RFC-4033" in notice, notice
    fixture.merge("again")
    clone = fixture.on_main(fixture.a)
    ran(fixture.tessr(clone, "ledger", "restore", "RFC-4033"), "the restore the notice names")
    fixture.commit(clone, {}, message="restore it")
    world.git(clone, "push", "-q", "origin", "main")
    fixture.record()
    fixture.bound(4033, "text/4033-x.md")
    passes(fixture.check_main(), notices=0)


def test_ac_draft_a47165_18_another_document_at_a_retired_number_is_told_both_choices(world):
    """The recorded path decides: at any other one, a passed file would land with a number another document has."""
    fixture = given(world)
    reverted(fixture)
    [finding] = refused(fixture.check_merge(fixture.branch("another", {"text/4033-other.md": PLAIN})),
                        (TAKEN, "text/4033-other.md"))
    assert "if it is RFC-4033, put it back at text/4033-x.md" in finding.next, finding
    assert "git mv text/4033-other.md text/<number>-other.md" in finding.next, finding


def test_ac_draft_a47165_18_another_document_at_the_retired_path_is_told_to_take_its_own_number(world):
    fixture = given(world)
    reverted(fixture)
    [notice] = passes(fixture.check_merge(fixture.branch("same-path", {"text/4033-x.md": PLAIN})), notices=1)
    assert "tessr ledger restore RFC-4033" in notice, notice
    assert "if it is another, rename it to the number it was given" in notice, notice
