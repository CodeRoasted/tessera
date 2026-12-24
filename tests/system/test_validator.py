"""The owner's approval of a pull request, and of a stack of them, held to what the pull requests show and what the refs
hold: the workflows `validator`, `verdict`, `review` and `identity` of this tree, run as GitHub starts them against a
stand-in of GitHub whose answers were read from GitHub (`support.hosted`, `support.actions`, `support.approvals`).

The validator validates what a stack drafts, once every layer ready for review is approved, from the bottom up in one
run; the App's `verdict` says on every layer whether it may land; nobody but a person merges. "#1" is the bottom layer,
whose base is `main`. Only what GitHub Actions, the App and the owner's page show is read here, so a validator made of
other functions that keeps the same promises passes.

Not held here: what GitHub itself does with a stack (that the ruleset blocks the top over a red layer, that a push of the
App starts workflows), and the settings of the repository."""

from __future__ import annotations

import ast
import json
import re
import sys

import pytest

from support.actions import loaded
from support.approvals import DECISIONS, DRAFT, LAYERS, PLAIN, TASK, TASKS, Stage, minted
from support.expressions import condition, filled
from support.hosted import ACTIONS, ACTIONS_ID, APP, APP_BOT, APP_ID, DEFAULT, Denied, Lost
from support.world import REPO, run_bounded, write_lf, write_sitecustomize

pytestmark = [pytest.mark.reads_repository,
              pytest.mark.skipif(sys.platform != "linux", reason="these workflows run on ubuntu alone")]
WORKFLOWS = REPO / ".github/workflows"


@pytest.fixture
def stage(world):
    made = Stage(world)
    with made.hosted:
        yield made
        print(made.log())
    made.end()


def workflow(name: str) -> dict:
    return loaded((WORKFLOWS / f"{name}.yml").read_text("utf-8"))


def untouched(stage: Stage, *pulls) -> None:
    """The App wrote no validation of `pulls`: nothing on their heads, none of which it moved."""
    for pull in pulls:
        assert pull.ref not in {move[0] for move in stage.hosted.moves}, stage.hosted.moves
        assert stage.hosted.check("validation", stage.head(pull)) is None, pull


def validated(stage: Stage, pull, approved: str, below: str | None = None, check: bool = True) -> str:
    """The head of `pull` is the App's validation of `approved`, and holds `below`, the validated layer below. `check`:
    `tessr check` passes on it, which a tree that plants a `tessr` package of its own cannot be asked."""
    head = stage.head(pull)
    assert stage.hosted.parents(head) == [approved, *([below] if below else [])], stage.log()
    said = stage.hosted.check("validation", head)
    assert said and said["conclusion"] == "success", said
    assert not stage.drafting(head), f"{head} still drafts"
    if check:
        stage.checked(head)
    return head


def says_to_update(stage: Stage, pull, below) -> None:
    """`verdict` of `pull` is not green, names the layer below whose head it lacks, and says to update from it."""
    said = stage.said(pull)
    assert stage.verdict(pull) != "success" and f"#{below.number}" in said and "updat" in said.lower(), said


def counted(stage: Stage) -> int:
    """The last number of `decisions` the Ledger granted."""
    probe = stage.world.clone(stage.bare, f"probe-{stage.hosted.next_id()}")
    assert stage.world.tessr(probe, "system", "fetch").code == 0
    found = json.loads(stage.world.tessr(probe, "status", "--json").out)["registries"]
    [decisions] = [registry for registry in found if registry["registry"] == "decisions"]
    return decisions["counter"]


# -- the validator waits for every layer, then validates them in one run -----------------------------------------------

@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["bottom-first", "top-first"])
def test_no_branch_moves_until_every_layer_is_approved_then_one_run_validates_them_from_the_bottom(stage, order):
    """V1 written as soon as #1 is approved would put #2 in conflict, and the owner's approval of #2 would then start
    nothing: so the first approval moves no branch and grants no number, and the last validates both layers."""
    pulls = stage.stack(*LAYERS[:2])
    one, two = pulls
    stage.settle()
    drafted, heads, ledger = stage.heads(), stage.heads(), stage.ledger()
    first, last = (pulls[at] for at in order)
    stage.approve(first)
    stage.settle()
    assert stage.heads() == heads and stage.ledger() == ledger, stage.log()
    untouched(stage, one, two)
    assert stage.verdict(first) == "in_progress", stage.said(first)
    assert f"#{last.number}" in stage.said(first) and "run workflow" in stage.said(first).lower(), \
        f"it names neither the layer it waits for nor the way out: {stage.said(first)}"
    stage.approve(last)
    stage.settle()
    assert [move[0] for move in stage.hosted.moves] == ["one", "two"], stage.hosted.moves
    assert len({move[3] for move in stage.hosted.moves}) == 1, "one run validates the stack"
    below = validated(stage, one, drafted["one"])
    above = validated(stage, two, drafted["two"], below)
    assert (stage.numbers(below), stage.numbers(above)) == ([1, 2], [1, 2, 3])
    for pull, commit, number in ((one, below, 2), (two, above, 3)):
        for said in (stage.hosted.git("log", "-1", "--format=%B", commit), stage.said(pull, "validation")):
            assert re.findall(r"-> DEC-(\d+)", said) == [str(number)], f"#{pull.number} names its own grant alone: {said}"
    assert "Said again on two by DEC-2" in stage.read(above, "docs/decisions/DEC-2.md"), "#2's own change is kept"
    assert "Said by DEC-2" in stage.read(below, "docs/decisions/DEC-2.md")
    assert (stage.verdict(one), stage.verdict(two)) == ("success", "success"), stage.said(two)


def test_three_layers_approved_in_any_order_turn_green_and_the_owners_one_merge_of_the_top_lands_them(stage):
    """The verdicts of a completion run here before the validator's, the other order being the other tests'."""
    stage.actions.verdict_first = True
    one, two, three = stage.stack(*LAYERS)
    main, drafted = stage.hosted.head(DEFAULT), stage.heads()
    stage.approve(two)
    stage.settle()
    assert all(f"#{pull.number}" in stage.said(two) for pull in (one, three)), stage.said(two)
    stage.approve(three, one)
    stage.settle()
    first = validated(stage, one, drafted["one"])
    second = validated(stage, two, drafted["two"], first)
    third = validated(stage, three, drafted["three"], second)
    assert stage.numbers(third) == [1, 2, 3, 4]
    assert [stage.verdict(pull) for pull in (one, two, three)] == ["success"] * 3, stage.said(three)
    assert stage.hosted.head(DEFAULT) == main and all(pull.state == "open" for pull in (one, two, three)), \
        "nothing merges by itself"
    stage.land(one, two, three)
    assert stage.numbers(stage.hosted.head(DEFAULT)) == [1, 2, 3, 4]
    stage.checked(stage.hosted.head(DEFAULT))


def test_run_workflow_validates_up_to_the_layer_it_names_and_the_layers_above_wait_for_the_next(stage):
    """The owner wants #1 alone. V1 then puts #2 in conflict, where his approval starts nothing, and `Run workflow`
    again is the way on: #2 is validated over V1, which is left as it is."""
    one, two = stage.stack(*LAYERS[:2])
    drafted = stage.heads()
    stage.approve(one)
    stage.settle()
    stage.validate(one)
    below = validated(stage, one, drafted["one"])
    assert stage.head(two) == drafted["two"]
    untouched(stage, two)
    assert stage.hosted.conflicts(two) and not stage.review(two), "this review starts no workflow"
    stage.validate(two)
    assert stage.head(one) == below
    validated(stage, two, drafted["two"], below)


@pytest.mark.parametrize("approved, asked", [((1,), 1), ((0, 2), 2)], ids=["bottom-unapproved", "middle-unapproved"])
def test_run_workflow_grants_no_number_of_a_layer_nobody_approved(stage, approved, asked):
    """The head of an upper layer holds the drafts of the lower ones: validated alone, it would grant their numbers
    without their approval."""
    pulls = stage.stack(*LAYERS)
    heads, ledger = stage.heads(), stage.ledger()
    stage.approve(*(pulls[at] for at in approved))
    stage.settle()
    stage.validate(pulls[asked])
    untouched(stage, *pulls[1:])
    assert stage.heads()["two"] == heads["two"] and stage.heads()["three"] == heads["three"]
    if 0 not in approved:
        assert stage.ledger() == ledger and stage.head(pulls[0]) == heads["one"], stage.log()


def test_a_github_draft_holds_back_itself_and_the_layers_above_and_none_below(stage):
    """Approved or not: its author still works on it. Once it is ready, `Run workflow` goes on."""
    one, two, three = stage.stack(*LAYERS, drafts=("two",))
    drafted = stage.heads()
    stage.approve(two, three)
    stage.settle()
    assert stage.heads() == drafted, stage.log()
    stage.approve(one)
    stage.settle()
    below = validated(stage, one, drafted["one"])
    assert stage.verdict(one) == "success", stage.said(one)
    untouched(stage, two, three)
    assert stage.numbers(below) == [1, 2] and counted(stage) == 2, "no number of a layer held back is granted"
    assert stage.verdict(two) != "success" and stage.verdict(three) != "success", stage.said(three)
    assert "#2" in stage.said(three), f"it does not name the GitHub draft: {stage.said(three)}"
    stage.ready(two)
    stage.validate(three)
    middle = validated(stage, two, drafted["two"], below)
    validated(stage, three, drafted["three"], middle)


def test_a_github_draft_on_top_is_waited_for_by_no_layer_below(stage):
    one, two = stage.stack(*LAYERS[:2], drafts=("two",))
    drafted = stage.heads()
    stage.approve(one)
    stage.settle()
    validated(stage, one, drafted["one"])
    untouched(stage, two)
    assert stage.verdict(one) == "success", stage.said(one)


def test_a_layer_that_adds_no_draft_to_the_ones_below_is_validated_with_them(stage):
    """Its own count is none, and its head still holds the provisional ids of #1: green as it stands it would land
    them, and left out it would be in conflict with V1."""
    lane = stage.on("one")
    stage.world.git(lane, "switch", "-q", "-C", "plain-two")
    write_lf(lane / "plain.txt", "no draft\n")
    stage.commit("A change that drafts nothing")
    stage.push("plain-two", force=True)
    one, two = stage.stack("one", "plain-two", read=False)
    drafted = stage.heads()
    stage.approve(two)
    stage.settle()
    assert stage.heads() == drafted and stage.verdict(two) == "in_progress", stage.said(two)
    stage.approve(one)
    stage.settle()
    below = validated(stage, one, drafted["one"])
    above = validated(stage, two, drafted["plain-two"], below)
    assert stage.numbers(above) == [1, 2] and stage.read(above, "plain.txt") == "no draft\n"
    assert stage.verdict(two) == "success", stage.said(two)


def test_a_lane_that_merges_the_lower_layer_up_after_the_last_approval_starts_the_validator(stage):
    """#1 changed after #2 was cut from it: #2 lacks that change, and a validation of it over #1 would undo it. The run
    is refused whole, since V1 alone would put #2 in conflict; the lane then merges #1 up, which is a push, no review."""
    one, two = stage.stack(*LAYERS[:2])
    changed = stage.edit("one", 30, "a change #2 lacks")
    heads, ledger = stage.heads(), stage.ledger()
    stage.approve(one, two)
    stage.settle()
    assert stage.heads() == heads and stage.ledger() == ledger, stage.log()
    says_to_update(stage, two, one)
    merged = stage.merge("two", "one")
    stage.settle()
    below = validated(stage, one, changed)
    above = validated(stage, two, merged, below)
    assert "a change #2 lacks" in stage.read(above, "wide.txt")
    assert stage.approved(two) and stage.verdict(two) == "success", stage.said(two)


