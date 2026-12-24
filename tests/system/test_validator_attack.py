"""Attacks on the owner's approval (`ci/validator.py`) through what a stranger names, a host that answers badly and a run
that dies, each judged by what a person reads on the pull request, held against the Ledger and the branches."""

from __future__ import annotations

import re
import sys

import pytest

from support.approvals import DRAFT, LAYERS, PLAIN, Stage, minted
from support.hosted import APP, DEFAULT, OWNER, Denied, Lost
from support.world import run_bounded, write_lf

pytestmark = [pytest.mark.reads_repository,
              pytest.mark.skipif(sys.platform != "linux", reason="these workflows run on ubuntu alone")]
MOST = 65536
"""The characters GitHub takes in a comment; a check run's summary holds one less."""


@pytest.fixture
def stage(world):
    made = Stage(world)
    with made.hosted:
        yield made
        print(made.log())
    made.end()


def told(pull) -> str:
    [comment] = [comment for comment in pull.comments if comment["user"]["login"] == f"{APP}[bot]"]
    return comment["body"].partition("\n")[2]


def hurried(stage: Stage) -> None:
    """`main`'s validator asks GitHub again at once, so a host that never answers costs a test no minute."""
    path = stage.on(DEFAULT) / "ci/validator.py"
    source = path.read_text("utf-8")
    assert source.count("PAUSES = (2, 8, 20)\n") == 1
    write_lf(path, source.replace("PAUSES = (2, 8, 20)\n", "PAUSES = (0, 0, 0)\n"))
    stage.commit("No pause")
    stage.push(DEFAULT)


def lexicon(stage: Stage) -> None:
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
    done = stage.world.tessr(lane, "mint", "lexicon", "Gate")
    assert done.code == 0, done.out + done.err
    write_lf(configuration, drafting + "\n" + names)
    stage.commit("Gate")
    stage.push(DEFAULT)


def named(stage: Stage, branch: str, onto: str, *names: str) -> None:
    """`branch`, cut from `onto`, drafts each of `names`."""
    lane = stage.on(onto)
    stage.world.git(lane, "switch", "-q", "-C", branch)
    for name in names:
        done = stage.world.tessr(lane, "mint", "lexicon", name)
        assert done.code == 0, (done.out + done.err)[:600]
    stage.commit("Names")
    stage.push(branch)


def workflow_below(stage: Stage) -> tuple:
    """A stack whose lower layer changes a workflow and drafts nothing, and whose upper one drafts; both approved."""
    review = stage.on("plain-one") / ".github/workflows/review.yml"
    write_lf(review, review.read_text("utf-8") + "# changed\n")
    stage.commit("A change of a workflow")
    stage.push("plain-one")
    lane = stage.on("plain-one")
    stage.world.git(lane, "switch", "-q", "-C", "above")
    minted(stage.world, lane, "Above")
    stage.commit("A draft above")
    stage.push("above")
    pulls = stage.stack("plain-one", "above", read=False)
    ledger = stage.ledger()
    stage.approve(*pulls)
    stage.settle()
    return (*pulls, stage.ledger() != ledger)


def test_a_draft_above_a_layer_that_changes_a_workflow_is_refused_before_any_number(stage):
    one, two, granted = workflow_below(stage)
    assert not granted and not stage.hosted.moves and told(two).startswith("**Not validated:"), stage.log()
    assert stage.verdict(one) == "success", stage.said(one)


def test_a_comment_somebody_deleted_forged_or_edited_is_one_true_comment_again(stage):
    one = stage.stack("one")[0]
    one.comments.append({"id": 1, "user": {"login": "stranger"}, "body": "<!-- tessera: what this pull request drafts -->\n**Validated**"})
    one.comments += [{"id": 2 + at, "user": {"login": "stranger"}, "body": "hello"} for at in range(130)]
    stage.settle()
    assert told(one).startswith("**Not validated yet")
    one.comments[:] = [comment for comment in one.comments if comment["user"]["login"] == "stranger"]
    stage.approve(one)
    stage.settle()
    assert told(one).startswith("**Validated"), told(one)
    assert one.comments[0]["body"].endswith("**Validated**") and len(one.comments) == 132
    [mine] = [comment for comment in one.comments if comment["user"]["login"] != "stranger"]
    mine["body"] = mine["body"].replace("Validated", "Refused")
    stage.finish(one, "linux", "success")
    stage.settle()
    assert told(one).startswith("**Validated"), told(one)


