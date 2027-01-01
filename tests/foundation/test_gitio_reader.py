"""ADR-29's object reader in `Git`, in this process, every git process counted by a `git` first on PATH
(`support.catfile`): AC-308 (a question one line of `git cat-file --batch` cannot carry is read outside the batch, and
the batch's later answers stay aligned), and the reader's scope: one reader per request and object store,
shared by the request's threads, a reader of its own outside a request, object names alone, a read after
the request a defect, and a failure that replaces the request's answer."""

from __future__ import annotations

import contextvars
import errno
import os
import re
import threading

import pytest

from support.catfile import GitLog, batches_of_this_process, commit_of, log_this_process, plumbing
from support.world import joined
from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import Git


@pytest.fixture
def logged(world, monkeypatch, tmp_path) -> GitLog:
    return log_this_process(world, monkeypatch, tmp_path)


def batches(gitlog: GitLog) -> list[dict]:
    return batches_of_this_process(gitlog)


def relayed(gitlog: GitLog) -> str:
    """What the relay logged, for a failure's message: each `git cat-file --batch` this process started, by its
    arguments, its parent and the lines written to it, and every git process the log holds."""
    return "; ".join(f"{call['argv']} (parent {call['ppid']}) asked {gitlog.asked(call['pid'])}"
                     for call in batches(gitlog)) + f"; every call {gitlog.calls_all()}"


def test_ac308_a_question_one_line_cannot_carry_is_read_outside_the_batch(world, logged):
    repo, commit = commit_of(world, {b"a": b"plain\n", b"a\r": b"cr\n", b"b\nc": b"lf\n"})
    git = Git(repo)
    asked = [f"{commit}:a\r", f"{commit}:b\nc", f"{commit}:a", f"{commit}:a"]
    expected = [b"cr\n", b"lf\n", b"plain\n", b"plain\n"]
    for calls in ("one call", "four calls"):
        logged.clear()
        if calls == "one call":
            found = gitio.serve(lambda: git.objects(asked))
        else:
            found = gitio.serve(lambda: [git.objects([question])[0] for question in asked])
        assert [item[2] if item else None for item in found] == expected, f"{calls}: {found}"
        readers = batches(logged)
        assert len(readers) == 1, f"{calls}: {len(readers)} git cat-file --batch"
        lines = logged.asked(readers[0]["pid"])
        assert lines == [f"{commit}:a\n".encode("utf-8")] * 2, \
            f"{calls}: the lines written to git cat-file --batch: {lines}"


# -- the scope ----------------------------------------------------------------------------------------------------------

def test_a_request_reads_a_store_through_one_reader_whatever_its_index_and_none_outlives_it(world, logged):
    # refs: AC-306
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    other, there = commit_of(world, {b"a": b"elsewhere\n"}, "other")
    git = Git(repo)

    def request() -> list[bytes]:
        asked = [git, git.with_index(str(repo / "other-index")), Git(repo)]
        return [each.objects([f"{commit}:a"])[0][2] for each in asked] + [Git(other).objects([f"{there}:a"])[0][2]]

    assert gitio.serve(request) == [b"plain\n"] * 3 + [b"elsewhere\n"]
    readers = batches(logged)
    assert len(readers) == 2, f"one reader for each of two stores, the index file excepted: {readers}"
    assert sorted(len(logged.asked(call["pid"])) for call in readers) == [1, 3]
    assert logged.running(readers) == [], "a reader outlived its request"


def test_outside_a_request_each_read_starts_a_reader_and_ends_it(world, logged):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    for round_number in range(3):
        assert git.objects([f"{commit}:a"])[0][2] == b"plain\n"
        assert len(batches(logged)) == round_number + 1
        assert logged.running(batches(logged)) == [], "a reader outlived its read"


@pytest.mark.parametrize("question", ["HEAD:a", ":0:a", ":a", "refs/heads/main", "1234567", "COMMIT^{}",
                                      "COMMIT@{0}", "COMMITX", "COMMIT^{/a}", "ABBREV:a"])
def test_a_question_that_is_no_object_name_is_refused_before_it_is_written(world, logged, question):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    named = question.replace("COMMIT", commit).replace("ABBREV", commit[:39])
    with pytest.raises(TesseraError) as refused:
        gitio.serve(lambda: Git(repo).objects([f"{commit}:a", named]))
    assert refused.value.diagnostics[0].code == "E-ENGINE-INTERNAL", refused.value
    assert batches(logged) == [], "a reader was started for a refused question"