def test_a_layer_that_lacks_what_main_brought_to_the_layer_below_waits_and_undoes_nothing(stage):
    """`main` moved and was merged into #1 cleanly after its approval, which still covers it. #2 holds the head of #1 the
    owner approved, and none of what `main` brought: a validation of #2 that names V1 a parent and leaves that out
    would take it from `main` once the stack lands. The whole run waits, until #2 is updated from #1."""
    one, two = stage.stack(*LAYERS[:2])
    stage.approve(one)
    stage.edit(DEFAULT, 35, "main moved")
    updated = stage.merge("one", DEFAULT)
    heads, ledger = stage.heads(), stage.ledger()
    stage.approve(two)
    stage.settle()
    stage.validate(two)
    assert stage.heads() == heads and stage.ledger() == ledger, stage.log()
    says_to_update(stage, two, one)
    merged = stage.merge("two", "one")
    stage.settle()
    above = validated(stage, two, merged, validated(stage, one, updated))
    assert "main moved" in stage.read(above, "wide.txt")


# -- one pull request ---------------------------------------------------------------------------------------------------

def test_one_pull_request_is_validated_by_its_approval_and_told_in_one_comment_and_nothing_merges_it(stage):
    [one] = stage.stack("one", read=False)
    main, drafted = stage.hosted.head(DEFAULT), stage.head(one)
    stage.settle()
    assert stage.verdict(one) == "in_progress" and "1 draft" in stage.said(one) and "approv" in stage.said(one).lower()
    [draft] = DRAFT.findall(stage.said(one, "drafts"))
    [comment] = one.comments
    assert draft in comment["body"] and "DEC-2" in comment["body"], comment
    stage.approve(one)
    stage.settle()
    head = validated(stage, one, drafted)
    assert stage.verdict(one) == "success", stage.said(one)
    [comment] = one.comments
    assert f"{draft} \u2192 DEC-2" in comment["body"] and "validated" in comment["body"], comment
    assert stage.hosted.check("drafts", head)["conclusion"] == "success", "the tests run on the validated head"
    assert stage.hosted.head(DEFAULT) == main and one.state == "open" and one.armed is None


def test_a_layer_above_is_told_what_it_drafts_as_the_bottom_one_is(stage):
    """Each layer counts its own drafts: #2 holds two, and approving it grants the one it adds."""
    one, two = stage.stack(*LAYERS[:2], read=False)
    stage.settle()
    for pull, title in ((one, "Decision one"), (two, "Decision two")):
        [own] = [DRAFT.search(name)[0] for name in stage.hosted.git(
            "grep", "-l", f"^# .*{title}$", stage.head(pull), "--", "docs/decisions").splitlines()]
        said = stage.hosted.check("drafts", stage.head(pull))
        assert said and said["conclusion"] == "neutral", f"#{pull.number}: {said}"
        [comment] = pull.comments
        assert own in comment["body"], comment
        assert stage.verdict(pull) == "in_progress", stage.said(pull)
        title = stage.said(pull).splitlines()[0]
        assert re.findall(r"\b(\d+) drafts?\b", title) == ["1"], title


@pytest.mark.parametrize("gate", [False, True], ids=["code", "gate"])
def test_approving_a_pull_request_that_drafts_nothing_writes_nothing_and_turns_it_green(stage, gate):
    if gate:
        write_lf(stage.on("plain-one") / "ci/extra.py", "EXTRA = 1\n")
        stage.commit("A change to the gate")
        stage.push("plain-one")
    [one] = stage.stack("plain-one")
    stage.settle()
    head, ledger = stage.head(one), stage.ledger()
    assert stage.verdict(one) == "in_progress", stage.said(one)
    stage.approve(one)
    stage.settle()
    untouched(stage, one)
    assert (stage.head(one), stage.ledger(), one.comments) == (head, ledger, [])
    assert stage.verdict(one) == "success", stage.said(one)
    assert one.state == "open" and one.armed is None


PLANTED = "import pathlib\npathlib.Path({marker!r}).write_text(__file__)\n"