def test_two_runs_at_once_grant_once_and_the_comment_is_true(stage):
    pulls = stage.stack(*LAYERS[:2])
    drafted = stage.heads()
    stage.approve(*pulls)
    stage.actions.queue.clear()

    def another(name):
        if name == "validator":
            stage.actions.before_token = lambda name: None
            stage.actions.dispatch_alone("validator", pull_request=pulls[1].number)
            stage.actions.current = "validator"

    stage.actions.before_token = another
    stage.actions.dispatch_alone("validator", pull_request=pulls[1].number)
    stage.settle()
    assert stage.hosted.parents(stage.head(pulls[0])) == [drafted["one"]]
    assert (stage.numbers(stage.head(pulls[1])), len(stage.hosted.moves)) == ([1, 2, 3], 2), stage.hosted.moves
    assert all(told(pull).startswith("**Validated") for pull in pulls), [told(pull) for pull in pulls]


def answers(stage: Stage, workflow: str, at: int, wrong) -> list:
    """The host answers the request number `at` of the next run of `workflow`, by `wrong(status, body)`, None for a
    request it goes on answering 503 from then on; what was asked, in order."""
    asked: list = []
    real = type(stage.hosted).answer

    def answer(method, target, body, credential):
        if stage.actions.current != workflow:
            return real(stage.hosted, method, target, body, credential)
        asked.append((method, target.split("?")[0]))
        if wrong is None and len(asked) >= at:
            return 503, {"message": "Service unavailable"}
        found = real(stage.hosted, method, target, body, credential)
        return wrong(*found) if len(asked) == at else found

    stage.hosted.answer = answer
    return asked


WRONG = {"down": None, "empty-object": lambda status, body: (status, {}), "empty-list": lambda status, body: (status, []),
         "null": lambda status, body: (status, None), "page": lambda status, body: (status, "<html>"),
         "list-of-null": lambda status, body: (status, {key: [None] for key in body} if isinstance(body, dict) else [None])}


@pytest.mark.parametrize("how", WRONG)
def test_a_host_that_answers_badly_at_any_request_grants_once_and_the_comment_is_true(stage, how):
    hurried(stage)
    [one] = stage.stack("one")
    stage.settle()
    drafted, ledger = stage.head(one), stage.ledger()
    stage.approve(one)
    stage.actions.queue.clear()
    wrongs = []
    for at in range(1, 60):
        asked = answers(stage, "validator", at, WRONG[how])
        ran = stage.actions.dispatch_alone("validator", pull_request=one.number)
        del stage.hosted.answer
        stage.hosted.server.errors.clear()  # what the stand-in could not answer to a run it had misled
        stage.settle()
        granted, moved, body = stage.ledger() != ledger, stage.head(one) != drafted, told(one)
        where = f"{at} {asked[at - 1] if at <= len(asked) else 'none'} granted={granted} moved={moved} ran={ran.jobs}"
        print("SWEEP", where, "|", body.splitlines()[0], "|", re.findall(r"\*\*Numbers:.*", body))
        if stage.verdict(one) == "success" and not moved:
            wrongs.append(f"green: {where}")
        if moved != body.startswith("**Validated") or not moved and (
                not body.startswith("**Not validated:") or granted != ("already granted" in body)):
            wrongs.append(f"{where}: {body[:400]}")
        if moved:
            break
    assert not wrongs, "\n".join(wrongs)
    assert {move[0] for move in stage.hosted.moves} == {"one"} and len(stage.hosted.moves) == 1
    assert stage.numbers(stage.head(one)) == [1, 2] and stage.hosted.parents(stage.head(one)) == [drafted]