def test_a_read_after_its_request_was_answered_is_a_defect(world, logged):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    kept: list[contextvars.Context] = []
    gitio.serve(lambda: kept.append(contextvars.copy_context()))
    with pytest.raises(TesseraError) as refused:
        kept[0].run(git.objects, [f"{commit}:a"])
    assert refused.value.diagnostics[0].code == "E-ENGINE-INTERNAL", refused.value
    assert batches(logged) == []


def test_a_reader_failure_replaces_the_answer_its_request_built(world, logged):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    caught: list[TesseraError] = []

    def carries_on() -> str:
        for _ in range(2):
            try:
                git.objects([f"{commit}:a"])
            except TesseraError as exc:
                caught.append(exc)
        return "an answer"

    logged.case("die", 0)
    with pytest.raises(gitio.ReaderFailed) as failed:
        gitio.serve(carries_on)
    assert "fatal: injected" in failed.value.found, failed.value.found
    assert caught == [failed.value, failed.value], \
        f"the second read did not fail the same way: {caught}; {relayed(logged)}"
    assert len(batches(logged)) == 1, "a reader was started again after the request's failed"
    assert logged.running(batches(logged)) == []


def test_a_scope_opened_after_its_request_failed_starts_no_reader_and_reads_as_failed(world, logged):
    """ADR-29.2.2: no reader is started again in a request whose reader failed, a scope opened inside it (a scratch
    object directory's) included; and `gitio.failed` answers True there, so its writes are dropped too."""
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    seen: list = []

    def carries_on() -> None:
        try:
            git.objects([f"{commit}:a"])
        except TesseraError:
            pass
        seen.append(gitio.failed())

        def inner() -> None:
            seen.append(gitio.failed())
            git.objects([f"{commit}:a"])

        try:
            gitio.serve(inner)
        except TesseraError as exc:
            seen.append(exc)

    logged.case("die", 0)
    with pytest.raises(gitio.ReaderFailed) as failure:
        gitio.serve(carries_on)
    assert seen == [True, True, failure.value], f"failed() and the nested read: {seen}"
    assert len(batches(logged)) == 1, f"a reader was started in a scope opened after the failure: {batches(logged)}"
    assert gitio.failed() is False, "failed() outside a request"


EXCHANGES = (3, 2)
"""Two exchanges with one reader, of three questions then two: AC-307's `die` at every position of each."""


@pytest.mark.parametrize("k", range(sum(EXCHANGES)))
def test_ac307_a_reader_failing_at_any_question_of_any_exchange_fails_its_request(world, logged, k):
    """AC-307's `die` at the reader's level: the first `k` answers relayed, then `fatal: injected` and exit 128.
    Whatever question of whichever exchange that falls on, the exchange holding it raises the request's one failure,
    quoting git, and replaces the answer; no exchange after it is asked of git (the relay may exit before it logs every
    line of the failed one); nothing is left running. The engine's sweep (`test_engine_reader.exchange_starts`) fails
    each request at its exchanges' first questions only, on this."""
    files = {b"f%d" % number: b"%d\n" % number for number in range(sum(EXCHANGES))}
    repo, commit = commit_of(world, files)
    git = Git(repo)
    names = [f"{commit}:{name.decode('ascii')}" for name in sorted(files)]
    raised: list[tuple[int, TesseraError]] = []

    def request() -> str:
        start = 0
        for index, size in enumerate(EXCHANGES):
            try:
                git.objects(names[start:start + size])
            except TesseraError as exc:
                raised.append((index, exc))
            start += size
        return "an answer"

    logged.case("die", k)
    with pytest.raises(gitio.ReaderFailed) as failed:
        gitio.serve(request)
    holding = next(index for index in range(len(EXCHANGES)) if k < sum(EXCHANGES[:index + 1]))
    assert "fatal: injected" in failed.value.found, failed.value.found
    assert raised and raised[0] == (holding, failed.value), \
        f"k {k}: the first failure was not exchange {holding}'s, the request's own: {raised}; {relayed(logged)}"
    readers = batches(logged)
    assert len(readers) == 1 and len(logged.asked(readers[0]["pid"])) <= sum(EXCHANGES[:holding + 1]), \
        f"k {k}: an exchange after the failed one was asked of git: {[logged.asked(r['pid']) for r in readers]}"
    assert logged.running(readers) == [], f"k {k}: a reader outlived its failure"


def test_an_exchange_larger_than_the_pipes_never_blocks(world, logged):
    files = {b"f%d" % number: (b"%d " % number) * 4096 for number in range(64)}
    repo, commit = commit_of(world, files)
    git = Git(repo)
    asked = [f"{commit}:{name.decode('ascii')}" for name in sorted(files)] * 8
    result: list = []
    reading = threading.Thread(target=lambda: result.append(gitio.serve(lambda: git.objects(asked))), daemon=True)
    reading.start()
    joined(reading, "an exchange of 512 questions and 9 MB of answers")
    assert [item[2] for item in result[0]] == [files[name] for name in sorted(files)] * 8