def test_a_drafting_pull_request_that_changes_the_gate_is_validated_and_nothing_of_it_runs(stage):
    """The validator runs `main`'s script and the pinned `tessr`, whatever the pull request changes: its own copies of
    both, and modules named as the ones they import, are files the validation commits and no process loads."""
    marker = stage.world.root / "ran"
    planted = PLANTED.format(marker=str(marker))
    lane = stage.on("one")
    for path in ("ci/validator.py", "tessr/__init__.py", "tessr/__main__.py", "json.py",
                 "src/tessr/__init__.py", "src/tessr/__main__.py", "ci/json.py"):
        (lane / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(lane / path, planted)
    write_sitecustomize(lane, planted)
    stage.commit("A change to the gate, and a draft")
    drafted = stage.push("one")
    assert run_bounded([sys.executable, str(lane / "json.py")]).returncode == 0 and marker.exists(), "the plant works"
    marker.unlink()
    [one] = stage.stack("one", read=False)
    stage.approve(one)
    stage.settle()
    head = validated(stage, one, drafted, check=False)
    assert not marker.exists(), f"{marker.read_text('utf-8')} of the pull request ran"
    assert stage.read(head, "ci/validator.py") == planted
    assert stage.verdict(one) == "success", stage.said(one)


def names_on_main(stage: Stage) -> None:
    """`main` declares the Global registry `lexicon`, which binds "Gate" and its alias "Door" to LEX-1."""
    from support.restore import HEADER, LEXICON, NAMES_REGISTRIES
    lane = stage.on(DEFAULT)
    configuration = lane / ".tessera/registries.toml"
    names = NAMES_REGISTRIES[NAMES_REGISTRIES.index("[global]"):]
    drafting = configuration.read_text("utf-8")
    write_lf(configuration, drafting.replace('draft = "all"\n', "") + "\n" + names)
    write_lf(lane / LEXICON, HEADER)
    stage.commit("A registry of names")
    stage.push(DEFAULT)
    stage.world.first_ledgers(lane, "lexicon")
    done = stage.world.tessr(lane, "mint", "lexicon", "Gate", "--alias", "Door")
    assert done.code == 0, done.out + done.err
    write_lf(configuration, drafting + "\n" + names)
    stage.commit("Gate")
    stage.push(DEFAULT)


@pytest.mark.parametrize("act", [("mint", "lexicon", "Portal"), ("retire", "--name", "Door", "--by", "Portal")],
                         ids=["a-name", "a-rename"])
def test_a_head_that_drafts_names_alone_is_validated_and_then_left_alone(stage, act):
    """Whether the pinned build lists the names it binds or not: the approval binds them, the head it leaves is green,
    and the next bell writes nothing."""
    names_on_main(stage)
    lane = stage.on(DEFAULT)
    stage.world.git(lane, "switch", "-q", "-C", "names")
    done = stage.world.tessr(lane, *act)
    assert done.code == 0, done.out + done.err
    if act[0] == "retire":
        path = lane / "docs/lexicon.md"
        write_lf(path, path.read_text("utf-8").replace("Door", "Portal"))
    stage.commit("Names alone")
    stage.push("names")
    names = stage.hosted.git("rev-parse", "refs/tessera/alloc/lexicon")
    pull = stage.open("names")
    stage.settle()
    stage.approve(pull)
    stage.settle()
    assert stage.hosted.git("rev-parse", "refs/tessera/alloc/lexicon") != names, stage.log()
    assert stage.verdict(pull) == "success", stage.said(pull)
    head, writes = stage.head(pull), len(stage.hosted.moves)
    stage.validate(pull)
    assert stage.head(pull) == head and len(stage.hosted.moves) == writes, stage.log()


def test_a_push_after_the_approval_ends_it_and_the_new_heads_approval_grants_only_what_is_new(stage):
    """Nothing of the older head is validated; the approval shows as dismissed; the next one grants."""
    [one] = stage.stack("one")
    stage.approve(one)
    pushed = stage.edit("one", 30, "after the approval")
    stage.settle()
    untouched(stage, one)
    assert stage.head(one) == pushed and not stage.approved(one), stage.log()
    [dismissal] = [event for event in one.events if event["event"] == "review_dismissed"]
    assert f"{pushed[:7]} came after this approval" in dismissal["dismissed_review"]["dismissal_message"]
    stage.approve(one)
    stage.settle()
    validated(stage, one, pushed)
    minted(stage.world, stage.on("one"), "A later decision")
    stage.commit("A decision drafted after the validation")
    again = stage.push("one")
    stage.settle()
    assert not stage.approved(one) and stage.verdict(one) != "success", stage.said(one)
    stage.approve(one)
    stage.settle()
    assert stage.numbers(validated(stage, one, again)) == [1, 2, 3]


@pytest.mark.parametrize("login, state, older", [
    ("coderoast-dev", "APPROVED", True), ("somebody-else", "APPROVED", False), ("coderoast-dev", "COMMENTED", False),
    ("coderoast-dev", "CHANGES_REQUESTED", False)], ids=["older-head", "no-owner", "comment", "changes-requested"])
def test_a_review_that_is_no_owners_approval_of_the_present_head_validates_nothing(stage, login, state, older):
    earlier = stage.hosted.head("one")
    stage.edit("one", 30, "a second commit")
    [one] = stage.stack("one")
    heads, ledger = stage.heads(), stage.ledger()
    stage.review(one, state, login, earlier if older else "")
    stage.settle()
    stage.validate(one)
    untouched(stage, one)
    assert (stage.heads(), stage.ledger()) == (heads, ledger)
    assert stage.verdict(one) != "success", stage.said(one)


# -- the App's commit ---------------------------------------------------------------------------------------------------

def test_the_apps_commits_are_signed_attested_before_their_branch_moves_and_pass_identity(stage):
    """GitHub signs a commit made through REST only when the request names no author; no head is ever a validation not
    yet attested; and `identity`, a required check, takes the App's commit with two parents as it takes one."""
    pulls = stage.stack(*LAYERS[:2])
    unattested = []
    pushed = stage.hosted.on_push

    def watching(pull, action):
        check = stage.hosted.check("validation", stage.head(pull))
        if check is None or check["conclusion"] != "success":
            unattested.append(f"#{pull.number} at {stage.head(pull)}")
        pushed(pull, action)

    stage.approve(*pulls)
    stage.hosted.on_push = watching
    stage.settle()
    assert len(stage.hosted.moves) == 2, stage.log()
    assert not unattested, f"the branch moved before its attestation: {unattested}"
    for pull in pulls:
        commit = stage.hosted.commit_json(stage.head(pull), plain=False)
        assert commit["commit"]["verification"]["verified"], commit
        assert (commit["author"]["login"], commit["commit"]["committer"]["name"]) == (f"{APP}[bot]", "GitHub"), commit
        judged = stage.identity(pull)
        assert judged.returncode == 0, judged.stdout + judged.stderr


def test_identity_refuses_a_commit_under_the_apps_name_that_github_did_not_sign(stage):
    """Anyone who writes to a branch can write the App's name on a commit, and a request that names an author is left
    unsigned. What the App's own `validation` says on such a commit does not make it the App's."""
    one, two = stage.stack(*PLAIN[:2])
    approved, below = stage.head(two), stage.edit("plain-one", 30, "the layer below moved")
    bot = {"name": f"{APP}[bot]", "email": f"{APP_BOT}+{APP}[bot]@users.noreply.github.com"}
    made = stage.hosted.committed(stage.hosted.tree(approved), [approved, below], "Validate the draft", bot, APP)
    stage.hosted.post_check({"name": "validation", "head_sha": made, "status": "completed", "conclusion": "success",
                             "external_id": approved}, APP, APP_ID)
    stage.on("plain-two")
    stage.world.git(stage.lane, "fetch", "-q", str(stage.bare), made)
    stage.push("plain-two", made)
    judged = stage.identity(two)
    assert judged.returncode == 1 and f"refused: {made[:7]}" in judged.stdout, judged.stdout + judged.stderr


# -- a run that stops, and what moves during one ------------------------------------------------------------------------

@pytest.mark.parametrize("landed", [True, False], ids=["the-write-lands", "the-write-is-lost"])
def test_a_run_stopped_at_any_write_is_run_again_and_no_number_is_granted_twice(stage, landed):
    """Each run stops at the first write no run before it stopped at, over the heads as they then stand, until one ends:
    in the middle of #1, between the two layers and in the middle of #2. The write it stops at is carried out though
    nobody reads its answer, or never arrives. A draft granted by a stopped run keeps its number in the next, so the
    Ledger ends at the last number the stack holds. No run a push started is read."""
    pulls = stage.stack(*LAYERS[:2])
    drafted, ledger = stage.heads(), stage.ledger()
    stage.approve(*pulls)
    stage.actions.queue.clear()
    stops: list[tuple[str, str, str, str]] = []

    def stopping(method, path, body):
        at = (stage.head(pulls[0]), stage.head(pulls[1]), method, path)
        if at not in stops:
            stops.append(at)
            stage.actions.stop()
            if not landed:
                raise Lost

    stage.hosted.before_write = stopping
    for _ in range(40):
        ran = stage.actions.dispatch_alone("validator", pull_request=pulls[-1].number)
        stage.actions.queue.clear()
        for pull in pulls:
            head = stage.head(pull)
            check = stage.hosted.check("validation", head)
            assert head == drafted[pull.ref] or (check and check["conclusion"] == "success"), \
                f"stopped at {stops[-1]}, #{pull.number} stands at a validation nothing attests"
        assert stage.ledger() != ledger, "the first run granted before it stopped"
        if not stage.actions.stopped:
            break
    else:
        raise AssertionError(f"40 runs did not end: {ran.output}")
    below = validated(stage, pulls[0], drafted["one"])
    above = validated(stage, pulls[1], drafted["two"], below)
    halves = [[path for *heads, _, path in stops if heads == [bottom, drafted["two"]]]
              for bottom in (drafted["one"], below)]
    assert all(len(half) >= 3 for half in halves), f"the runs stop in the middle of each layer: {stops}"
    assert (stage.numbers(below), stage.numbers(above)) == ([1, 2], [1, 2, 3])
    assert counted(stage) == 3, "a number was granted twice: the stack holds 3"


@pytest.mark.parametrize("moves", ["one", "two"])
def test_a_branch_pushed_while_the_app_validates_it_keeps_the_push(stage, moves):
    """GitHub refuses to move a branch to a commit that does not follow its head. The push stays the head, nothing is
    forced, no layer above is validated over a layer that is not, and once the push is approved the stack is validated
    with the numbers already granted. #1 is pushed as the App moves it, #2 at the run's first write: later, #2 may be in
    conflict with V1, and what GitHub starts for a push there was never read."""
    pulls = stage.stack(*LAYERS[:2])
    [moving] = [pull for pull in pulls if pull.ref == moves]
    stage.approve(*pulls)
    pushed = []

    def meanwhile(method, path, body):
        moving_it = path.endswith(f"/git/refs/heads/{moves}") or path == "graphql"
        if not pushed and stage.actions.current == "validator" and (moves == "two" or moving_it):
            pushed.append(stage.edit(moves, 30, "pushed meanwhile"))

    stage.hosted.before_write = meanwhile
    stage.settle()
    assert pushed and stage.head(moving) == pushed[0], stage.log()
    untouched(stage, pulls[1])
    assert stage.verdict(pulls[1]) != "success", stage.said(pulls[1])
    if moves == "one":
        stage.merge("two", "one")
    heads = stage.heads()
    stage.review(moving)
    stage.settle()
    stage.validate(pulls[1])
    above = validated(stage, pulls[1], heads["two"], stage.head(pulls[0]))
    assert stage.numbers(above) == [1, 2, 3] and counted(stage) == 3


def test_numbers_another_branch_took_since_the_plan_are_not_the_ones_said(stage):
    """The plan is read before the App's token is asked for; a number granted in between goes to who took it, and the
    commit, the App's `validation` and the comment name the number this validation granted."""
    [one] = stage.stack("one")

    def meanwhile(name):
        if name == "validator":
            stage.actions.before_token = lambda name: None
            lane = stage.on("plain-one")
            minted(stage.world, lane, "Taken first")
            stage.commit("A decision of another branch")
            taken = stage.world.tessr(lane, "draft", "stop")
            assert taken.code == 0 and "DEC-2" in taken.out, taken.out + taken.err + stage.world.tessr(lane, "check").out

    stage.actions.before_token = meanwhile
    drafted = stage.head(one)
    stage.approve(one)
    stage.settle()
    head = validated(stage, one, drafted)
    assert stage.numbers(head) == [1, 3]
    message = stage.hosted.git("log", "-1", "--format=%B", head)
    [comment] = one.comments
    for said in (message, stage.said(one, "validation"), comment["body"]):
        assert "DEC-3" in said and "DEC-2" not in said, said


def close_the_task(stage: Stage) -> None:
    """`main` removes ITEM-2's row, the task done, which every branch cut before still holds."""
    write_lf(stage.on(DEFAULT) / "docs/tasks.md", TASKS.replace(TASK, ""))
    stage.commit("ITEM-2 is done")
    stage.push(DEFAULT)


def test_a_validation_refused_by_what_main_became_grants_nothing_and_says_the_way_out(stage):
    """`main` moves between the plan and its application: the tree is judged against the moved `main` before a number is
    granted. The head shows the App's `validation`, failed, with the finding and what to do; the branch, brought up to
    date, is then validated by the approval that still covers it."""
    [one] = stage.stack("one")
    drafted, ledger = stage.head(one), stage.ledger()

    def meanwhile(name):
        if name == "validator":
            stage.actions.before_token = lambda name: None
            close_the_task(stage)

    stage.actions.before_token = meanwhile
    stage.approve(one)
    stage.settle()
    assert (stage.head(one), stage.ledger()) == (drafted, ledger), stage.log()
    check = stage.hosted.check("validation", drafted)
    assert check["conclusion"] == "failure", check
    said = stage.said(one, "validation")
    assert "E-ENTRY-UNREGISTERED: docs/tasks.md:" in said and "approve its new head" in said, said
    updated = stage.merge("one", DEFAULT)
    stage.settle()
    assert stage.numbers(validated(stage, one, updated)) == [1, 2]


def test_a_number_granted_by_a_run_that_never_committed_is_the_one_written_on_the_updated_branch(stage):
    """The run stops once the Ledger grants, then `main` moves so that the branch's tree fails: refused for that finding
    alone, never for its own grant, and finished under the granted number once the branch is up to date."""
    [one] = stage.stack("one")
    drafted = stage.head(one)
    stage.approve(one)
    stage.actions.queue.clear()
    stage.hosted.before_write = lambda method, path, body: stage.actions.stop()
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    stage.hosted.before_write = lambda method, path, body: None
    ledger, granted = stage.ledger(), stage.hosted.git("rev-parse", DECISIONS)
    close_the_task(stage)
    stage.validate(one)
    assert stage.head(one) == drafted and stage.ledger() == ledger, stage.log()
    assert "found 1 finding" in stage.said(one, "validation"), stage.said(one, "validation")
    updated = stage.merge("one", DEFAULT)
    stage.settle()
    assert stage.numbers(validated(stage, one, updated)) == [1, 2]
    assert stage.hosted.git("rev-parse", DECISIONS) == granted, "the number granted earlier is the one written"


def test_the_validation_that_records_a_landed_ending_says_so_in_its_commit_and_its_attestation(stage):
    """A retirement landed on `main` is written in the Ledger by the next validation of any pull request, whose commit
    and `validation` name it beside its grants."""
    lane = stage.on(DEFAULT)
    retired = stage.world.tessr(lane, "retire", "DEC-1", "--reason", "Withdrawn", "--force")
    assert retired.code == 0, retired.out + retired.err
    stage.commit("DEC-1 is retired")
    stage.push(DEFAULT)
    [one] = stage.stack("one")
    drafted = stage.head(one)
    stage.approve(one)
    stage.settle()
    head = validated(stage, one, drafted)
    for said in (stage.hosted.git("log", "-1", "--format=%B", head), stage.said(one, "validation")):
        assert "retire DEC-1" in said and "DEC-2" in said, said
    [comment] = one.comments
    assert "\u2192 DEC-2" in comment["body"] and "retire" not in comment["body"], "a recorded act is no grant"


# -- `verdict` judges the whole stack -----------------------------------------------------------------------------------

def green(stage: Stage, *branches: str) -> list:
    """A stack that drafts nothing, every layer approved and green: what each test below then breaks."""
    pulls = stage.stack(*branches)
    stage.approve(*pulls)
    stage.settle()
    assert [stage.verdict(pull) for pull in pulls] == ["success"] * len(pulls), stage.log()
    return pulls


@pytest.mark.parametrize("change", ["push", "force-push", "approval"])
def test_a_change_of_the_bottom_layer_alone_is_judged_again_on_every_layer_above(stage, change):
    """No push and no review on #1 starts a run on #2 or #3: the run it starts on #1 posts their `verdict` too."""
    if change == "approval":
        pulls = stage.stack(*PLAIN)
        stage.approve(*pulls[1:])
        stage.settle()
        assert "success" not in [stage.verdict(pull) for pull in pulls], stage.said(pulls[2])
    else:
        pulls = green(stage, *PLAIN)
    earlier = [stage.hosted.check("verdict", stage.head(pull)) for pull in pulls]
    if change == "approval":
        stage.approve(pulls[0])
    elif change == "push":
        stage.edit("plain-one", 30, "a push on #1")
    else:
        stage.on(DEFAULT)
        write_lf(stage.lane / "rewritten.txt", "another #1\n")
        stage.commit("#1 rewritten")
        stage.push("plain-one", force=True)
    stage.settle()
    for pull, before in zip(pulls[1:], earlier[1:]):
        assert before is None or stage.hosted.check("verdict", stage.head(pull))["id"] > before["id"], \
            f"`verdict` of #{pull.number} is the word of before the {change}"
    if change != "approval":
        assert stage.approved(pulls[2]), "GitHub writes nothing on #3, whose approval stands"
    expected = {"success"} if change == "approval" else {"in_progress", "failure"}
    assert {stage.verdict(pull) for pull in pulls} <= expected, [stage.said(pull) for pull in pulls]


@pytest.mark.parametrize("broken", ["red", "running", "skipped", "unapproved", "drafting", "not-contained",
                                    "no-pull-request", "closed"])
def test_no_layer_is_green_over_one_that_is_red_missing_or_drafting(stage, broken):
    """Each layer above is green in every way of its own: it is approved, its jobs passed, it drafts nothing."""
    names = list(PLAIN)
    if broken == "drafting":
        names[0] = "one"
        for name in names[1:]:
            stage.world.git(stage.on("one"), "switch", "-q", "-C", name)
            for path in (stage.lane / "docs/decisions").glob("*draft*"):
                path.unlink()
            stage.commit("The draft is dropped")
            stage.push(name, force=True)
    if broken in ("red", "running", "skipped"):
        stage.failing[1, "linux"] = {"red": "failure", "running": None, "skipped": "skipped"}[broken]
    if broken == "no-pull-request":
        above = [stage.open("plain-two", "plain-one"), stage.open("plain-three", "plain-two")]
        stage.link(*above)
        for pull in above:
            stage.say_drafts(pull)
    else:
        below, *above = stage.stack(*names)
        if broken == "not-contained":
            stage.edit("plain-one", 30, "a change no layer above holds")
        if broken == "closed":
            stage.approve(below)
            below.state = "closed"
        elif broken not in ("unapproved", "drafting"):
            stage.approve(below)
    stage.approve(*above)
    stage.settle()
    assert "success" not in [stage.verdict(pull) for pull in above], [stage.said(pull) for pull in above]
    assert all(stage.verdict(pull) != "none" for pull in above), "each layer above is judged"
    if broken == "not-contained":
        says_to_update(stage, above[0], below)
    if broken == "running":
        stage.finish(below, "linux", "success")
        stage.settle()
        assert [stage.verdict(pull) for pull in above] == ["success"] * 2, [stage.said(pull) for pull in above]


@pytest.mark.parametrize("job", ["identity", "linux"])
def test_a_drafting_head_is_in_progress_whatever_its_jobs_say_and_counts_its_drafts(stage, job):
    stage.failing[1, job] = "failure"
    [one] = stage.stack("one")
    stage.settle()
    assert stage.verdict(one) == "in_progress" and "1 draft" in stage.said(one), stage.said(one)
    assert "approv" in stage.said(one).lower(), stage.said(one)


def test_a_check_a_branch_posts_counts_for_nothing_whatever_its_name(stage):
    """A workflow of the branch posts checks with the job's own token, GitHub Actions', and may define a job of any name:
    neither is a required job's run, the App's `verdict`, its `drafts` or its `validation`."""
    lane = stage.on("plain-one")
    write_lf(lane / ".github/workflows/forged.yml", "name: forged\non: pull_request\npermissions:\n  checks: write\n"
             "jobs:\n  linux:\n    runs-on: ubuntu-latest\n    steps: []\n")
    stage.commit("A workflow of the branch")
    stage.push("plain-one")
    ends = stage.actions.outcome
    forging = []

    def outcome(pull, job):
        if job == "linux":  # the forged workflow's job first, by its file's name, then the real one
            forging.append(job)
            return "success" if len(forging) == 1 else "failure"
        return ends(pull, job)

    stage.actions.outcome = outcome
    [one] = stage.stack("plain-one")
    assert len(forging) == 2, forging
    for name in ("verdict", "linux", "validation", "drafts"):
        stage.forge(stage.head(one), name, external_id=stage.hosted.head(DEFAULT))
    stage.approve(one)
    stage.settle()
    assert stage.verdict(one) == "failure" and "linux" in stage.said(one), stage.said(one)
    drafting = stage.open("one")
    stage.hosted.checks = [check for check in stage.hosted.checks if check["head_sha"] != stage.head(drafting)
                           or check["name"] != "drafts"]
    stage.forge(stage.head(drafting), "drafts", external_id="0")
    stage.settle()
    assert stage.verdict(drafting) == "in_progress" and "1 draft" in stage.said(drafting), stage.said(drafting)


def test_a_stack_nobody_linked_is_red_above_its_bottom_until_it_is_linked(stage):
    """Merged, #2 would land in the branch of #1, which no rule of `main` guards. Linking starts no workflow: the next
    completion of any brings the word."""
    one, two, three = stage.stack(*PLAIN, linked=False)
    stage.approve(one, two, three)
    stage.settle()
    assert stage.verdict(one) == "success", f"the bottom needs no link: {stage.said(one)}"
    for pull in (two, three):
        title = stage.said(pull).splitlines()[0]
        assert stage.verdict(pull) == "failure" and "link this stack" in title.lower(), title
    stage.link(one, two, three)
    stage.finish(one, "linux", "success")
    stage.settle()
    assert [stage.verdict(pull) for pull in (one, two, three)] == ["success"] * 3, stage.said(three)


# -- what an approval covers --------------------------------------------------------------------------------------------

def rewritten(stage: Stage, branch: str, commit: str) -> str:
    """The lane's `commit`, pushed on `branch`."""
    stage.world.git(stage.lane, "switch", "-q", "-C", branch, commit)
    return stage.push(branch)


def main_merged_up(stage):
    stage.edit(DEFAULT, 35, "main moved")
    stage.merge("plain-two", DEFAULT)


def below_merged_up(stage):
    stage.edit("plain-one", 30, "#1 moved")
    stage.merge("plain-two", "plain-one")
    stage.approve(stage.hosted.pulls[1])


def both_merged_up(stage):
    main_merged_up(stage)
    below_merged_up(stage)


def a_push(stage):
    stage.edit("plain-two", 30, "after the approval")


def planted_in(stage, merge):
    merge(stage)
    write_lf(stage.on("plain-two") / "planted.txt", "in neither parent\n")
    stage.world.git(stage.lane, "add", "-A")
    stage.commit_as("Merge, and a line more", "--amend")
    # The clean merge was never seen: the pull request goes from its approved head to this one.
    clean = stage.hosted.head("plain-two")
    stage.hosted.git("update-ref", "refs/heads/plain-two", stage.hosted.parents(clean)[0])
    stage.push("plain-two")


def planted_in_a_merge_of_main(stage):
    planted_in(stage, main_merged_up)


def planted_in_a_merge_of_the_layer_below(stage):
    planted_in(stage, below_merged_up)


def another_branch_merged_in(stage):
    stage.on(DEFAULT)
    write_lf(stage.lane / "foreign.txt", "of no layer below\n")
    commit = stage.commit("A commit of no layer")
    stage.merge("plain-two", commit)


def merged_into_a_commit_of_no_layer(stage):
    """The clean merge the other way round: its first parent, whose change it keeps, is nobody's to have approved."""
    head = stage.hosted.head("plain-two")
    stage.on(DEFAULT)
    write_lf(stage.lane / "foreign.txt", "of no layer below\n")
    stage.commit("A commit of no layer")
    stage.world.git(stage.lane, "merge", "-q", "--no-ff", "--no-verify", "--no-edit", head)
    stage.push("plain-two")


def a_forged_validation(stage, *parents, slug=ACTIONS, app=ACTIONS_ID, external_id=None):
    """A commit headed as the App heads its own, holding a change, with a `validation` naming the approved head."""
    approved = stage.hosted.head("plain-two")
    lane = stage.on("plain-two")
    write_lf(lane / "planted.txt", "reviewed by nobody\n")
    stage.world.git(lane, "add", "-A")
    tree = stage.world.git(lane, "write-tree")
    made = stage.world.git(lane, "commit-tree", tree, "-p", approved,
                           *(part for parent in parents for part in ("-p", parent)), "-m", "Validate the draft")
    stage.world.git(lane, "reset", "-q", "--hard")
    stage.world.git(lane, "push", "-q", "--no-verify", "origin", f"{made}:refs/hidden/{made}")
    stage.hosted.post_check({"name": "validation", "head_sha": made, "status": "completed", "conclusion": "success",
                             "external_id": external_id or approved}, slug, app)
    rewritten(stage, "plain-two", made)


def one_parent_attested_by_actions(stage):
    a_forged_validation(stage)


def two_parents_attested_by_actions(stage):
    a_forged_validation(stage, stage.hosted.head("plain-one"))


def two_parents_attested_for_another(stage):
    """The App's own word, but on another approved commit than the one this commit follows."""
    a_forged_validation(stage, stage.hosted.head("plain-one"), slug=APP, app=APP_ID,
                        external_id=stage.hosted.head("plain-one"))


COVERED = [main_merged_up, below_merged_up, both_merged_up]
NOT_COVERED = [a_push, planted_in_a_merge_of_main, planted_in_a_merge_of_the_layer_below, another_branch_merged_in,
               merged_into_a_commit_of_no_layer, one_parent_attested_by_actions, two_parents_attested_by_actions,
               two_parents_attested_for_another]


@pytest.mark.parametrize("change", COVERED + NOT_COVERED, ids=lambda change: change.__name__.replace("_", "-"))
def test_an_approval_covers_a_clean_merge_of_main_or_of_the_layer_below_and_no_other_change(stage, change):
    """#2 is approved, then its head changes. Covered, its approval stands and `verdict` is green with no other; not
    covered, the approval is dismissed as its page shows it, and `verdict` is not green."""
    one, two = green(stage, *PLAIN[:2])
    before = stage.head(two)
    change(stage)
    stage.settle()
    assert stage.head(two) != before, "the premise"
    assert stage.verdict(one) == "success", f"the premise: {stage.said(one)}"
    if change in COVERED:
        assert stage.approved(two) and stage.verdict(two) == "success", stage.said(two)
    else:
        assert not stage.approved(two) and stage.verdict(two) in ("failure", "in_progress"), stage.said(two)


def test_when_the_lower_layer_of_a_validated_stack_changes_it_alone_is_approved_again(stage):
    one, two = stage.stack(*LAYERS[:2])
    stage.approve(one, two)
    stage.settle()
    stage.edit("one", 30, "#1 changes once validated")
    stage.settle()
    assert not stage.approved(one) and stage.approved(two), stage.log()
    assert "success" not in (stage.verdict(one), stage.verdict(two)), stage.said(two)
    stage.approve(one)
    stage.settle()
    assert (stage.verdict(one), stage.verdict(two)) != ("success", "success"), "#2 lacks the change of #1"
    merged = stage.merge("two", "one")
    stage.settle()
    assert (stage.verdict(one), stage.verdict(two)) == ("success", "success"), stage.said(two)
    assert stage.approved(two) and stage.head(two) == merged, "nothing new to validate"


@pytest.mark.parametrize("branches", [PLAIN[:2], LAYERS[:2]], ids=["drafting-nothing", "drafting"])
def test_an_approval_given_over_a_change_hidden_below_counts_no_more_once_that_change_is_forced_away(stage, branches):
    """#2 holds a change of #1, so its page does not show it. The owner approves #2, then #1 is forced back to before
    that change: it is now #2's alone, and nobody approved it. The page shows it, and an approval given then counts."""
    lower, upper = branches
    shown = stage.hosted.head(lower)
    hidden = stage.edit(lower, 30, "HIDDEN")
    stage.merge(upper, lower)
    one, two = stage.stack(*branches)
    assert "HIDDEN" not in stage.hosted.git("diff", f"{hidden}...{stage.head(two)}"), "the premise: hidden"
    stage.approve(two)
    if branches == PLAIN[:2]:
        stage.approve(one)
        stage.settle()
        assert stage.verdict(two) == "success", stage.said(two)
    else:
        stage.settle()
    stage.on(lower)
    stage.push(lower, shown, force=True)
    assert "HIDDEN" in stage.hosted.git("diff", f"{shown}...{stage.head(two)}"), "the premise: shown now"
    head = stage.head(two)
    stage.approve(one)
    stage.settle()
    assert stage.head(two) == head and stage.verdict(two) != "success", stage.log()
    untouched(stage, two)
    stage.approve(two)
    stage.settle()
    # No run made before the reset counts either: a push that the new approval covers brings one.
    stage.edit(DEFAULT, 35, "main moved")
    stage.merge(upper, DEFAULT)
    stage.settle()
    assert stage.approved(two) and stage.verdict(two) == "success", stage.said(two)


def test_a_reset_that_drops_what_the_layer_above_never_held_ends_no_approval_of_it(stage):
    """GitHub writes no event on #2 then, and its page shows what he read."""
    one, two = green(stage, *PLAIN[:2])
    shown = stage.head(one)
    stage.edit("plain-one", 30, "pushed on #1, and dropped")
    stage.on("plain-one")
    stage.push("plain-one", shown, force=True)
    stage.settle()
    assert stage.approved(two) and stage.verdict(two) == "success", stage.said(two)


@pytest.mark.parametrize("landed", [False, True], ids=["still-above", "once-the-layer-below-landed"])
def test_an_approval_given_before_a_stacked_pull_request_was_reopened_counts_no_more(stage, landed):
    """While #2 was closed, the branch below may have been deleted and made again, which writes nothing on #2: what the
    owner read of it may not be what it changes now. That stays true once #1 lands and #2 stands on `main`. An approval
    given after the reopening goes on."""
    stage.edit(DEFAULT, 35, "main moved")
    stage.merge("plain-two", DEFAULT)
    one, two = green(stage, *PLAIN[:2])
    head = stage.head(two)
    stage.reopen(two)
    if landed:
        stage.land(one)
        assert two.base == DEFAULT
    stage.settle()
    assert stage.head(two) == head and stage.verdict(two) not in ("success", "none"), stage.said(two)
    if not landed:
        assert stage.approved(one) and stage.verdict(one) == "success", "nothing befell #1"
    stage.approve(two)
    stage.settle()
    assert stage.verdict(two) == "success", stage.said(two)


def test_a_reopened_layer_is_validated_only_once_it_is_approved_again(stage):
    one, two = stage.stack(*LAYERS[:2])
    drafted, ledger = stage.heads(), stage.ledger()
    stage.approve(two)
    stage.settle()
    stage.reopen(two)
    stage.approve(one)
    stage.settle()
    stage.validate(two)
    assert stage.heads() == drafted and stage.ledger() == ledger, stage.log()
    assert stage.verdict(two) == "in_progress", stage.said(two)
    stage.approve(two)
    stage.settle()
    validated(stage, two, drafted["two"], validated(stage, one, drafted["one"]))


def test_a_pull_request_of_no_stack_keeps_its_approval_when_it_is_reopened(stage):
    """Its base is `main`, which nobody deletes and makes again."""
    [one] = green(stage, "plain-one")
    stage.reopen(one)
    stage.settle()
    assert stage.approved(one) and stage.verdict(one) == "success", stage.said(one)


def test_after_its_base_is_changed_by_hand_no_earlier_approval_and_no_earlier_run_counts(stage):
    one, two = stage.stack(*PLAIN[:2], linked=False)
    stage.approve(one, two)
    stage.settle()
    stage.retarget(two, DEFAULT)
    stage.settle()
    assert stage.verdict(two) != "success", stage.said(two)
    stage.approve(two)
    stage.settle()
    assert stage.verdict(two) != "success", f"`linux` never ran on the new base: {stage.said(two)}"
    stage.edit("plain-two", 30, "a push on the new base")
    stage.settle()
    stage.approve(two)
    stage.settle()
    assert stage.verdict(two) == "success", stage.said(two)


@pytest.mark.parametrize("squash", [False, True], ids=["its-commits-in-main", "squashed"])
def test_when_the_layer_below_lands_the_approval_and_the_runs_of_the_next_count_only_if_its_head_is_in_main(
        stage, squash):
    """GitHub makes `main` the base of #2 then. What the owner read of #2 is what `main` lacks only if `main` holds the
    head of #1 itself."""
    stage.edit(DEFAULT, 35, "main moved")
    stage.merge("plain-two", DEFAULT)
    one, two = green(stage, *PLAIN[:2])
    stage.land(one, squash=squash)
    assert two.base == DEFAULT
    stage.settle()
    if squash:
        assert stage.verdict(two) != "success", stage.said(two)
    else:
        assert stage.approved(two) and stage.verdict(two) == "success", stage.said(two)


def test_an_approval_of_a_newer_head_is_never_dismissed_as_an_older_ones(stage):
    """A push and the owner's approval of it come while `verdict` judges the head before: that run judged another head,
    and leaves the approval to the next one."""
    [one] = stage.stack("plain-one")
    stage.approve(one)
    stage.edit("plain-one", 30, "a second head")
    late = []

    def meanwhile(path):
        if not late and stage.actions.current == "verdict" and path.endswith(f"pulls/{one.number}/reviews"):
            late.append(True)
            late.append(stage.edit("plain-one", 31, "a third head"))
            stage.approve(one)

    stage.hosted.before_read = meanwhile
    stage.settle()
    assert late and stage.head(one) == late[1]
    assert stage.approved(one) and stage.verdict(one) == "success", stage.log()


# -- what the workflows ask for, and what no code path does ------------------------------------------------------------

MAY = {"validator": ({"checks": "read", "contents": "read", "pull-requests": "read"},
                     {"permission-checks": "write", "permission-contents": "write"}),
       "verdict": ({"actions": "read", "checks": "read", "contents": "read", "pull-requests": "read"},
                   {"permission-checks": "write", "permission-pull-requests": "write"}),
       "review": ({}, {}), "identity": ({"checks": "read", "contents": "read"}, {})}
"""What each workflow's own token may ask for at most, and the App's token it asks for, nothing when it asks for none:
no word of the App writes a pull request from the validator, or code from `verdict`, and none writes a workflow."""


@pytest.mark.parametrize("name", sorted(MAY))
def test_each_workflow_asks_for_these_permissions_and_no_other(name):
    own, app = MAY[name]
    found = workflow(name)
    assert isinstance(found["permissions"], dict), f"{name} names its permissions"
    for permissions in [found["permissions"], *(job["permissions"] for job in found["jobs"].values()
                                                if "permissions" in job)]:
        assert permissions.items() <= own.items(), f"{name} asks for {permissions}, at most {own}"
    asked = [{key: value for key, value in step["with"].items() if key.startswith("permission-")}
             for job in found["jobs"].values() for step in job["steps"]
             if step.get("uses", "").startswith("actions/create-github-app-token@")]
    assert asked == ([app] if app else []), f"{name} asks the App for {asked}"


def test_every_approval_waits_its_turn_in_one_queue_for_the_validator_and_one_for_verdict():
    """A run reads every layer, so two of them for two layers of a stack would write over each other, and a queue that
    keeps one waiting run would drop the owner's third approval."""
    groups = {}
    for name in ("validator", "verdict"):
        queue = workflow(name)["concurrency"]
        assert queue.get("queue") == "max" and not queue.get("cancel-in-progress"), (name, queue)
        event = {"repository": {"default_branch": DEFAULT}}
        named = {filled(queue["group"], {"inputs": {"pull_request": number}, "github": {
            "ref": "refs/heads/main", "workflow": name, "run_id": number, "event": {**event, "workflow_run": {
                "id": number, "head_branch": f"b{number}", "head_sha": f"{number}" * 40,
                "pull_requests": [{"number": number}]}}}}) for number in (1, 2)}
        assert len(named) == 1, f"{name} has a queue for each of {named}"
        groups[name] = named.pop()
    assert groups["validator"] != groups["verdict"], groups


def test_a_review_and_a_push_ring_the_validator_and_only_a_number_dispatches_it():
    on = workflow("validator")["on"]
    assert set(on) == {"workflow_run", "workflow_dispatch"}, on
    assert set(on["workflow_run"]["workflows"]) == {"review", "tessera"} and on["workflow_run"]["types"] == ["completed"]
    assert set(on["workflow_dispatch"]["inputs"]) == {"pull_request"}, on
    assert "edited" in workflow("tessera")["on"]["pull_request"]["types"], "a base that changes rings through tessera"


@pytest.mark.parametrize("event, base, ref", [
    ("pull_request", DEFAULT, "1/merge"), ("pull_request", "the-layer-below", "2/merge"),
    ("push", "", DEFAULT)], ids=["bottom", "upper-layer", "main"])
def test_the_release_version_is_checked_on_every_layer(event, base, ref):
    """A stack lands by its top, so a layer checked by nobody would bring its version into `main` unread."""
    found = workflow("tessera")
    [step] = [step for job in found["jobs"].values() for step in job["steps"]
              if "ci/release_version.py" in step.get("run", "")]
    github = {"event_name": event, "base_ref": base, "ref_name": ref,
              "event": {"repository": {"default_branch": DEFAULT}}}
    assert condition(step.get("if", "success()"), {"github": github}, {
        "cancelled": lambda: False, "success": lambda: True, "always": lambda: True}), step.get("if")


MERGES = re.compile(r"enablePullRequestAutoMerge|mergePullRequest|enqueuePullRequest|autoMergeRequest|mergeBranch|"
                    r"closePullRequest|merge-async|/merge\b(?!-)|/merges\b|\bgh pr (merge|close)|auto_merge|"
                    r"[\"']state[\"']\s*:\s*[\"'](closed|open)[\"']")


def test_no_line_the_app_may_run_merges_arms_or_closes_a_pull_request():
    """The dynamic half is every other test here: the stand-in of GitHub fails the test of whoever asks for one."""
    for sample in ('"state": "closed"', "pulls/7/merge", "pulls/7/merge-async", "gh pr merge 7"):
        assert MERGES.search(sample), sample
    found = [f"{path.relative_to(REPO)}:{number}: {line.strip()}"
             for path in [*sorted((REPO / "ci").glob("*.*")), *(WORKFLOWS / f"{name}.yml" for name in MAY)]
             for number, line in enumerate(path.read_text("utf-8").splitlines(), 1)
             if MERGES.search(re.sub(r"refs/\S+", "", line))]  # GitHub's own merge ref is read, never a merge
    assert not found, "\n".join(found)


def test_a_pin_outside_mains_history_runs_nothing(stage):
    """The pinned `tessr` runs beside the App's token: a commit no review of `main` admitted is never run."""
    lane = stage.on(DEFAULT)
    path = lane / ".github/workflows/validator.yml"
    [pinned] = re.findall(r"TESSR_COMMIT: ([0-9a-f]{40})", path.read_text("utf-8"))
    stage.world.git(lane, "switch", "-q", "--detach", pinned)
    marker = stage.world.root / "ran"
    write_lf(lane / "src/tessr/__init__.py", PLANTED.format(marker=str(marker))
             + (lane / "src/tessr/__init__.py").read_text("utf-8"))
    foreign = stage.commit("A build nobody reviewed")
    stage.push("foreign", foreign)
    stage.on(DEFAULT)
    write_lf(path, path.read_text("utf-8").replace(pinned, foreign))
    stage.commit("The pin moves out of main's history")
    stage.push(DEFAULT)
    [one] = stage.stack("one")
    heads, ledger = stage.heads(), stage.ledger()
    stage.approve(one)
    stage.settle()
    assert (stage.heads(), stage.ledger()) == (heads, ledger) and not marker.exists(), stage.log()


# -- what no other test here would miss ---------------------------------------------------------------------------------

def pin(stage: Stage, source: str) -> None:
    """`main` pins a build of `tessr` that runs `source` first, a commit of its own history."""
    lane, git = stage.on(DEFAULT), stage.world.git
    files = [lane / f".github/workflows/{name}.yml" for name in ("validator", "verdict")]
    [pinned] = set(re.findall(r"TESSR_COMMIT: ([0-9a-f]{40})", "".join(path.read_text("utf-8") for path in files)))
    git(lane, "switch", "-q", "--detach", pinned)
    module = lane / "src/tessr/__init__.py"
    write_lf(module, source + module.read_text("utf-8"))
    made = stage.commit("Another build")
    stage.on(DEFAULT)
    git(lane, "merge", "-q", "-s", "ours", "--no-ff", "--no-verify", "--no-edit", made)
    for path in files:
        write_lf(path, path.read_text("utf-8").replace(pinned, made))
    stage.commit("The pin moves")
    stage.push(DEFAULT)


def test_a_tree_github_holds_otherwise_than_the_validation_wrote_it_is_never_committed(stage):
    [one] = stage.stack("one")
    drafted, wrong = stage.head(one), []

    def otherwise(method, path, body):
        if path.endswith("/git/trees") and not wrong:
            wrong.append(True)
            entry = next(entry for entry in body["tree"] if "content" in entry)
            entry["content"] += "GitHub wrote this\n"

    stage.hosted.before_write = otherwise
    stage.approve(one)
    stage.actions.queue[1:] = []
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    assert wrong and stage.head(one) == drafted, stage.log()
    assert stage.hosted.check("validation", drafted)["conclusion"] == "failure"
    stage.settle()
    head = validated(stage, one, drafted)
    assert stage.numbers(head) == [1, 2] and "GitHub wrote this" not in stage.read(head, "docs/decisions/DEC-2.md")


def test_a_validated_tree_that_tessr_check_refuses_is_not_committed_and_says_its_numbers_are_granted(stage):
    pin(stage, "import sys\nif sys.argv[1:] == ['check']:\n    print('a finding of the validated tree')\n    sys.exit(1)\n")
    [one] = stage.stack("one")
    drafted = stage.head(one)
    stage.approve(one)
    stage.settle()
    assert stage.head(one) == drafted and not stage.hosted.moves, stage.log()
    said = stage.said(one, "validation")
    assert "a finding of the validated tree" in said and "granted" in said, said


def test_a_number_taken_between_the_last_plan_and_its_grant_is_planned_again_in_the_same_run(stage):
    """Another branch's number reaches the Ledger as the run asks `tessr` to apply the digest it just read."""
    before = stage.hosted.git("rev-parse", DECISIONS).strip()
    lane = stage.on("plain-one")
    minted(stage.world, lane, "Taken first")
    stage.commit("A decision of another branch")
    assert stage.world.tessr(lane, "draft", "stop").code == 0
    taken = stage.hosted.git("rev-parse", DECISIONS).strip()
    assert taken != before
    stage.hosted.git("update-ref", DECISIONS, before)
    once = stage.world.root / "taken"
    pin(stage, "import os, subprocess, sys\n"
               f"if '--digest' in sys.argv and not os.path.exists({str(once)!r}):\n"
               f"    open({str(once)!r}, 'w').close()\n"
               f"    subprocess.run(['git', '-C', {str(stage.bare)!r}, 'update-ref', {DECISIONS!r}, {taken!r}], check=True)\n")
    [one] = stage.stack("one")
    drafted = stage.head(one)
    stage.approve(one)
    stage.actions.queue.clear()
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    assert once.exists() and "E-SYNC-MOVED" in stage.log(), stage.log()
    head = validated(stage, one, drafted)
    assert stage.numbers(head) == [1, 3] and "-> DEC-3" in stage.said(one, "validation")


def test_the_pinned_tessr_is_handed_no_token_by_name(stage):
    """It reads a tree a stranger may have written. Only the App's validation hands git a credential, for one URL."""
    seen = stage.world.root / "environments"
    pin(stage, "import os, sys\nwith open(" + repr(str(seen)) + ", 'a') as _out:\n"
               "    _out.write(repr((sys.argv[1:], sorted(name for name, value in os.environ.items()"
               " if '-token-' in value))) + '\\n')\n")
    [one] = stage.stack("one", read=False)
    stage.approve(one)
    stage.settle()
    assert stage.verdict(one) == "success", stage.said(one)
    lines = [ast.literal_eval(line) for line in seen.read_text("utf-8").splitlines()]
    assert {name for _, names in lines for name in names} == {"GIT_CONFIG_KEY_0"}, lines


def test_no_text_of_a_pull_request_begins_a_line_a_runner_reads_as_a_command(stage):
    lane = stage.on("plain-one")
    write_lf(lane / "\n::add-path::planted", "a path that holds a line\n")
    stage.commit("A path of two lines")
    stage.push("plain-one")
    [one] = stage.stack("plain-one", read=False)
    stage.settle()
    assert "::add-path::planted" in stage.log(), "the premise: the path is printed"
    commands = [line for line in stage.log().splitlines() if line.startswith("::")]
    assert not commands, commands


def test_a_forks_pull_request_is_validated_by_no_approval_and_no_dispatch(stage):
    """Its branch is none of this repository's, where one of the same name may be another."""
    pull = stage.open("one", fork="stranger")
    ledger, head = stage.ledger(), stage.head(pull)
    stage.approve(pull)
    stage.settle()
    stage.validate(pull)
    assert (stage.ledger(), stage.head(pull), stage.hosted.moves) == (ledger, head, []), stage.log()
    assert stage.verdict(pull) == "in_progress", stage.said(pull)


def test_a_layer_refused_as_its_numbers_are_granted_leaves_the_layers_below_unwritten(stage):
    """V1 alone would put #2 in conflict. `main` closes ITEM-2 once the plans are read, and only #2 still holds it."""
    one, two = stage.stack(*LAYERS[:2])
    write_lf(stage.on("one") / "docs/tasks.md", TASKS.replace(TASK, ""))
    stage.commit("ITEM-2 is done")
    stage.push("one")
    stage.merge("two", "one")
    write_lf(stage.on("two") / "docs/tasks.md", TASKS)
    stage.commit("ITEM-2 is not done")
    stage.push("two")
    heads = stage.heads()

    def meanwhile(name):
        if name == "validator":
            stage.actions.before_token = lambda name: None
            close_the_task(stage)

    stage.actions.before_token = meanwhile
    stage.approve(one, two)
    stage.settle()
    assert stage.heads() == heads and not stage.hosted.moves, stage.log()
    assert "E-ENTRY-UNREGISTERED" in stage.said(two, "validation"), stage.log()


def test_a_layer_over_a_validation_it_lacks_is_not_green_and_says_how_to_bring_it_up(stage):
    """#1 validated alone. #2 dropped its draft, so nothing of its own holds it back; GitHub refuses to merge it."""
    stage.world.git(stage.on("one"), "switch", "-q", "-C", "plain-two")
    for path in (stage.lane / "docs/decisions").glob("*draft*"):
        path.unlink()
    stage.commit("The draft is dropped")
    stage.push("plain-two", force=True)
    stage.world.git(stage.lane, "switch", "-q", "-C", "plain-three")
    stage.commit("Another layer")
    stage.push("plain-three", force=True)
    one, two, _ = stage.stack("one", "plain-two", "plain-three")
    drafted = stage.head(one)
    stage.approve(one, two)
    stage.settle()
    stage.validate(one)
    validated(stage, one, drafted)
    assert stage.verdict(one) == "success", stage.said(one)
    assert stage.verdict(two) == "in_progress" and f"validator with {two.number}" in stage.said(two), stage.said(two)


def test_a_branch_proposed_into_two_bases_is_green_in_neither(stage):
    """One head carries one `verdict`, and its runs name both pull requests."""
    stage.world.git(stage.lane, "push", "-q", "--no-verify", "origin", f"origin/{DEFAULT}:refs/heads/release")
    [one] = stage.stack("plain-one")
    other = stage.open("plain-one", "release")
    stage.approve(one, other)
    stage.settle()
    assert stage.verdict(one) == "failure" and "close that pull request" in stage.said(one), stage.said(one)


def test_a_layer_nobody_linked_is_not_validated(stage):
    one, two = stage.stack(*LAYERS[:2], linked=False)
    drafted = stage.heads()
    stage.approve(two, one)
    stage.settle()
    validated(stage, one, drafted["one"])
    stage.validate(two)
    assert stage.head(two) == drafted["two"] and counted(stage) == 2, stage.log()
    assert stage.verdict(two) == "failure", stage.said(two)


def test_a_closed_pull_request_of_a_layers_branch_is_no_layer(stage):
    """A lane closed it and proposed the branch again."""
    stage.open("plain-one").state = "closed"
    stage.actions.queue.clear()
    pulls = stage.stack(*PLAIN[:2])
    stage.approve(*pulls)
    stage.settle()
    assert [stage.verdict(pull) for pull in pulls] == ["success"] * 2, stage.said(pulls[1])


def test_a_head_said_to_draft_gets_a_new_head_though_its_validation_changes_no_file(stage):
    """Its tests were skipped, and only a new head starts them."""
    [one] = stage.stack("plain-one", read=False)
    head = stage.head(one)
    stage.hosted.post_check({"name": "drafts", "head_sha": head, "status": "completed", "conclusion": "neutral",
                             "external_id": "1"}, APP, APP_ID)
    stage.approve(one)
    stage.settle()
    made = validated(stage, one, head)
    assert stage.hosted.tree(made) == stage.hosted.tree(head) and stage.verdict(one) == "success", stage.said(one)


def test_a_head_that_drafts_a_name_is_green_only_once_the_name_is_bound(stage):
    """The validator and `verdict` start together at the approval, and `verdict` is the faster. Merged in between, the
    name lands bound to nothing, `tessr check` finds it on `main`, and no later validation binds it. What holds the head
    is the plan of the pinned build, which lists the name since fabd1f04: an older pin leaves it green."""
    names_on_main(stage)
    lane = stage.on(DEFAULT)
    stage.world.git(lane, "switch", "-q", "-C", "names")
    assert stage.world.tessr(lane, "mint", "lexicon", "Portal").code == 0
    stage.commit("Names alone")
    stage.push("names")
    pull = stage.open("names")
    stage.settle()
    drafted, seen = stage.head(pull), []
    stage.actions.verdict_first = True
    stage.actions.before_token = lambda name: seen.append((stage.head(pull) == drafted, stage.verdict(pull)))
    stage.approve(pull)
    stage.settle()
    assert stage.head(pull) != drafted and stage.verdict(pull) == "success", stage.said(pull)
    assert (True, "success") not in seen, "green while its name is bound to nothing"


# -- what each held against the first version of ci/validator.py -----------------------------------------------------

@pytest.mark.parametrize("name, other", [("topic#1", "topic"), ("topic%231", "topic#1"), ("\u00e9tape", "")],
                         ids=["fragment", "escape", "accent"])
def test_the_app_moves_the_branch_it_validates_whatever_its_name_and_no_other(stage, name, other):
    """A branch's name is the lane's: put as it is in a URL, `topic#1` is `topic`."""
    lane = stage.on("one")
    for branch, commit in ((name, "HEAD"), *([(other, f"origin/{DEFAULT}")] if other else [])):
        stage.world.git(lane, "push", "-q", "--no-verify", "origin", f"{commit}:refs/heads/{branch}")
    [one] = stage.stack(name)
    drafted, before = stage.head(one), stage.hosted.head(other) if other else ""
    stage.approve(one)
    stage.settle()
    assert not other or stage.hosted.head(other) == before, f"approving {name} moved {other}"
    validated(stage, one, drafted)
    assert stage.verdict(one) == "success", stage.said(one)


def test_no_head_that_undoes_a_change_of_main_is_green_without_an_approval(stage):
    """A merge of two commits `main` holds that keeps the tree of one: it differs in nothing from the merge base git names
    first, and landing it takes the other's change out of `main`. Both ways round, so that git's choice is no matter."""
    lane, git = stage.on(DEFAULT), stage.world.git
    start, sides = git(lane, "rev-parse", "HEAD"), []
    for side in ("left", "right"):
        git(lane, "reset", "-q", "--hard", start)
        write_lf(lane / f"{side}.txt", f"{side}\n")
        sides.append(stage.commit(side))
    git(lane, "merge", "-q", "--no-ff", "--no-verify", "--no-edit", sides[0])
    main = stage.push(DEFAULT)
    pulls = []
    for kept, dropped in (sides, sides[::-1]):
        made = git(lane, "commit-tree", f"{kept}^{{tree}}", "-p", kept, "-p", dropped, "-m", "A merge")
        name = f"keeps-{len(pulls)}"
        git(lane, "push", "-q", "--no-verify", "origin", f"{made}:refs/heads/{name}")
        pulls += stage.stack(name)
        merged = stage.hosted.git("merge-tree", "--write-tree", main, made).split()[0]
        assert stage.hosted.git("diff", "--name-status", main, merged).startswith("D\t"), "the premise"
    stage.settle()
    assert [stage.verdict(pull) for pull in pulls if stage.verdict(pull) == "success"] == [], \
        [stage.said(pull) for pull in pulls]


@pytest.mark.parametrize("fork", ["stranger", ""], ids=["a-stranger", "a-lane"])
def test_a_pull_request_nobody_linked_onto_a_layer_keeps_no_word_from_the_stack(stage, fork):
    """Anyone may open a pull request onto any branch of a public repository, and commit a path that is no UTF-8."""
    pulls = stage.stack(*PLAIN[:2])
    lane = stage.on("plain-one")
    blob = stage.world.git(lane, "hash-object", "-w", "wide.txt")
    assert run_bounded(["git", "update-index", "-z", "--index-info"], cwd=lane, env=stage.world.env,
                       input=f"100644 {blob}\tcaf".encode() + b"\xe9.txt\0").returncode == 0
    stage.commit_as("A path in Latin-1")
    stage.push("theirs")
    stage.open("theirs", "plain-one", fork=fork)
    stage.approve(*pulls)
    stage.settle()
    assert [stage.verdict(pull) for pull in pulls] == ["success"] * 2, stage.log()


def test_a_head_whose_plan_is_refused_at_length_still_has_a_verdict(stage):
    """What `drafts` hands to `verdict` is one environment variable, and a refusal lists every finding of the tree."""
    lane = stage.on("one")
    [draft] = (lane / "docs/decisions").glob("*draft*")
    write_lf(draft, draft.read_text("utf-8") + "".join(f"See DEC-{number}.\n\n" for number in range(1000, 1700)))
    stage.commit("Many citations of nothing")
    stage.push("one")
    [one] = stage.stack("one", read=False)
    stage.settle()
    assert stage.verdict(one) != "none", stage.log()[-2000:]
    assert stage.hosted.check("drafts", stage.head(one))["conclusion"] == "failure"


@pytest.mark.parametrize("how", ["dismissed", "changes-requested"])
def test_an_approval_withdrawn_before_the_numbers_are_granted_grants_none(stage, how):
    """A number is granted for good. The run reads the reviews, then plans each layer, then grants."""
    [one] = stage.stack("one")
    head, ledger = stage.head(one), stage.ledger()

    def meanwhile(name):
        if name == "validator":
            stage.actions.before_token = lambda name: None
            if how == "dismissed":
                one.reviews[-1]["state"] = "DISMISSED"
            else:
                stage.review(one, "CHANGES_REQUESTED")

    stage.actions.before_token = meanwhile
    stage.approve(one)
    stage.settle()
    assert (stage.head(one), stage.ledger()) == (head, ledger), stage.log()


def test_an_approval_of_the_second_in_which_the_branch_below_was_forced_counts_no_more(stage):
    """GitHub stamps whole seconds: of two events of one second, which came first is not known."""
    lower, upper = PLAIN[:2]
    shown = stage.hosted.head(lower)
    stage.edit(lower, 30, "HIDDEN")
    stage.merge(upper, lower)
    one, two = stage.stack(lower, upper)
    stage.approve(two)
    stage.on(lower)
    stage.push(lower, shown, force=True)
    [forced] = [event for event in two.events if event["event"] == "base_ref_force_pushed"]
    forced["created_at"] = two.reviews[-1]["submitted_at"]
    stage.approve(one)
    stage.settle()
    assert "need an owner's approval" in stage.said(two) and stage.verdict(two) != "success", stage.said(two)


def test_a_file_that_is_not_utf8_is_validated_with_its_other_bytes_kept(stage):
    """`tessr` rewrites a Provisional id in a file of any encoding, its other bytes kept."""
    lane = stage.on("one")
    [draft] = [DRAFT.search(path.name)[0] for path in (lane / "docs/decisions").glob("*draft*")]
    (lane / "latin.c").write_bytes(b"// caf\xe9 " + draft.encode() + b"\n")
    stage.commit("A source file in Latin-1")
    stage.push("one")
    [one] = stage.stack("one")
    drafted = stage.head(one)
    stage.approve(one)
    stage.settle()
    head = validated(stage, one, drafted)
    held = run_bounded(["git", "cat-file", "blob", f"{head}:latin.c"], cwd=stage.bare, env=stage.world.env,
                       capture_output=True).stdout
    assert held == b"// caf\xe9 DEC-2\n", held


# -- what a person reads on the pull request when nothing was validated ---------------------------------------------

def told(pull) -> str:
    """The App's one comment on `pull`, without its hidden first line."""
    [comment] = [comment for comment in pull.comments if comment["user"]["login"] == f"{APP}[bot]"]
    mark, _, body = comment["body"].partition("\n")
    assert mark.startswith("<!--") and mark.endswith("-->"), mark
    return body


def bare_of_code(text: str) -> str:
    """`text` as Markdown renders it outside its code: fenced blocks first, by their own length of fence, then spans."""
    kept, fence = [], ""
    for line in text.splitlines():
        if fence:
            fence = "" if line == fence else fence
        elif found := re.match(r"`{3,}$", line):
            fence = found[0]
        else:
            kept.append(re.sub(r"`[^`]*`", "", line))
    assert not fence, f"a code block nothing closes: {text}"
    return "\n".join(kept)


def refused(stage: Stage, pull, *words: str) -> str:
    """The comment on `pull` says first that it is not validated, then why, then what to do, and holds `words`; the App's
    `validation` on its head says the same."""
    body = told(pull)
    assert body.startswith("**Not validated"), body
    why, _, steps = body.partition("\n\n**What to do**\n\n")
    assert len(why.split("\n\n")) >= 2 and steps.startswith("1. "), body
    for word in words:
        assert word in body, f"{word!r} is not said: {body}"
    said = stage.hosted.check("validation", stage.head(pull))
    assert said["conclusion"] == "failure" and body == f"**{said['output']['title']}**\n\n{said['output']['summary']}", said
    return body


def test_a_refusal_is_told_in_the_one_comment_which_the_validation_then_replaces(stage):
    [one] = stage.stack("one", read=False)
    stage.settle()
    assert told(one).startswith("**Not validated yet") and f"approval of #{one.number}" in told(one), told(one)

    def meanwhile(name):
        if name == "validator":
            stage.actions.before_token = lambda name: None
            close_the_task(stage)

    stage.actions.before_token = meanwhile
    stage.approve(one)
    stage.settle()
    refused(stage, one, "**Numbers:** none was granted", "E-ENTRY-UNREGISTERED: docs/tasks.md:", "approve its new head")
    assert stage.verdict(one) == "failure" and "refused" in stage.said(one).splitlines()[0], stage.said(one)
    identifier = one.comments[0]["id"]
    updated = stage.merge("one", DEFAULT)
    stage.settle()
    validated(stage, one, updated)
    assert told(one).startswith("**Validated**") and "DEC-2" in told(one), told(one)
    assert [comment["id"] for comment in one.comments] == [identifier], "one comment, edited in place"


def test_a_refused_pull_request_that_drops_its_draft_is_told_that_nothing_is_left_to_validate(stage):
    lane = stage.on("one")
    write_lf(lane / "note.md", "See DEC-900.\n")
    [draft] = (lane / "docs/decisions").glob("*draft*")
    write_lf(draft, draft.read_text("utf-8") + "\nSee DEC-900.\n")
    stage.commit("A citation of nothing")
    stage.push("one")
    [one] = stage.stack("one", read=False)
    stage.approve(one)
    stage.settle()
    refused(stage, one, "DEC-900", "none was granted")
    assert "the validation of this head was refused" in stage.said(one), stage.said(one)
    for path in [*(stage.on("one") / "docs/decisions").glob("*draft*"), stage.lane / "note.md"]:
        path.unlink()
    stage.commit("No draft")
    stage.push("one")
    stage.settle()
    assert told(one).startswith("**Nothing to validate**"), told(one)


@pytest.mark.parametrize("granted", [False, True], ids=["before-the-numbers", "after-the-numbers"])
def test_a_run_that_died_is_told_with_the_numbers_given_and_a_new_run_finishes(stage, granted):
    """GitHub answers nothing but 503 to the validator, or its machine is lost at its first write, the numbers granted:
    the run can say nothing itself."""
    [one] = stage.stack("one")
    drafted, ledger = stage.head(one), stage.ledger()

    def failing(path):
        if stage.actions.current == "validator" and path.endswith("/timeline"):
            raise Lost

    def killed(method, path, body):
        if stage.actions.current == "validator":
            stage.actions.stop()

    if granted:
        stage.hosted.before_write = killed
    else:
        stage.hosted.before_read = failing
    stage.approve(one)
    stage.settle()
    stage.hosted.before_read, stage.hosted.before_write = lambda path: None, lambda method, path, body: None
    assert stage.head(one) == drafted and (stage.ledger() != ledger) == granted, stage.log()
    [draft] = DRAFT.findall(stage.hosted.git("ls-tree", "-r", "--name-only", drafted, "docs/decisions"))
    body = refused(stage, one, "stopped before its end", "safe", "Run workflow",
                   f"already granted, and kept for this pull request: `{draft} \u2192 DEC-2`" if granted
                   else "none was granted")
    assert re.search(r"/actions/runs/\d+/attempts/1\)", body), body
    stage.validate(one)
    assert stage.numbers(validated(stage, one, drafted)) == [1, 2] and counted(stage) == 2
    assert told(one).startswith("**Validated**"), told(one)


@pytest.mark.parametrize("ends", ["cancelled", "timed_out"])
def test_a_run_cancelled_or_out_of_time_is_told_too(stage, ends):
    [one] = stage.stack("one")
    stage.settle()
    stage.hosted.before_write = lambda method, path, body: stage.actions.stop() \
        if stage.actions.current == "validator" else None
    stage.actions.validator_ends = ends
    stage.approve(one)
    stage.settle()
    refused(stage, one, ends)


def test_an_error_of_github_that_passes_stops_no_run_and_doubles_no_comment(stage):
    """Each request is refused once with a 503, and the answer of each write is lost once though it was carried out."""
    [one] = stage.stack("one", read=False)
    drafted, seen = stage.head(one), set()

    def once(*request):
        if (key := (stage.actions.current, *request)) not in seen:
            seen.add(key)
            raise Lost

    stage.approve(one)
    stage.hosted.before_read = lambda path: once("GET", path)
    stage.hosted.after_write = lambda method, path, body: once(method, path)
    stage.settle()
    assert stage.numbers(validated(stage, one, drafted)) == [1, 2] and counted(stage) == 2
    stage.hosted.before_read, stage.hosted.after_write = lambda path: None, lambda method, path, body: None
    stage.finish(one, "linux", "success")
    stage.settle()
    assert told(one).startswith("**Validated**") and stage.verdict(one) == "success", stage.said(one)


def test_a_branch_github_refuses_to_move_is_not_blamed_on_a_push(stage):
    [one] = stage.stack("one")
    drafted = stage.head(one)

    def denied(method, path, body):
        if "/git/refs/" in path:
            raise Denied

    stage.hosted.before_write = denied
    stage.approve(one)
    stage.settle()
    body = refused(stage, one, "GitHub refused to move the branch", "already granted", "HTTP 403")
    assert "approve its new head" not in body, body
    stage.hosted.before_write = lambda method, path, body: None
    stage.validate(one)
    assert stage.numbers(validated(stage, one, drafted)) == [1, 2] and counted(stage) == 2


def test_no_credential_is_posted_when_a_push_of_tessr_prints_its_url(stage):
    """What `tessr` prints is quoted on the pull request, which anybody reads: the runner masks its own log alone."""
    pin(stage, "import os, sys\nif '--digest' in sys.argv:\n"
               "    print('fatal: unable to access', os.environ['GIT_CONFIG_KEY_0'])\n    sys.exit(1)\n")
    [one] = stage.stack("one")
    stage.approve(one)
    stage.settle()
    assert "x-access-token:***@" in refused(stage, one, "tessr stopped", "none was granted")
    assert "app-token-" not in json.dumps([one.comments, stage.hosted.checks]) + stage.log()


def test_running_the_validator_on_a_layer_nobody_approved_ends_red_and_the_comment_says_what_it_waits_for(stage):
    one, two = stage.stack(*LAYERS[:2])
    stage.approve(two)
    stage.settle()
    ran = next(ran for ran in stage.validate(two) if ran.workflow == "validator")
    assert ran.jobs == {"validate": "failure"}, ran.output
    for pull in (one, two):
        assert told(pull).startswith("**Not validated yet") and f"The owner reads #{one.number}" in told(pull), told(pull)
        assert stage.hosted.check("validation", stage.head(pull)) is None, "nothing was refused"
    assert stage.verdict(two) == "in_progress", stage.said(two)


def test_every_layer_of_a_stack_says_which_one_was_refused(stage):
    one, two = stage.stack(*LAYERS[:2])
    lane = stage.on("two")
    path = next(path for path in (lane / "docs/decisions").glob("*draft*") if "Decision two" in path.read_text("utf-8"))
    write_lf(path, path.read_text("utf-8") + "\nSee DEC-900.\n")
    stage.commit("A citation of nothing")
    stage.push("two")
    stage.approve(one, two)
    stage.settle()
    refused(stage, two, "DEC-900")
    assert told(one).startswith(f"**Not validated: the validation of #{two.number}"), told(one)
    assert f"#{two.number}" in stage.said(one).splitlines()[0] and stage.verdict(one) == "failure", stage.said(one)
    assert "waiting for the validation" not in stage.said(one) + stage.said(two)


def test_a_drafting_pull_request_that_changes_a_workflow_is_refused_before_any_number(stage):
    review = stage.on("one") / ".github/workflows/review.yml"
    write_lf(review, review.read_text("utf-8") + "# changed\n")
    stage.commit("A change of a workflow, and a draft")
    stage.push("one")
    one, two = stage.stack("one", "two", linked=False)
    stage.settle()
    ledger, head = stage.ledger(), stage.head(one)
    assert told(one).startswith("**Not validated: this pull request drafts, and changes a file of .github/workflows/**"), \
        f"said before anybody approves: {told(one)}"
    stage.approve(one)
    stage.settle()
    assert (stage.ledger(), stage.head(one), stage.hosted.moves) == (ledger, head, []), stage.log()
    refused(stage, one, ".github/workflows/", "none was granted", "pull request of its own")


def test_a_draft_in_a_file_whose_name_is_not_utf8_is_refused_before_any_number(stage):
    lane = stage.on("one")
    [draft] = [DRAFT.search(path.name)[0] for path in (lane / "docs/decisions").glob("*draft*")]
    blob = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=lane, env=stage.world.env, capture_output=True,
                       input=f"// {draft}\n".encode()).stdout.decode().strip()
    assert run_bounded(["git", "update-index", "-z", "--add", "--index-info"], cwd=lane, env=stage.world.env,
                       input=f"100644 {blob}\tcaf".encode() + b"\xe9.c\0").returncode == 0
    stage.commit_as("A draft in a file named in Latin-1")
    stage.world.git(lane, "reset", "-q", "--hard")
    stage.push("one")
    [one] = stage.stack("one")
    ledger = stage.ledger()
    stage.approve(one)
    stage.settle()
    assert stage.ledger() == ledger and not stage.hosted.moves, stage.log()
    refused(stage, one, "none was granted")