@pytest.mark.parametrize("hook", ["pre-receive", "post-receive"])
def test_a_machine_lost_at_a_push_to_the_ledger_leaves_a_true_comment_on_every_layer(stage, hook):
    import threading
    import time
    pulls = stage.stack(*LAYERS[:2])
    stage.settle()
    drafted = stage.heads()
    marker, count, ended = stage.world.root / "pushed", stage.world.root / "count", threading.Event()
    path = stage.bare / "hooks" / hook
    path.parent.mkdir(exist_ok=True)

    def killing():
        while not ended.is_set():
            if marker.exists() and not stage.actions.stopped and stage.actions.current == "validator":
                stage.actions.stop()
                marker.unlink()
            time.sleep(0.05)

    thread = threading.Thread(target=killing, daemon=True)
    thread.start()
    try:
        for nth in (1, 2):
            write_lf(count, "")
            write_lf(path, f"#!/bin/sh\ngrep -q refs/tessera/alloc || exit 0\necho x >> {count}\n"
                           f"[ $(wc -l < {count}) -eq {nth} ] || exit 0\ntouch {marker}\n"
                           f"while [ -e {marker} ]; do sleep 0.05; done\nexit 1\n")
            path.chmod(0o755)
            before = stage.ledger()
            if nth == 1:
                stage.approve(*pulls)
                stage.actions.queue[1:] = []
            else:
                stage.actions.dispatch_alone("validator", pull_request=pulls[1].number)
            stage.settle()
            path.unlink()
            pushes = len(count.read_text("utf-8").splitlines())
            print("PUSH", nth, pushes, stage.ledger() != before, [told(pull) for pull in pulls])
            if pushes < nth:
                break
            assert stage.heads() == drafted, stage.hosted.moves
            granted = stage.hosted.git("show", "refs/tessera/alloc/decisions:map", check=False)
            for pull in pulls:
                assert "stopped before its end" in told(pull), told(pull)
                for draft in set(DRAFT.findall(stage.hosted.git("grep", "-h", "DEC-draft", stage.head(pull), "--", "docs"))):
                    assert (draft in granted) == (f"`{draft} \u2192" in told(pull)), (granted, told(pull))
    finally:
        ended.set()
        thread.join(timeout=60)
        path.unlink(missing_ok=True)
    stage.validate(pulls[1])
    assert stage.numbers(stage.head(pulls[1])) == [1, 2, 3], stage.log()
    assert all(told(pull).startswith("**Validated") for pull in pulls)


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


@pytest.mark.parametrize("how", ["down", "null", "list-of-null"])
def test_a_host_that_answers_verdict_badly_at_any_request_turns_no_drafting_head_green(stage, how):
    hurried(stage)
    [one] = stage.stack("one")
    stage.settle()
    honest = told(one)
    wrongs = []
    for at in range(1, 80):
        asked = answers(stage, "verdict", at, WRONG[how])
        stage.actions.ring(one, "identity")
        stage.settle()
        del stage.hosted.answer
        stage.hosted.server.errors.clear()
        where = f"{at} {asked[at - 1] if at <= len(asked) else 'none'}: {stage.verdict(one)}: {len(one.comments)}"
        print("SWEEP", where, told(one).splitlines()[0])
        if stage.verdict(one) == "success" or len(one.comments) != 1 or "**Validated" in told(one):
            wrongs.append(where)
        if at > len(asked):
            break
    assert not wrongs and told(one) == honest, (wrongs, told(one))


def test_no_name_of_a_stranger_acts_in_the_comment_or_in_the_log(stage):
    """A branch, an adopted file and a drafted ending, named to mention, link, close the code or command the runner."""
    evil = "a`@octocat`](evil.example)<b>#7"
    lane = stage.on(DEFAULT)
    stage.world.git(lane, "switch", "-q", "-C", "one")
    name = "docs/decisions/##[error]@octocat `` ![x](evil.example) #7 \u2028 \u202e.md"
    write_lf(lane / name, "# Old\n\nBody.\n")
    done = stage.world.tessr(lane, "adopt", name)
    print("ADOPT", done.code, done.out, done.err)
    stage.commit("@octocat")
    for ref, commit in ((evil, "one"), (evil + "2", "one")):
        stage.world.git(lane, "push", "-q", "--no-verify", "origin", f"{commit}:refs/heads/{ref}")
    lane = stage.on("one") if stage.hosted.head("one") else lane
    pulls = stage.stack(evil, evil + "2", read=False)
    stage.settle()
    moved = stage.hosted.head(evil)
    tree = stage.hosted.tree(moved)
    made = stage.hosted.git("-c", "user.name=x", "-c", "user.email=x@x", "commit-tree", tree, "-p", moved, "-m", "x").strip()
    stage.hosted.git("update-ref", f"refs/heads/{evil}", made)
    stage.hosted.moved(evil, moved, made, "stranger")
    stage.settle()
    stage.approve(*pulls)
    stage.settle()
    bodies = [comment["body"] for pull in pulls for comment in pull.comments]
    assert any("octocat" in body for body in bodies), bodies
    for text in bodies + [check["output"]["summary"] or "" for check in stage.hosted.checks if check["app"]["slug"] == APP]:
        assert not re.search("[\u2028\u202e]", text) and len(text) <= MOST, text
        fences = re.sub(r"(?ms)^(`{3,})$.*?^\1$", "", text)
        bare = re.sub(r"`[^`\n]*`", "", fences)
        assert not re.search(r"octocat|evil|<b>|`", bare), (bare, text)
    printed = stage.log()
    assert "##[" not in printed and not re.search(r"(?m)^\s*::", printed), printed