def named_to_rev_parse(calls: list[dict]) -> list[list[str]]:
    """The `git rev-parse` calls given an object's id, alone or with operators after it. One that asks where the
    repository keeps its files names none."""
    return [call["argv"] for call in calls
            if "rev-parse" in call["argv"] and any(re.match(r"\^?[0-9a-f]{40}", arg) for arg in call["argv"])]


def test_an_object_name_is_resolved_by_the_reader_and_a_ref_by_rev_parse(world, logged):
    repo, root = commit_of(world, {b"a": b"plain\n"})
    tree = plumbing(world, repo, "rev-parse", f"{root}^{{tree}}")
    child = plumbing(world, repo, "commit-tree", tree, "-p", root, "-m", "child")
    plumbing(world, repo, "update-ref", "refs/heads/main", child)
    git = Git(repo)
    logged.clear()
    found = gitio.serve(lambda: (git.resolve(child), git.resolve(f"{child}^"), git.has_parent(child),
                                 git.has_parent(root), git.resolve(f"{root}^"), git.resolve(tree)))
    assert found == (child, root, True, False, None, None), found
    calls = logged.calls(os.getpid())
    assert named_to_rev_parse(calls) == [], calls
    assert len(batches(logged)) == 1, calls
    with pytest.raises(gitio.ReaderFailed):
        gitio.serve(lambda: git.resolve("0" * 40))
    logged.clear()
    assert git.resolve("refs/heads/main") == child
    assert [call["argv"][-1] for call in logged.calls(os.getpid()) if "rev-parse" in call["argv"]
            and "--verify" in call["argv"]] == ["refs/heads/main"]


def test_a_chain_of_operators_after_a_full_id_is_an_object_name(world, logged):
    """ADR-29.2.1's grammar: a full id followed by any sequence of `^{<type>}`, `^<n>` and `~<n>`, then optionally
    `:<path>`, is asked of the request's one reader, never refused and never sent to `git rev-parse`, and answers what
    git answers for it."""
    repo, root = commit_of(world, {b"a": b"plain\n"})
    tree = plumbing(world, repo, "rev-parse", f"{root}^{{tree}}")
    child = plumbing(world, repo, "commit-tree", tree, "-p", root, "-m", "child")
    grandchild = plumbing(world, repo, "commit-tree", tree, "-p", child, "-m", "grandchild")
    git = Git(repo)
    questions = [f"{grandchild}^^{{commit}}", f"{grandchild}~2", f"{grandchild}~1^1^{{tree}}", f"{grandchild}^~:a",
                 f"{grandchild}~^0^{{commit}}~"]
    expected = [plumbing(world, repo, "rev-parse", question) for question in questions]
    logged.clear()
    found = gitio.serve(lambda: git.objects(questions))
    assert [item[0] if item is not None else None for item in found] == expected, (found, expected)
    calls = logged.calls(os.getpid())
    assert len(batches(logged)) == 1, calls
    assert named_to_rev_parse(calls) == [], calls


def test_a_reader_whose_error_file_is_held_a_moment_after_its_end_still_ends_in_place(world, monkeypatch):
    """The reader's standard-error file, deleted once the reader has ended, can still be held by a process that has
    just ended: on Windows a git's tree is ended and the last handle on the file goes a moment later, so its
    deletion is refused (`PermissionError [WinError 32]`, hosted windows-2025, the AC-307 hang case of public run
    49146530437). The deletion waits for it as `runtime.remove` does, and the request is answered. Here the
    holder is a handle this test opens on the file when the reader creates it, and closes at the deletion's first
    retry; on POSIX, where an open file can be deleted, the first attempt succeeds."""
    import tempfile

    from tessr.foundation import runtime

    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    held: list = []
    made: list[str] = []
    real_mkstemp, real_time = tempfile.mkstemp, runtime.time

    def mkstemp(*args, **kwargs):
        fd, path = real_mkstemp(*args, **kwargs)
        if kwargs.get("prefix") == gitio.SCRATCH_PREFIX:
            made.append(path)
            held.append(open(path, "rb"))
        return fd, path

    class Clock:
        monotonic = staticmethod(real_time.monotonic)

        @staticmethod
        def sleep(seconds: float) -> None:
            while held:
                held.pop().close()
            real_time.sleep(seconds)

    monkeypatch.setattr(tempfile, "mkstemp", mkstemp)
    monkeypatch.setattr(runtime, "time", Clock)
    try:
        found = gitio.serve(lambda: git.objects([f"{commit}:a"]))
    finally:
        while held:
            held.pop().close()
    assert found[0][2] == b"plain\n", found
    assert len(made) == 1 and not os.path.exists(made[0]), f"the reader's error file is left: {made}"


