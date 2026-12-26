"""ADR-30.2.5's non-interference over the engine's answers: what `find`, `hint`, `brief` and `list` say over the file of a
view is the same whatever the view withholds, over the file alone and merged with another repository's, and no hit of
`find` names a line of a source file."""

from __future__ import annotations

import json
import shutil
from typing import Any

import pytest

from support.kbimport import cli, folder, session, stop, trust
from support.kbrepos import SEP, Sandbox
from support.withheld import A, B, POLICIES, SMALLEST, TWO, Small, committed, policy, small_repository

LINK = "[the plan](../priv/{file})"
BODY = Small("a link in a paragraph", {TWO: f"# ADR-2 — Two\n\nRead {LINK} of it.\n"}, ("remove", "allow", "redact"))
"""A case `remove` cuts today: the answers over its files show that the comparison can pass."""
SECTION, ROW = SMALLEST[8:10]
ANSWERED = (*((case, "remove", merged) for case in (BODY, *SMALLEST[:4], SECTION, ROW) for merged in (False, True)),
            *((case, dangling, False) for case in (SECTION, ROW) for dangling in POLICIES if dangling != "remove"))
"""Each case whose answers are compared, the policy of its files, and whether each is merged with another repository's: a
withheld length under each policy."""
SHOWN = ("ADR-1", "ADR-2", "ADR-3", "ADR-4", "ROW-1", "LOG-1", "LOG-3")


def questions(scope: str) -> list[tuple[str, dict[str, Any]]]:
    """What an agent asks of the folder, each key and Address after `scope`, which a merged file's reader writes, or
    nothing."""
    return [*(("brief", {"address": scope + address}) for address in (*SHOWN, A.address, B.address)),
            *(("list", {"registry": scope + key}) for key in ("adr", "row", "log")),
            *(("find", {"registry": scope + key, "words": ["plan", "initech", "lisbon"]}) for key in ("adr", "row", "log")),
            *(("find", {"registry": scope + key, "regex": "Three|Last", "list": True}) for key in ("adr", "log")),
            ("hint", {"text": f"What do {', '.join(scope + address for address in (*SHOWN, A.address))} say of it?"})]


STAMPS = ("coordinate", "fetched", "knowledge_base", "ledger_digest", "configuration")
"""The keys of an answer that name the file and its commit, which differ between two commits."""


def unstamped(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: unstamped(item) for key, item in value.items() if key not in STAMPS}
    return [unstamped(item) for item in value] if isinstance(value, list) else value


OTHER = "other"


@pytest.fixture(scope="module")
def small_clone(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("answers")
    box = Sandbox(root / "sandbox")
    try:
        yield box, small_repository(box)
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


@pytest.fixture(scope="module")
def other_file(tmp_path_factory: pytest.TempPathFactory):
    """A second repository's file, whose view withholds nothing, to merge the first one with."""
    root = tmp_path_factory.mktemp("other")
    box = Sandbox(root / "sandbox")
    try:
        clone = box.initialised(box.bare(f"{OTHER}.git"), OTHER)
        box.identity(clone)
        box.tessr(clone, "mint", "adr", "Another rule")
        box.commit_all(clone, "a rule")
        box.write(root / "views.toml", 'schema = 1\n[views.all]\ninclude = ["*"]\nhistory = true\n')
        file = root / f"{OTHER}.kb.zip"
        box.tessr(clone, "kb", "export", "all", "--policy", str(root / "views.toml"), "--out", str(file))
        yield file
    finally:
        box.stop()


@pytest.mark.parametrize(("case", "dangling", "merged"), ANSWERED, ids=lambda value: (
    "merged" if value else "alone") if isinstance(value, bool) else getattr(value, "name", value))
def test_the_answers_over_the_file_are_the_same_whatever_the_view_withholds(small_clone, other_file, tmp_path, case, dangling,
                                                                            merged):
    # refs: ADR-30.2.5, ADR-30.2.6, AC-569
    box, clone = small_clone
    box.write(tmp_path / "views.toml", policy(dangling))
    answers = []
    asked = questions(f"generated{SEP}" if merged else "")
    for secret in (A, B):
        branch = f"answers-{ANSWERED.index((case, dangling, merged))}-{secret.address}"
        graph = committed(box, clone, branch, case.tree(secret))
        file = tmp_path / f"{secret.address}.kb.zip"
        done = box.tessr(clone, "kb", "export", "public", "--policy", str(tmp_path / "views.toml"), "--tree",
                         graph["coordinate"]["commit"], "--out", str(file), check=False)
        if done.returncode:
            assert "error[E-KB-RESIDUE]" in done.stderr, done.stderr
            return
        files = [file, other_file] if merged else [file]
        held = folder(tmp_path / secret.address / "kb", files, trust(trusted=tuple(item.name for item in files)))
        if merged:
            one = tmp_path / f"{secret.address}-merged.kb.zip"
            run = cli(box, held.parent, "kb", "merge", str(held), "--out", str(one))
            assert run.returncode == 0, run.stderr
            held = folder(tmp_path / f"{secret.address}-merged" / "kb", [one], trust(trusted=(one.name,)))
        try:
            answers.append(session(box, held.parent, asked, env={"TESSR_KB_DIR": str(held)})[1])
        finally:
            stop(box, held)
    for (tool, arguments), answer in zip(asked, answers[0]):
        assert answer.refused == ("PRIV-" in str(arguments.get("address"))), (tool, arguments, answer)
    leaks = [f"{tool} {arguments} answers {secret.file}" for secret, answered in zip((A, B), answers)
             for (tool, arguments), answer in zip(asked, answered)
             if secret.file in json.dumps(answer.value, ensure_ascii=False)]
    assert not leaks, "\n".join(leaks)
    hits = [hit for (tool, _), answer in zip(asked, answers[0]) if tool == "find" for hit in answer.value["hits"]]
    assert hits and not [hit for hit in hits if hit["lines"] is not None], hits
    for question, one, other in zip(asked, *answers):
        if "PRIV-" not in str(question):
            assert unstamped(one.value) == unstamped(other.value), question