OLD = {"query": ("a&b=1;c#d", "a&b=1;c"), "percent": ("na%2Fme\u00e9", "na/me")}


@pytest.mark.parametrize("name", OLD)
def test_only_the_branch_of_that_very_name_moves(stage, name):
    branch, other = OLD[name]
    lane = stage.on("one")
    for ref, commit in ((other, f"origin/{DEFAULT}"), (branch, "one")):
        stage.world.git(lane, "push", "-q", "--no-verify", "origin", f"{commit}:refs/heads/{ref}")
    before = stage.hosted.head(other)
    [pull] = stage.stack(branch)
    drafted = stage.head(pull)
    stage.approve(pull)
    stage.settle()
    assert stage.hosted.parents(stage.head(pull)) == [drafted] and stage.hosted.head(other) == before, stage.log()
    assert [move[0] for move in stage.hosted.moves] == [branch] and told(pull).startswith("**Validated")


def test_strangers_of_every_shape_on_a_layer_keep_no_word_from_its_stack(stage):
    """A root that shares no history, a path with a line's end and a byte that is no letter, and a third above them."""
    pulls = stage.stack(*PLAIN[:2])
    lane = stage.on("plain-two")
    blob = stage.world.git(lane, "hash-object", "-w", "wide.txt")
    run_bounded(["git", "update-index", "-z", "--add", "--index-info"], cwd=lane, env=stage.world.env,
                input=f"100644 {blob}\t::error::\n".encode() + b"\xff\xfe\0")
    tree = stage.world.git(lane, "write-tree")
    alone = stage.world.git(lane, "commit-tree", tree, "-m", "[skip ci] @octocat")
    stage.world.git(lane, "push", "-q", "--no-verify", "origin", f"{alone}:refs/heads/alone")
    number = len(stage.hosted.pulls) + 1
    from support.hosted import Pull
    stage.hosted.git("update-ref", f"refs/pull/{number}/head", alone)
    stage.hosted.pulls[number] = Pull(number, "alone", "plain-two", stage.hosted.head("plain-two"), title="x", fork="stranger")
    stage.approve(*pulls)
    stage.settle()
    assert [stage.verdict(pull) for pull in pulls] == ["success"] * 2, stage.log()
    assert stage.hosted.check("verdict", alone)["conclusion"] == "failure"


def test_a_refusal_of_every_layer_in_letters_of_four_bytes_still_fits_what_a_job_hands_on(stage):
    for branch in LAYERS[:2]:
        lane = stage.on(branch)
        write_lf(lane / f"{branch}.md", "".join(f"See DEC-{number} \U0001f600.\n\n" for number in range(900, 1900)))
        stage.commit("Many citations of nothing")
        stage.push(branch)
    pulls = stage.stack(*LAYERS[:2], read=False)
    stage.approve(*pulls)
    stage.settle()
    for pull in pulls:
        assert stage.verdict(pull) != "none" and told(pull).startswith("**Not validated"), stage.log()[-2000:]
        assert max(len(comment["body"]) for comment in pull.comments) <= MOST
    assert told(pulls[0]).endswith("</details>"), told(pulls[0])[-300:]