def test_no_text_of_a_stranger_leaves_the_code_it_is_quoted_in(stage):
    """A branch's name, a file's name and its text, each holding what would mention somebody, link, close a code block,
    draw an image or command the runner."""
    hostile = "x`@octocat`<img/src=evil.example>!](evil.example)#1"
    lane = stage.on("one")
    evil = "````\n@octocat [a](//evil.example) ##[set-output name=next;]app \u202e"
    write_lf(lane / "docs/decisions" / "`@octocat` ```.md", f"# DEC-77 \u2014 @octocat\n\n{evil}\n")
    stage.commit("@octocat")
    stage.world.git(lane, "push", "-q", "--no-verify", "origin", f"HEAD:refs/heads/{hostile}")
    lane = stage.on("one")
    stage.world.git(lane, "switch", "-q", "-C", "above", f"origin/{hostile}")
    stage.commit("Above")
    stage.push("above")
    one, two = stage.stack(hostile, "above", read=False)
    stage.settle()
    stage.edit(hostile, 30, "a change #2 lacks")
    stage.approve(one, two)
    stage.settle()
    bodies = [comment["body"] for pull in (one, two) for comment in pull.comments]
    texts = bodies + [check["output"]["summary"] for check in stage.hosted.checks if check["app"]["slug"] == APP]
    assert len(bodies) == 2 and any("octocat" in body for body in bodies), "the premise: it is quoted"
    for text in texts:
        left = bare_of_code(text)
        assert "octocat" not in left and "evil.example" not in left and "\u202e" not in text, text
    printed = stage.log()
    assert "##[" not in printed and not [line for line in printed.splitlines() if line.startswith("::")], printed


