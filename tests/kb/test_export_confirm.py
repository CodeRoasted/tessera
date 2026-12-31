"""What `tessr kb export` says before it writes the file of a view that withholds something (ADR-30.2.8): that no policy
hides everything, always; under `redact`, the withheld titles the text may still show; and, where it names one and a
person can answer, a question. Each run is a command over one repository, on a pseudo-terminal or on none.

`ADR-2` writes `Wedgewood`, a withheld title of one word, on two lines, and `acquire Initech`, another in another case, on
one: the places `redact` names and does not refuse."""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.kbrepos import Sandbox
from support.paste import grammar_defects, printed_nexts
from support.question import on_a_pty
from support.terminal import POSIX_ONLY, Asked, Streams, interrupted_at_the_question
from support.withheld import A, B, policy, small_repository

QUESTION = "write the file? [y/N]"
TAG = "tessr: notice[export]:"
"""What the sentences are printed after, but in a record's JSON."""
ADR_2 = f"docs/adr/ADR-{2:03}.md"
SEEN = "Wedgewood is sold.\n\nThe Wedgewood it is, a wedgewood.\n\nThey acquire Initech now.\n"
JOINED = "It is `PRIV-1a`, or PRIV-001b.\n\nThe aPRIV-1, the PRIV-1st.\n\nNo priv-1a, `PRIV-13`, `lib" + "::" + "PRIV-1a`.\n"
"""`PRIV-1` with a letter joined to it on two lines."""
ALIKE, UNLIKE = "audit-log.md", "audit_log.md"
"""The names of a shown file and of a withheld one, equal but for what parts their words."""
HEAD = "withheld titles, addresses and files the text may still show:"
TITLES = [{"address": A.address, "title": A.title, "file": None, "lines": 1},
          {"address": B.address, "title": "Wedgewood", "file": None, "lines": 2}]
"""What the plan names of `SEEN`, in the graph's order."""


@dataclass
class Told:
    """The repository; a commit by the text `ADR-2` holds in it: `quiet`, nothing withheld; `seen`, `SEEN`; `refused`, that
    and a line that names the withheld title in its own case; and `directory`, where the policies stand."""

    box: Sandbox
    clone: Path
    commits: dict[str, str]
    directory: Path

    def argv(self, commit: str, dangling: str, *more: str, view: str = "public") -> list[str]:
        file = self.directory / f"{dangling}.toml"
        text = 'schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n' if view == "all" else policy(dangling)
        self.box.write(file, text)
        return ["kb", "export", view, "--policy", str(file), "--tree", self.commits[commit], *more]