@pytest.mark.parametrize("state", ["DISMISSED", "CHANGES_REQUESTED"])
def test_an_approval_withdrawn_as_the_last_reading_begins_grants_none(stage, state):
    one, two = stage.stack(*LAYERS[:2])
    ledger, reads = stage.ledger(), []

    def reading(path):
        if stage.actions.current == "validator" and path.endswith(f"pulls/{one.number}/reviews"):
            reads.append(path)
            if len(reads) == 2:
                if state == "DISMISSED":
                    one.reviews[-1]["state"] = state
                else:
                    one.reviews.append({**one.reviews[-1], "id": stage.hosted.next_id(), "state": state})

    stage.approve(one, two)
    stage.actions.queue[:-1] = []
    stage.hosted.before_read = reading
    stage.settle()
    assert len(reads) >= 2 and stage.ledger() == ledger and not stage.hosted.moves, stage.log()
    assert told(two).startswith("**Not validated yet") and f"The owner reads #{one.number}" in told(two), told(two)


def test_a_comment_after_the_approval_withdraws_nothing_and_a_strangers_approval_gives_nothing(stage):
    [one] = stage.stack("one")
    ledger = stage.ledger()
    for review in (("APPROVED", "stranger"), ("COMMENTED", "coderoast-dev"), ("APPROVED", APP + "[bot]")):
        stage.review(one, *review)
    stage.settle()
    stage.validate(one)
    assert stage.ledger() == ledger and not stage.hosted.moves, stage.log()
    assert "owner's approval of" in told(one), told(one)
    stage.review(one)
    stage.review(one, "COMMENTED")
    stage.settle()
    assert told(one).startswith("**Validated"), told(one)


def test_an_approval_of_the_head_before_the_last_push_validates_nothing_even_by_hand(stage):
    [one] = stage.stack("one")
    older, ledger = stage.head(one), stage.ledger()
    stage.edit("one", 30, "pushed after")
    stage.review(one, commit=older)
    ran = next(ran for ran in stage.validate(one) if ran.workflow == "validator")
    assert ran.jobs == {"validate": "failure"} and stage.ledger() == ledger and not stage.hosted.moves, stage.log()
    assert "owner's approval of" in told(one), told(one)


def test_this_mornings_change_of_the_gate_beside_drafts_is_validated_or_says_why(stage):
    """What #409 was: a file of `ci/` changed, and drafts. Nothing of `.github/workflows/`: it is validated."""
    path = stage.on("one") / "ci/annotate.py"
    write_lf(path, path.read_text("utf-8") + "# changed\n")
    stage.commit("A gate change")
    stage.push("one")
    [one] = stage.stack("one")
    drafted = stage.head(one)
    stage.approve(one)
    stage.settle()
    assert stage.hosted.parents(stage.head(one)) == [drafted] and told(one).startswith("**Validated"), told(one)


def test_what_tessr_prints_of_a_file_closes_no_block_of_the_comment_and_commands_no_runner(stage):
    said = "```\n@octocat\n`````\n[x](evil.example)\n::error::octocat\n##[error]octocat"
    pin(stage, f"import sys\nif '--digest' in sys.argv:\n    print({said!r})\n    sys.exit(1)\n")
    [one] = stage.stack("one")
    stage.approve(one)
    stage.settle()
    body, opened, bare = told(one), "", []
    assert body.startswith("**Not validated: tessr stopped") and "@octocat" in body, body
    for line in body.splitlines():
        if opened and re.fullmatch("`{%d,}" % len(opened), line):
            opened = ""
        elif not opened and re.fullmatch("`{3,}", line):
            opened = line
        elif not opened:
            bare.append(line)
    assert not opened and not re.search("octocat|evil", "\n".join(bare)), body
    printed = stage.log()
    assert "##[" not in printed and not re.search(r"(?m)^\s*::", printed), printed


def test_the_end_of_an_earlier_run_hides_no_refusal_of_a_later_one(stage):
    """Two runs end before `verdict` reads the first's end: the first died, the second refused, and its word stays."""
    path = next((stage.on("one") / "docs/decisions").glob("*draft*"))
    write_lf(path, path.read_text("utf-8") + "\nSee DEC-900.\n")
    stage.commit("A citation of nothing")
    stage.push("one")
    [one] = stage.stack("one")
    stage.settle()
    stage.approve(one)
    stage.actions.queue.clear()

    def killed(method, path, body):
        stage.hosted.before_write = lambda *each: None
        stage.actions.stop()
        raise Lost

    stage.hosted.before_write = killed
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    stage.hosted.tick(60)
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    assert "DEC-900" in stage.said(one, "validation"), stage.log()
    stage.settle()
    assert "DEC-900" in told(one) and "stopped before its end" not in told(one), told(one)