@pytest.fixture
def held_scratch(monkeypatch, tmp_path) -> list[str]:
    """Every scratch path refuses its deletion, as Windows refuses what another process holds, and the wait for it costs no
    time: the paths refused. They are left in this test's own folder."""
    import shutil

    from tessr.foundation import runtime

    for name in ("TMPDIR", "TEMP", "TMP"):
        monkeypatch.setenv(name, str(tmp_path))
    refused: list[str] = []
    now = [0.0]

    class Clock:
        monotonic = staticmethod(lambda: now[0])

        @staticmethod
        def sleep(seconds: float) -> None:
            now[0] += seconds

    def holding(real):
        def delete(path, *args, **kwargs):
            if os.path.basename(path).startswith(gitio.SCRATCH_PREFIX):
                refused.append(str(path))
                raise PermissionError(13, "The process cannot access the file", str(path))
            return real(path, *args, **kwargs)
        return delete

    monkeypatch.setattr(os, "unlink", holding(os.unlink))
    monkeypatch.setattr(shutil, "rmtree", holding(shutil.rmtree))
    monkeypatch.setattr(runtime, "time", Clock)
    return refused


def told_by(monkeypatch) -> list[str]:
    """The lines that the engine's log is told of scratch paths; on Windows, another says which git starts."""
    lines: list[str] = []
    monkeypatch.setattr(gitio, "_REPORT", [lambda line: lines.append(line) if gitio.SCRATCH_PREFIX in line else None])
    return lines


def test_a_reader_whose_error_file_stays_held_still_answers_and_the_log_names_the_file(world, monkeypatch, held_scratch):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    told = told_by(monkeypatch)
    found = gitio.serve(lambda: Git(repo).objects([f"{commit}:a"]))
    assert found[0][2] == b"plain\n", found
    left = sorted(set(held_scratch))
    assert len(left) == 1 and len(told) == 1 and left[0] in told[0], (left, told)


def test_a_scratch_directory_that_stays_held_changes_neither_an_answer_nor_a_refusal(monkeypatch, held_scratch):
    told = told_by(monkeypatch)

    def answered() -> str:
        with gitio.scratch_directory():
            return "the answer"

    assert answered() == "the answer"
    with pytest.raises(ValueError, match="the refusal"), gitio.scratch_directory():
        raise ValueError("the refusal")
    left = list(dict.fromkeys(held_scratch))
    assert len(left) == len(told) == 2 and all(path in line for path, line in zip(left, told)), (left, told)


def test_a_reader_that_fails_still_says_why_while_its_error_file_stays_held(world, held_scratch):
    repo, commit = commit_of(world, {b"a": bytes(range(256)) * 64})
    blob = plumbing(world, repo, "rev-parse", f"{commit}:a")
    stored = repo / ".git/objects" / blob[:2] / blob[2:]
    stored.chmod(0o644)
    stored.write_bytes(stored.read_bytes()[:200])
    with pytest.raises(TesseraError) as failed:
        gitio.serve(lambda: Git(repo).objects([blob]))
    (refusal,) = failed.value.diagnostics
    assert refusal.code == "E-GIT" and "git said: fatal: " in refusal.found, refusal
    assert held_scratch, "the premise: a scratch file refused its deletion"


def test_a_git_that_does_not_start_is_refused_as_such_while_the_error_file_stays_held(world, monkeypatch, held_scratch):
    repo, commit = commit_of(world, {b"a": b"plain\n"})
    git = Git(repo)
    git.objects([f"{commit}:a"])
    held_scratch.clear()

    def popen(*args, **kwargs):
        raise gitio.SpawnRefused(OSError(errno.EAGAIN, "no process is left"))

    monkeypatch.setattr(Git, "popen", popen)
    with pytest.raises(gitio.SpawnRefused, match="no process is left"):
        gitio.serve(lambda: git.objects([f"{commit}:a"]))
    assert held_scratch, "the premise: a scratch file refused its deletion"


@pytest.mark.parametrize("held", [False, True])
def test_a_scratch_file_that_cannot_be_written_is_refused_and_never_an_empty_answer(request, held):
    """What the system refuses while the scratch is in use is no failure to delete it. A file and a folder of one name
    cannot both be written."""
    if held:
        request.getfixturevalue("held_scratch")
    assert gitio.ignored_paths({"a/.gitignore": b"b\n"}, ["a/b"]) == {"a/b"}
    with pytest.raises(OSError):
        gitio.ignored_paths({"a": b"", "a/.gitignore": b"b\n"}, ["a/b"])