@pytest.fixture(scope="module")
def told(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("confirm")
    box = Sandbox(root / "sandbox")
    try:
        clone = small_repository(box)
        commits = {}
        for name, text in (("quiet", "Text.\n"), ("seen", SEEN), ("joined", JOINED), ("refused", f"{SEEN}\nWe acquire Initech: {A.title}.\n")):
            box.git(clone, "checkout", "-q", "-b", name, "main")
            box.write(clone / ADR_2, f"# ADR-2 — Two\n\n{text}")
            box.write(clone / B.path, f"# {B.address} — Wedgewood\n")
            commits[name] = box.commit_all(clone, name, "--no-verify")
            box.git(clone, "checkout", "-q", "main")
        box.git(clone, "checkout", "-q", "-b", "alike", "main")
        box.git(clone, "mv", f"docs/adr/ADR-{3:03}.md", f"docs/adr/{ALIKE}")
        box.git(clone, "mv", A.path, f"docs/priv/{UNLIKE}")
        box.write(clone / ADR_2, f"# ADR-2 — Two\n\nSee {UNLIKE} there.\n\nAnd `{ALIKE}`.\n")
        commits["alike"] = box.commit_all(clone, "alike", "--no-verify")
        box.git(clone, "checkout", "-q", "main")
        yield Told(box, clone, commits, root)
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


def words(text: str) -> str:
    return " ".join(text.split())


@pytest.fixture(scope="module")
def notice(told) -> str:
    """The sentences as an export prints them, after their tag; the record holds them without it."""
    run = told.box.tessr(told.clone, *told.argv("quiet", "remove", "--json", "--out", str(told.directory / "notice.kb.zip")))
    said = words(json.loads(run.stdout)["notice"])
    assert "redact" in said and "own" in said and TAG not in said, said
    return f"{TAG} {said}"


def lists(text: str) -> list[tuple[str, str, int]]:
    """Each withheld title a text names, with its count: `  <Address>  <title>  <n> lines`."""
    return [(hit[1], hit[2], int(hit[3])) for line in text.splitlines()
            if (hit := re.fullmatch(r"  (\S+)  (\S.*\S)  (\d+) lines?", line)) and (hit[3] == "1") == line.endswith("line")]


NAMED = [(item["address"], item["title"], item["lines"]) for item in TITLES]


def written(file: Path) -> tuple[bool, bool]:
    """Whether the archive, then its manifest beside it, is there."""
    return file.exists(), file.with_name(file.name.removesuffix(".zip") + ".manifest.json").exists()


def test_the_plan_names_each_title_once_with_its_count_and_refuses_none(told):
    # refs: AC-645, ADR-30.2.5
    def plan(commit: str, dangling: str) -> dict:
        return json.loads(told.box.tessr(told.clone, *told.argv(commit, dangling, "--plan", "--json")).stdout)

    seen = plan("seen", "redact")
    assert (seen["unrefused"], seen["residue"]) == (TITLES, []), seen
    refused = plan("refused", "redact")
    assert refused["unrefused"] == TITLES and [place["literal"] for place in refused["residue"]] == [A.title], refused
    assert [plan("seen", dangling)["unrefused"] for dangling in ("block", "remove", "allow")] == [[], [], []]
    assert plan("quiet", "redact")["unrefused"] == []
    printed = told.box.tessr(told.clone, *told.argv("refused", "redact", "--plan")).stdout
    assert lists(printed) == NAMED and printed.index(A.title) < printed.rindex("Wedgewood"), printed
    assert printed.index(f"{ADR_2}:9") < printed.rindex("Wedgewood"), "the titles stand after the places"


@pytest.mark.parametrize(("commit", "dangling"), [("seen", "redact"), ("quiet", "redact"), ("seen", "block"),
                                                  ("seen", "remove"), ("seen", "allow")])
def test_with_no_terminal_it_says_so_on_standard_error_and_writes(told, notice, tmp_path, commit, dangling):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    run = told.box.tessr(told.clone, *told.argv(commit, dangling, "--out", str(file)))
    named = commit == "seen" and dangling == "redact"
    assert (HEAD in run.stderr.splitlines()) == named, run.stderr
    assert notice in words(run.stderr) and lists(run.stderr) == (NAMED if named else []), run.stderr
    assert TAG not in run.stdout and not lists(run.stdout) and str(file) in run.stdout, run.stdout
    assert QUESTION not in run.stdout + run.stderr and written(file) == (True, True)
    record = told.box.tessr(told.clone, *told.argv(commit, dangling, "--json", "--out", str(file)))
    answer = json.loads(record.stdout)
    assert f"{TAG} {words(answer['notice'])}" == notice and answer["unrefused"] == (TITLES if named else []), answer
    assert TAG not in record.stderr and QUESTION not in record.stderr, record.stderr


def test_a_refusal_a_plan_and_a_view_that_withholds_nothing_say_none_of_it(told, tmp_path):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    refused = told.box.tessr(told.clone, *told.argv("refused", "redact", "--out", str(file)), check=False)
    assert refused.returncode == 1 and "error[E-KB-RESIDUE]" in refused.stderr and written(file) == (False, False)
    plan = told.box.tessr(told.clone, *told.argv("seen", "redact", "--plan"))
    whole = told.box.tessr(told.clone, *told.argv("seen", "all", "--out", str(file), view="all"))
    for run in (refused, plan, whole):
        assert TAG not in run.stdout + run.stderr and QUESTION not in run.stdout + run.stderr, run
    record = json.loads(told.box.tessr(told.clone, *told.argv("seen", "all", "--json", "--out", str(file), view="all")).stdout)
    assert not {"notice", "unrefused"} & set(record), record


@POSIX_ONLY
@pytest.mark.parametrize("answer", ["y", "Y", "yes"])
def test_at_a_terminal_a_yes_writes_the_file(told, notice, tmp_path, answer):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    asked = Asked(told.box, told.clone, *told.argv("seen", "redact", "--out", str(file)))
    before = asked.expect(QUESTION)
    assert notice in words(before) and lists(before) == NAMED and written(file) == (False, False), before
    assert asked.answer("", answer) == ""
    done = asked.finish()
    assert done.code == 0 and written(file) == (True, True) and str(file) in done.out.decode("utf-8"), done.shown()


def confirms_nothing(told, file: Path, done: Streams) -> None:
    """The refusal of an answer that is no yes: nothing written, and a `next:` that lists what the export would do."""
    err = done.err.decode("utf-8")
    assert done.code == 1 and "error[E-KB-CONFIRM]" in err and written(file) == (False, False), done.shown()
    [way] = printed_nexts(err)
    assert way.startswith("tessr kb export public ") and "--plan" in way.split() and not grammar_defects(way, None), way
    assert told.commits["seen"] in way, way


@POSIX_ONLY
@pytest.mark.parametrize("answer", ["n", "sure", "", None], ids=["n", "another word", "an empty line", "the end of the input"])
def test_at_a_terminal_any_other_answer_writes_nothing(told, tmp_path, answer):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    asked = Asked(told.box, told.clone, *told.argv("seen", "redact", "--out", str(file)))
    if answer is None:
        asked.end_input(QUESTION)
    else:
        asked.answer(QUESTION, answer)
    confirms_nothing(told, file, asked.finish())


@POSIX_ONLY
def test_at_a_terminal_an_interrupt_writes_nothing_and_ends_with_130(told, tmp_path):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    asked = Asked(told.box, told.clone, *told.argv("seen", "redact", "--out", str(file)))
    asked.interrupt(QUESTION)
    done = asked.finish()
    assert done.code == 130 and written(file) == (False, False), done.shown()


@POSIX_ONLY
@pytest.mark.parametrize("where", ["shown", "waiting"])
def test_an_interrupt_at_any_moment_after_the_question_ends_with_130(told, tmp_path, where):
    # refs: AC-645, ADR-30.2.8
    """One interrupt is enough, whatever the command does between the question and the read of its answer."""
    file = tmp_path / "out.kb.zip"
    argv = told.argv("seen", "redact", "--out", str(file))
    asked = Asked(told.box, told.clone, *argv, launcher=tuple(interrupted_at_the_question(where, *argv)))
    asked.expect(QUESTION)
    done = asked.finish()
    assert (done.code, done.err, written(file)) == (130, b"", (False, False)), done.shown()


@POSIX_ONLY
@pytest.mark.parametrize(("commit", "dangling"), [("quiet", "redact"), ("seen", "block"), ("seen", "remove"),
                                                  ("seen", "allow")])
def test_at_a_terminal_an_export_that_names_no_title_says_so_asks_nothing_and_writes(told, notice, tmp_path, commit,
                                                                                       dangling):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    done = Asked(told.box, told.clone, *told.argv(commit, dangling, "--out", str(file))).finish()
    said = done.out.decode("utf-8")
    assert done.code == 0 and written(file) == (True, True) and TAG.encode() not in done.err, done.shown()
    assert notice in words(said) and not lists(said) and QUESTION not in said, said


@POSIX_ONLY
@pytest.mark.parametrize("more", [["--json"], ["--plan"]], ids=["--json", "--plan"])
def test_at_a_terminal_a_plan_and_a_record_in_json_ask_nothing(told, tmp_path, more):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    done = Asked(told.box, told.clone, *told.argv("seen", "redact", *more, "--out", str(file))).finish()
    out, err = done.out.decode("utf-8"), done.err.decode("utf-8")
    assert done.code == 0 and QUESTION not in out + err and TAG not in err, done.shown()
    if more == ["--json"]:
        assert json.loads(out)["unrefused"] == TITLES and written(file) == (True, True), out
    else:
        assert TAG not in out and written(file) == (False, False), out


@POSIX_ONLY
def test_with_standard_output_no_terminal_it_asks_nothing_and_writes(told, notice, tmp_path):
    # refs: AC-645, ADR-30.2.8
    """Standard input and standard error are a terminal, where an `n` waits to be read."""
    file = tmp_path / "out.kb.zip"
    done = on_a_pty(told.box, told.clone, *told.argv("seen", "redact", "--out", str(file)), typed="n\n")
    assert done.code == 0 and written(file) == (True, True) and QUESTION not in done.out + done.err, done
    assert notice in words(done.err) and TAG not in done.out and str(file) in done.out, done


ADDRESS = [(A.address, "with a letter joined to it", 2)]


def test_an_address_with_a_letter_joined_to_it_is_listed_under_redact_and_refuses_nothing(told, notice, tmp_path):
    # refs: AC-645, ADR-30.2.5, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    answer = json.loads(told.box.tessr(told.clone, *told.argv("joined", "redact", "--plan", "--json")).stdout)
    assert (answer["unrefused"], answer["residue"]) == ([{"address": A.address, "title": None, "file": None, "lines": 2}], []), answer
    run = told.box.tessr(told.clone, *told.argv("joined", "redact", "--out", str(file)))
    assert notice in words(run.stderr) and HEAD in run.stderr.splitlines() and lists(run.stderr) == ADDRESS, run.stderr
    assert written(file) == (True, True)
    kept = json.loads(told.box.tessr(told.clone, *told.argv("joined", "remove", "--plan", "--json")).stdout)
    assert kept["unrefused"] == [], kept


@POSIX_ONLY
def test_at_a_terminal_an_address_with_a_letter_joined_to_it_is_asked_about_as_a_title_is(told, tmp_path):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    asked = Asked(told.box, told.clone, *told.argv("joined", "redact", "--out", str(file)))
    assert lists(asked.answer(QUESTION, "n")) == ADDRESS
    done = asked.finish()
    assert done.code == 1 and "error[E-KB-CONFIRM]" in done.err.decode("utf-8") and written(file) == (False, False), done.shown()


FILE = [(UNLIKE, "the name of a withheld file", 1)]


@pytest.mark.parametrize("dangling", ["block", "remove", "allow", "redact"])
def test_a_withheld_file_named_as_a_shown_one_but_for_its_separators_is_listed_under_every_policy(told, tmp_path, dangling):
    # refs: AC-645, ADR-30.2.5, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    answer = json.loads(told.box.tessr(told.clone, *told.argv("alike", dangling, "--plan", "--json")).stdout)
    assert (answer["unrefused"], answer["residue"]) == (
        [{"address": None, "title": None, "file": UNLIKE, "lines": 1}], []), answer
    run = told.box.tessr(told.clone, *told.argv("alike", dangling, "--out", str(file)))
    assert HEAD in run.stderr.splitlines() and lists(run.stderr) == FILE and written(file) == (True, True), run.stderr


@POSIX_ONLY
def test_at_a_terminal_such_a_file_is_asked_about_though_words_may_stay(told, tmp_path):
    # refs: AC-645, ADR-30.2.8
    file = tmp_path / "out.kb.zip"
    asked = Asked(told.box, told.clone, *told.argv("alike", "remove", "--out", str(file)))
    assert lists(asked.answer(QUESTION, "n")) == FILE
    done = asked.finish()
    assert done.code == 1 and "error[E-KB-CONFIRM]" in done.err.decode("utf-8") and written(file) == (False, False), done.shown()