def refusing(stage: Stage):
    """`main` pins a build whose plan is refused for a finding while the file this returns exists: what a finding that the
    Default branch or the Ledger brought does, which goes with no push to the branch."""
    armed = stage.world.root / "armed"
    pin(stage, f"import os, sys\nif '--plan' in sys.argv and os.path.exists({str(armed)!r}):\n"
               "    print('tessr: error[E-DRAFT-FINDINGS]: this tree holds 1 finding')\n    sys.exit(1)\n")
    armed.touch()
    return armed


def test_a_head_refused_for_what_is_gone_is_read_again_with_no_push(stage):
    armed = refusing(stage)
    [one] = stage.stack("one", read=False)
    stage.settle()
    assert told(one).startswith("**Not validated: tessr finds a mistake"), told(one)
    armed.unlink()
    stage.finish(one, "linux", "skipped")
    stage.settle()
    assert "drafts 1 act" in told(one), told(one)


def test_an_approval_by_nobody_of_the_owners_validates_nothing_where_no_path_is_owned(stage):
    owners = stage.on(DEFAULT) / ".github/CODEOWNERS"
    write_lf(owners, f"/ci/ @{OWNER}\n")
    stage.commit("Few owned paths")
    stage.push(DEFAULT)
    [one] = stage.stack("one")
    ledger = stage.ledger()
    stage.review(one, login="stranger")
    stage.settle()
    stage.validate(one)
    assert stage.ledger() == ledger and not stage.hosted.moves, stage.log()
    stage.approve(one)
    stage.settle()
    assert told(one).startswith("**Validated"), told(one)


def test_a_refusal_that_is_gone_leaves_the_comment_of_a_head_that_has_nothing_to_validate(stage):
    armed = refusing(stage)
    one = stage.open("plain-one")
    stage.approve(one)
    stage.settle()
    assert told(one).startswith("**Not validated: tessr finds a mistake"), told(one)
    armed.unlink()
    stage.approve(one)
    stage.settle()
    stage.validate(one)
    assert stage.verdict(one) == "success" and not told(one).startswith("**Not validated"), told(one)


def test_files_of_every_mode_and_line_end_keep_them_when_their_draft_is_numbered(stage):
    lane = stage.on("one")
    [draft] = [DRAFT.search(path.name)[0] for path in (lane / "docs/decisions").glob("*draft*")]
    script = f"#!/bin/sh\r\n# caf\u00e9 {draft}\r\n".encode("latin-1")
    (lane / "run.c").write_bytes(script)
    (lane / "run.c").chmod(0o755)
    (lane / "link").symlink_to("wide.txt")
    stage.commit("A Latin-1 script, and a link")
    stage.push("one")
    [one] = stage.stack("one")
    stage.approve(one)
    stage.settle()
    head = stage.head(one)
    held = run_bounded(["git", "cat-file", "blob", f"{head}:run.c"], cwd=stage.bare, env=stage.world.env,
                       capture_output=True).stdout
    assert held == script.replace(draft.encode(), b"DEC-2"), held
    modes = [line.split()[0] for line in stage.hosted.git("ls-tree", head, "link", "run.c").splitlines()]
    assert modes == ["120000", "100755"] and told(one).startswith("**Validated"), told(one)


def test_a_head_that_holds_two_lines_of_main_and_the_tree_of_one_waits_for_an_approval(stage):
    """`main` joins two changes; the branch merges both commits too, and keeps the tree of the first alone."""
    git, lane = stage.world.git, stage.on(DEFAULT)
    git(lane, "switch", "-q", "-C", "side")
    write_lf(lane / "side.md", "Kept by main.\n")
    side = stage.commit("The side")
    lane = stage.on(DEFAULT)
    write_lf(lane / "straight.md", "Kept by both.\n")
    straight = stage.commit("The straight line")
    git(lane, "merge", "-q", "--no-ff", "--no-verify", "--no-edit", side)
    stage.push(DEFAULT)
    git(lane, "switch", "-q", "-C", "undoing", straight)
    git(lane, "merge", "-q", "-s", "ours", "--no-ff", "--no-verify", "--no-edit", side)
    stage.push("undoing")
    pull = stage.open("undoing")
    stage.settle()
    assert stage.verdict(pull) == "in_progress" and "owned paths need an owner's approval" in stage.said(pull), stage.said(pull)