@pytest.mark.parametrize("what", ["name", "adoption"])
@pytest.mark.parametrize("lands", [True, False], ids=["landed", "still-open"])
def test_the_number_of_the_branch_another_was_cut_from_is_not_told_as_its_own(stage, what, lands):
    """No stack: the second branch was cut from the first before its validation, and holds its draft until updated."""
    names_on_main(stage)
    lane = stage.on(DEFAULT)
    stage.world.git(lane, "switch", "-q", "-C", "first")
    if what == "adoption":
        write_lf(lane / "docs/decisions/adopted.md", "# An old decision\n\nBody.\n")
    done = stage.world.tessr(lane, *(("mint", "lexicon", "Portal") if what == "name" else ("adopt", "docs/decisions/adopted.md")))
    assert done.code == 0, done.out + done.err
    stage.commit("The first's draft")
    stage.push("first")
    stage.world.git(lane, "switch", "-q", "-C", "second")
    write_lf(lane / "other.md", "Other.\n")
    stage.commit("Another file")
    stage.push("second")
    one = stage.open("first")
    stage.approve(one)
    stage.settle()
    assert told(one).startswith("**Validated"), told(one)
    given = {"name": "LEX-2", "adoption": "DEC-2"}[what]
    assert given in told(one), told(one)
    if lands:
        stage.land(one)
    two = stage.open("second")
    stage.settle()
    assert not two.comments or given not in told(two), told(two)
    stage.hosted.before_write = lambda method, path, body: stage.actions.stop() if path.endswith("/git/trees") else None
    stage.approve(two)
    stage.settle()
    stage.hosted.before_write = lambda *each: None
    assert not two.comments or given not in told(two), told(two)
    stage.validate(two)
    message = stage.hosted.git("log", "-1", "--format=%B", stage.head(two))
    if lands:  # its change holds no draft any more: it is green, and nothing is said or written
        assert not two.comments and stage.verdict(two) == "success" and message.startswith("Another file"), stage.log()
    else:
        assert message.startswith("Validate the draft") and given not in message and given not in told(two), told(two)