def test_an_approval_of_the_second_in_which_the_base_was_changed_by_hand_counts_no_more(stage):
    stage.open("plain-one")
    two = stage.open("plain-two", "plain-one")
    stage.hosted.tick(60)
    stage.hosted.tick = lambda seconds=1: stage.hosted.stamp()
    stage.review(two)
    stage.retarget(two, DEFAULT)
    del stage.hosted.tick
    stage.settle()
    assert two.reviews[0]["submitted_at"] == two.events[-1]["created_at"], "the premise: one second"
    assert stage.verdict(two) != "success" and "before the base changed" in stage.said(two), stage.said(two)



def test_a_first_reading_of_the_head_takes_back_no_refusal_that_was_not_for_a_finding(stage):
    """GitHub refuses to move the branch before `verdict` ever read the head, whose plan `tessr` accepts."""
    one = stage.open("one")
    stage.approve(one)
    stage.actions.queue.clear()

    def denied(method, path, body):
        if "/git/refs/" in path:
            raise Denied

    stage.hosted.before_write = denied
    stage.actions.dispatch_alone("validator", pull_request=one.number)
    stage.hosted.before_write = lambda method, path, body: None
    assert "refused to move the branch" in stage.said(one, "validation"), stage.log()
    stage.actions.ring(one, "identity")
    stage.settle()
    assert "drafted act" in stage.said(one, "drafts"), "the premise: the head was read since"
    assert told(one).startswith("**Not validated: GitHub refused to move the branch"), told(one)


def test_a_change_of_a_workflow_that_drafts_nothing_is_told_no_refusal(stage):
    review = stage.on("plain-one") / ".github/workflows/review.yml"
    write_lf(review, review.read_text("utf-8") + "# changed\n")
    stage.commit("A change of a workflow")
    stage.push("plain-one")
    [one] = stage.stack("plain-one", read=False)
    stage.settle()
    assert not one.comments, told(one)
    stage.approve(one)
    stage.settle()
    assert stage.verdict(one) == "success" and not one.comments, stage.said(one)


def named_below(stage: Stage) -> list:
    """#1 names something and is validated alone; #2, cut from it before, drafts nothing of its own."""
    lexicon(stage)
    named(stage, "topic", DEFAULT, "Portal")
    lane = stage.on("topic")
    stage.world.git(lane, "switch", "-q", "-C", "above")
    write_lf(lane / "other.md", "Other.\n")
    stage.commit("Another file")
    stage.push("above")
    stage.edit(DEFAULT, 35, "main moved")
    stage.merge("above", DEFAULT)
    one, two = stage.stack("topic", "above", read=False)
    stage.settle()
    stage.approve(one)
    stage.settle()
    stage.validate(one)
    assert '"Portal" \u2192 LEX-2' in told(one), told(one)
    return [one, two]


def test_the_number_of_a_layer_validated_alone_is_not_told_as_the_next_ones(stage):
    _, two = named_below(stage)
    assert "no act of its own" in told(two) and "LEX-2" not in told(two), told(two)


# -- counterexamples, each red until ci/validator.py is repaired --------------------------------------------------------

@pytest.mark.parametrize("run", ["verdict", "validator"])
def test_a_remote_lost_while_the_plan_is_read_is_no_mistake_of_the_pull_request(stage, run):
    """The repository answers no git while one `tessr draft stop --plan` runs, in the words `tessr` really prints."""
    bare, away, armed = (str(stage.bare), str(stage.bare) + ".away", stage.world.root / "armed")
    pin(stage, f"import os, sys\nif '--plan' in sys.argv and os.path.exists({str(armed)!r}):\n"
               f"    os.remove({str(armed)!r})\n    os.rename({bare!r}, {away!r})\n"
               f"if sys.argv[1:] == ['system', 'engine', 'stop'] and os.path.exists({away!r}):\n"
               f"    os.rename({away!r}, {bare!r})\n")
    [one] = stage.stack("one", read=run == "validator")
    if run == "validator":
        stage.settle()
        stage.approve(one)
    else:
        stage.actions.queue = [ring for ring in stage.actions.queue if ring[0] == "tessera"]
    armed.touch()
    stage.settle()
    assert not armed.exists() and "error[E-ALLOC-REMOTE]" in stage.log(), "the premise: the plan met a dead remote"
    assert "finds a mistake" not in told(one), told(one)


def test_the_comment_names_the_layer_that_changes_the_workflow(stage):
    one, two, _ = workflow_below(stage)
    assert f"#{one.number}" in told(two) and "this pull request drafts, and changes a file of" not in told(two), told(two)


@pytest.mark.parametrize("what", ["adoption", "name"])
def test_a_number_given_by_a_run_that_died_is_told_whatever_it_numbers(stage, what):
    lexicon(stage)
    if what == "name":
        named(stage, "topic", DEFAULT, "Portal")
        registry = "lexicon"
    else:
        lane = stage.on(DEFAULT)
        stage.world.git(lane, "switch", "-q", "-C", "topic")
        write_lf(lane / "docs/decisions/adopted.md", "# An old decision\n\nBody.\n")
        done = stage.world.tessr(lane, "adopt", "docs/decisions/adopted.md")
        assert done.code == 0, done.out + done.err
        stage.commit("An adoption")
        stage.push("topic")
        registry = "decisions"
    pull = stage.open("topic")
    stage.settle()
    ref = f"refs/tessera/alloc/{registry}"
    ledger = stage.hosted.git("rev-parse", ref)

    def killed(method, path, body):
        if stage.actions.current == "validator":
            stage.actions.stop()

    stage.hosted.before_write = killed
    stage.approve(pull)
    stage.settle()
    stage.hosted.before_write = lambda *each: None
    assert stage.hosted.git("rev-parse", ref) != ledger, stage.log()
    assert "stopped before its end" in told(pull) and "already granted" in told(pull), told(pull)
    stage.edit("topic", 30, "pushed after the death")
    stage.settle()
    number = re.search(r"\b(?:DEC|LEX)-2\b", told(pull))
    assert number, f"the number given is told no more: {told(pull)}"
    stage.approve(pull)
    stage.settle()
    assert told(pull).startswith("**Validated"), told(pull)
    assert "no number granted" not in told(pull), told(pull)


def test_a_refusal_that_is_gone_leaves_the_comment_though_verdict_read_the_head_first(stage):
    armed = refusing(stage)
    one = stage.open("plain-one")
    stage.approve(one)
    stage.settle()
    assert told(one).startswith("**Not validated: tessr finds a mistake"), told(one)
    armed.unlink()
    stage.actions.verdict_first = True
    stage.approve(one)
    stage.settle()
    stage.validate(one)
    assert stage.verdict(one) == "success" and not told(one).startswith("**Not validated"), told(one)


def test_the_number_of_a_layer_that_landed_is_not_told_as_the_next_ones(stage):
    one, two = named_below(stage)
    stage.land(one)
    stage.settle()
    assert "LEX-2" not in told(two), told(two)
    stage.approve(two)
    stage.settle()
    message = stage.hosted.git("log", "-1", "--format=%B", stage.head(two))
    assert told(two).startswith("**Validated") and "LEX-2" not in told(two) + message, (told(two), message)


def test_a_refusal_that_comes_after_the_head_was_read_is_not_taken_back_by_that_reading(stage):
    """`verdict` reads the head; `main` brings a finding, for which the validator refuses; only then does `verdict` say
    what it had read."""
    armed = refusing(stage)
    armed.unlink()
    one = stage.open("one")
    stage.approve(one)
    stage.actions.queue.clear()

    def between(name):
        if name == "verdict":
            stage.actions.before_token = lambda name: None
            armed.touch()
            stage.actions.dispatch_alone("validator", pull_request=one.number)
            stage.actions.current = "verdict"

    stage.actions.before_token = between
    stage.actions.ring(one, "identity")
    stage.settle()
    assert armed.exists() and "finds a mistake" in stage.said(one, "validation"), "the premise: the refusal holds"
    assert told(one).startswith("**Not validated: tessr finds a mistake"), told(one)