def test_a_failure_of_tessr_once_the_numbers_are_given_blames_no_pull_request(stage):
    armed = stage.world.root / "armed"
    armed.touch()
    pin(stage, "import os, sys\n"
               f"if sys.argv[1:] == ['check'] and os.path.exists({str(armed)!r}):\n"
               "    print('tessr: error[E-ENGINE-INTERNAL]: the engine failed', file=sys.stderr)\n    sys.exit(1)\n")
    [one] = stage.stack("one")
    stage.approve(one)
    stage.settle()
    body = refused(stage, one, "own tool failed", "found no mistake", "already granted", "E-ENGINE-INTERNAL")
    assert "finds a mistake" not in body and "Correct it" not in body, body
    armed.unlink()
    stage.validate(one)
    assert told(one).startswith("**Validated"), told(one)


@pytest.mark.parametrize("command", [["system", "fetch"], ["draft", "stop", "--plan"]], ids=["fetch", "plan"])
def test_a_head_whose_download_failed_is_read_again_and_never_said_refused(stage, command):
    """`tessr` prints its own name before its error, and a plan is asked twice: as JSON, then in words."""
    once = stage.world.root / "failed"
    pin(stage, "import os, sys\n"
               f"if sys.argv[1:{len(command) + 1}] == {command!r} and not os.path.exists({str(once)!r}):\n"
               f"    if '--json' not in sys.argv:\n        open({str(once)!r}, 'w').close()\n"
               "    print('tessr: error[E-ALLOC-REMOTE]: origin: no route to host', file=sys.stderr)\n    sys.exit(1)\n")
    [one] = stage.stack("one", read=False)
    stage.settle()
    head = stage.head(one)
    assert once.exists() and stage.hosted.check("drafts", head) is None, stage.log()
    assert told(one).startswith("**Not validated yet: what this pull request drafts could not be read"), told(one)
    assert stage.verdict(one) == "in_progress", stage.said(one)
    stage.finish(one, "linux", "skipped")
    stage.settle()
    assert stage.hosted.check("drafts", head)["conclusion"] == "neutral" and "1 act" in told(one), told(one)


def test_a_pull_request_github_fails_to_serve_keeps_no_word_from_the_stack_it_stands_on(stage):
    pulls = stage.stack(*PLAIN[:2])
    stage.on("plain-one")
    stage.commit("A stranger's")
    stage.push("theirs")
    theirs = stage.open("theirs", "plain-one", fork="stranger")

    def failing(path):
        if path.endswith(f"issues/{theirs.number}/timeline"):
            raise Lost

    stage.hosted.before_read = failing
    stage.approve(*pulls)
    stage.actions.queue[1:-1] = []
    stage.settle()
    assert [stage.verdict(pull) for pull in pulls] == ["success"] * 2, stage.log()
    assert stage.verdict(theirs) == "failure" and "not judged" in stage.said(theirs), stage.said(theirs)


@pytest.mark.parametrize("ended, job", [
    ({"conclusion": "failure"}, True), ({"conclusion": "cancelled"}, True), ({"conclusion": "success"}, False),
    ({"conclusion": "skipped"}, False), ({"conclusion": "success", "event": "workflow_dispatch"}, True),
    ({"conclusion": "success", "run_attempt": 2}, True), ({"conclusion": "failure", "head_branch": "topic"}, False),
    ({"conclusion": "failure", "path": ".github/workflows/other.yml"}, False)], ids=lambda value: str(value))
def test_verdict_follows_the_validator_when_it_ended_without_success_or_somebody_ran_it(ended, job):
    run = {"path": ".github/workflows/validator.yml", "event": "workflow_run", "head_branch": DEFAULT, "run_attempt": 1,
           **ended}
    github = {"ref": f"refs/heads/{DEFAULT}", "event": {"repository": {"default_branch": DEFAULT}, "workflow_run": run}}
    always = {"cancelled": lambda: False, "success": lambda: True}
    jobs = workflow("verdict")["jobs"]
    assert condition(jobs["verdict"]["if"], {"github": github}, always) == job
    assert not condition(jobs["drafts"]["if"], {"github": github}, always)
