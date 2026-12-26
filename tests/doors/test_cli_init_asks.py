"""AC-366 and AC-367: `tessr init` asks on a terminal, each drafted line a default the user confirms or changes, every
answer checked where it is given; with no terminal it refuses `E-INIT-ASK`; `--plan` prints the proposal and the bytes
it would write; `--defaults` takes every default (ADR-26.2.23, RUL-164, RUL-165).

A terminal is a pseudo-terminal for standard input and output (`support.terminal.Asked`), standard error a pipe, so
each test reads the questions as a user would and types each answer. The terminal echoes nothing: what it shows is
what `tessr` printed, each question followed by one space, a refused answer's reason on its own line before the
question again. Every file a run writes is compared byte for byte with the file the other routes write: one writer
renders the answers, whoever gives them."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from support.check import shim
from support.terminal import POSIX_ONLY, Asked, late_interrupted
from support.world import World, run_bounded, write_lf
from tessr.doors.client import Client

pytestmark = POSIX_ONLY

CONFIG = ".tessera/registries.toml"
SOURCE = Path(__file__).resolve().parents[2] / "src/tessr"
FIXTURE = {
    "docs/roadmap/RM-1.md": "# RM-1\n",
    "technical_docs/history/adr-v1/0001-a.md": "# ADR 0001: A\n",
    "technical_docs/history/adr-v1/0002-b.md": "# ADR 0002: B\n",
    "technical_docs/adr/001-x.md": "# X\n",
    "technical_docs/change_requests/CR-1-a.md": "# A\n",
    "technical_docs/change_requests/CR-2-b.md": "# B\n",
}
"""AC-366's repository: a recognised folder, `docs/roadmap`; `technical_docs/adr`, recognised by its last component; a
numbered folder recognised by no name, `change_requests`; and a history titled under `ADR`, the prefix of `adr`."""
PROJECT = "Project name [acme]"
SCOPE = "Scope [acme] (from origin's URL)"
"""The scope `init` derives from the remote's URL, `acme.git` (ADR-33.2.1), asked after the project's name."""
ROADMAP = "docs/roadmap: 1 file. Declare it as a registry? [Y/n]"
ADR = "technical_docs/adr: 1 file. Declare it as a registry? [Y/n]"
CHANGES = ("technical_docs/change_requests: 2 numbered documents (CR). Declare it, exclude it, or judge it as it "
           "stands? [judge]")
HISTORY = ("technical_docs/history/adr-v1: 2 numbered documents titled under ADR, the prefix of adr. Declare it, "
           "exclude it, or judge it as it stands? [exclude]")
HISTORY_PATTERN = "  pattern [technical_docs/history/adr-v1/**]"
QUESTIONS = (PROJECT, SCOPE, ROADMAP, "  key [roadmap]", "  prefix [RM]", "  title [Roadmap items]", ADR, "  key [adr]",
             "  prefix [ADR]", "  title [Architecture decision records]", CHANGES, HISTORY, HISTORY_PATTERN)
"""AC-366's questions, in its order, each with its default in brackets."""
ENTER = tuple((question, "") for question in QUESTIONS)
"""Enter on every question."""
ASK_REFUSAL = ("tessr: error[E-INIT-ASK]: .tessera/registries.toml: the draft holds decisions its owner makes, and no "
               "terminal is here to ask them; expected a terminal, or the answers written, found neither.\n"
               "  next: to take every default, when the repository's owner chose them: tessr init --defaults; to "
               "answer in writing, print the proposal for the repository's owner and save the answers as "
               ".tessera/registries.toml: tessr init --plan\n")
ENDED_REFUSAL = ("tessr: error[E-INIT-ASK]: .tessera/registries.toml: the input ended before every question was "
                 "answered, and nothing was written; expected an answer to pattern, found the end of input.\n"
                 + ASK_REFUSAL.split("\n", 1)[1])
"""An end of input at AC-366's last question (ADR-26.2.24.2): its own message, the `next:` unchanged."""
LANDING_NEXT = ('git add .tessera/registries.toml && git commit -m "Declare Tessera registries"'
                ' -- .tessera/registries.toml && git push origin main && '
                "tessr init")
NOTHING_NEXT = ("next: to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix "
                "<PREFIX>")
WIDENED = "technical_docs/history/**"


def acme(world: World, name: str = "acme", files: dict[str, str] | None = None) -> Path:
    """A clone named `name` of a remote whose HEAD names `main`, which holds `files` (AC-366's by default) and no
    `.tessera/`."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in (FIXTURE if files is None else files).items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name)


def copy(world: World, repo: Path, name: str) -> Path:
    """A copy of the clone `repo` in a folder `name` beside it, under the clone's own folder name, so that the project
    name derived from it is the same; its engine state left behind."""
    target = repo.parent / name / repo.name
    shutil.copytree(repo, target, symlinks=True, ignore=shutil.ignore_patterns("tessera"))
    world.clones.append(target)
    return target


def asked(world: World, repo: Path, answers: tuple[tuple[str, str], ...], *argv: str) -> Asked:
    """`tessr init <argv>` on a terminal, each question of `answers` awaited, then its answer typed: what the terminal
    printed before each question is exactly the space after the question before, so no other line, question or
    reason comes between them. A refusal is given as a question whose text holds its reason line."""
    terminal = Asked(world, repo, "init", *argv)
    for position, (question, answer) in enumerate(answers):
        shown = terminal.answer(question, answer)
        assert shown == ("" if position == 0 else " ") + question, f"expected {question!r}, read {shown!r}; " \
            + terminal.printed()
    return terminal


def written(repo: Path) -> bytes:
    return (repo / CONFIG).read_bytes()


def refused(reason: str, question: str) -> str:
    """The question asked again after a refused answer: its reason on its own line, then the question."""
    return f"refused: {reason}\n{question}"


def worktree_files(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def text_lines(data: bytes) -> list[str]:
    return data.decode("utf-8").splitlines()


def test_ac366_init_asks_each_question_in_order_with_its_default_in_brackets(world):
    repo = acme(world)
    done = asked(world, repo, ENTER).finish()
    assert done.code == 0, done.shown()
    printed = text_lines(done.out)
    assert printed[0] == f" drafted {CONFIG}" and printed[-1] == f"next: {LANDING_NEXT}", done.shown()


def test_ac366_enter_on_every_question_writes_the_bytes_of_defaults_and_of_the_plan(world):
    repo = acme(world)
    twin = copy(world, repo, "twin")
    assert asked(world, repo, ENTER).finish().code == 0
    defaulted = world.tessr(twin, "init", "--defaults")
    assert defaulted.code == 0, defaulted.out + defaulted.err
    assert written(repo) == written(twin), f"terminal:\n{written(repo)!r}\n--defaults:\n{written(twin)!r}"
    (twin / CONFIG).unlink()
    plan = world.tessr(twin, "init", "--plan")
    assert plan.code == 0 and not (twin / CONFIG).exists(), plan.out + plan.err
    assert plan.out.split(f"would write {CONFIG}:\n", 1)[1].encode("utf-8") == written(repo), plan.out


def test_ac366_each_answer_changes_the_line_it_answers(world):
    repo = acme(world)
    answers = ((PROJECT, ""), (SCOPE, ""), (ROADMAP, ""), ("  key [roadmap]", ""), ("  prefix [RM]", "ROAD"),
               ("  title [Roadmap items]", ""), (ADR, "n"), (CHANGES, "exclude"),
               ("  pattern [technical_docs/change_requests/**]", ""),
               ("technical_docs/history/adr-v1: 2 numbered documents. Declare it, exclude it, or judge it as it stands? "
                "[judge]", "exclude"),
               (HISTORY_PATTERN, WIDENED))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    drafted = tomllib.loads(written(repo).decode("utf-8"))
    assert drafted["registries"]["roadmap"]["prefix"] == "ROAD", drafted
    assert "adr" not in drafted["registries"], drafted
    assert drafted["citations"]["exclude"] == ["technical_docs/change_requests/**", WIDENED], drafted
    assert b'prefix = "ROAD"\n' in written(repo)
    printed = [line.strip() for line in text_lines(done.out)]
    assert ('excluded: technical_docs/change_requests holds 2 numbered documents: "technical_docs/change_requests/**" '
            "is in citations.exclude") in printed, printed
    assert not any(line.startswith("not declared: technical_docs/change_requests") for line in printed), printed


def test_ac366_a_numbered_folder_judged_at_a_terminal_says_so_and_defaults_keep_its_declaration(world, tmp_path):
    """A numbered folder `init` does not recognise, answered `judge` by Enter at a terminal, prints `judged as it
    stands: <folder>`, never the `not declared:` line that names its declaration, which `--defaults`, asking nothing,
    still prints."""
    repo = acme(world)
    twin = copy(world, repo, "twin")
    done = asked(world, repo, ENTER).finish()
    assert done.code == 0, done.shown()
    printed = [line.strip() for line in text_lines(done.out)]
    assert "judged as it stands: technical_docs/change_requests" in printed, printed
    assert not any(line.startswith("not declared: technical_docs/change_requests") for line in printed), printed
    defaulted = world.tessr(twin, "init", "--defaults")
    assert defaulted.code == 0, defaulted.out + defaulted.err
    assert ("not declared: technical_docs/change_requests holds 2 numbered documents: tessr setup declare "
            "technical_docs/change_requests --key change-requests --prefix CR") in defaulted.out.splitlines(), \
        defaulted.out


def test_ac366_with_adr_declined_the_history_is_no_second_numbering_and_its_default_is_judge(world):
    """The history's question follows the answers before it: with `adr` declined, no drafted prefix is numbered twice,
    so its default is to judge it as it stands, and Enter excludes nothing."""
    repo = acme(world)
    answers = ((PROJECT, ""), (SCOPE, ""), (ROADMAP, ""), ("  key [roadmap]", ""), ("  prefix [RM]", ""),
               ("  title [Roadmap items]", ""), (ADR, "n"), (CHANGES, ""),
               ("technical_docs/history/adr-v1: 2 numbered documents. Declare it, exclude it, or judge it as it stands? "
                "[judge]", ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    assert "citations" not in tomllib.loads(written(repo).decode("utf-8")), written(repo)


@pytest.mark.parametrize("held", ["ledger", "floor"])
def test_ac366_a_prefix_a_ledger_or_a_floor_records_is_refused_where_given(world, held):
    repo = acme(world)
    blob_refs = {"ledger": ("refs/tessera/fetched/origin/old", {"prefixes": "OLD\n"}),
                 "floor": ("refs/tessera/fetched-floor/origin/OLD", {"prefix": "OLD\n", "counter": "4\n",
                                                                    "purged": ""})}
    ref, files = blob_refs[held]
    world.git(repo, "update-ref", ref, commit_of(world, repo, files))
    why = ("OLD recorded by the ledger refs/tessera/alloc/old" if held == "ledger"
           else "OLD recorded by the floor refs/tessera/floor/OLD")
    answers = ((PROJECT, ""), (SCOPE, ""), (ROADMAP, ""), ("  key [roadmap]", ""), ("  prefix [RM]", "OLD"),
               (refused(why, "  prefix [RM]"), "ROAD"), ("  title [Roadmap items]", ""), (ADR, "n"),
               (CHANGES, ""), ("technical_docs/history/adr-v1: 2 numbered documents. Declare it, exclude it, or judge "
                               "it as it stands? [judge]", ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    assert tomllib.loads(written(repo).decode("utf-8"))["registries"]["roadmap"]["prefix"] == "ROAD"


def commit_of(world: World, repo: Path, files: dict[str, str]) -> str:
    """A commit whose tree holds `files` at its root, written with git's plumbing: what `init` reads of a Ledger (its
    `prefixes`) or of a floor (its `prefix`, `counter` and `purged`)."""
    lines = []
    for name, text in sorted(files.items()):
        path = repo.parent / f"{repo.name}.{name}"
        write_lf(path, text)
        lines.append(f"100644 blob {world.git(repo, 'hash-object', '-w', str(path))}\t{name}")
        path.unlink()
    made = run_bounded(["git", "mktree"], cwd=repo, env=world.env, input=("\n".join(lines) + "\n").encode("utf-8"),
                       capture_output=True)
    assert made.returncode == 0, made.stderr
    return world.git(repo, "commit-tree", made.stdout.decode("utf-8").strip(), "-m", "held")


def run_shell(world: World, repo: Path, line: str, tmp_path: Path) -> subprocess.CompletedProcess:
    """`line`, a `next:` as printed, run with `sh` from `repo`'s root, `tessr` this checkout's."""
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def test_ac366_a_refused_answer_prints_its_reason_and_asks_again(world):
    repo = acme(world)
    answers = ((PROJECT, ""), (SCOPE, ""), (ROADMAP, "maybe"), (refused("maybe is none of y, n", ROADMAP), ""),
               ("  key [roadmap]", "Road Map"),
               (refused("Road Map is no key: a lowercase letter, then up to 31 lowercase letters, digits or -",
                        "  key [roadmap]"), ""),
               ("  prefix [RM]", ""), ("  title [Roadmap items]", "   "),
               (refused("the title is empty", "  title [Roadmap items]"), ""),
               (ADR, ""), ("  key [adr]", ""), ("  prefix [ADR]", ""), ("  title [Architecture decision records]", ""),
               (CHANGES, "maybe"), (refused("maybe is none of declare, exclude, judge", CHANGES), "declare"),
               ("  key [change-requests]", ""), ("  prefix [CR]", "ADR"),
               (refused("ADR already declared at technical_docs/adr", "  prefix [CR]"), ""),
               (HISTORY, ""), (HISTORY_PATTERN, "nothing/**"),
               (refused("nothing/** matches no tracked file", HISTORY_PATTERN), ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    drafted = tomllib.loads(written(repo).decode("utf-8"))
    assert {key: table["prefix"] for key, table in drafted["registries"].items()} == {
        "roadmap": "RM", "adr": "ADR", "change-requests": "CR"}, drafted
    assert drafted["registries"]["change-requests"]["title"] == "Change requests", drafted
    assert drafted["citations"]["exclude"] == ["technical_docs/history/adr-v1/**"], drafted


@pytest.mark.parametrize("stop", ["end of input", "interrupt"])
def test_ac366_an_end_of_input_or_an_interrupt_before_the_last_answer_writes_nothing(world, stop):
    repo = acme(world)
    before = worktree_files(repo)
    terminal = asked(world, repo, ENTER[:-1])
    if stop == "end of input":
        terminal.end_input(f" {QUESTIONS[-1]}")
    else:
        terminal.interrupt(f" {QUESTIONS[-1]}")
    done = terminal.finish()
    assert worktree_files(repo) == before and not (repo / ".tessera").exists(), done.shown()
    if stop == "end of input":
        assert (done.code, done.err.decode("utf-8")) == (1, ENDED_REFUSAL), done.shown()
    else:
        assert (done.code, done.err) == (130, b""), done.shown()


NO_FOLDER = {"README.md": "# Acme\n"}
FALLBACK = "No folder of documents. Create docs/adr as a registry of decision records? [Y/n]"


def test_ac299_at_a_terminal_records_at_the_root_get_no_docs_adr_question_and_are_drafted_where_they_stand(world):
    repo = acme(world, files={"adr-001-use-adrs.md": "# 1. Use ADRs\n", "adr-002-cache.md": "# 2. Cache\n",
                              **NO_FOLDER})
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, ""))).finish()
    assert done.code == 0, done.shown()
    assert tomllib.loads(written(repo).decode("utf-8"))["registries"]["adr"]["storage"]["path"] == ".", done.shown()


def test_ac366_with_no_folder_of_documents_it_asks_for_docs_adr_and_n_declares_nothing(world):
    repo = acme(world, files=NO_FOLDER)
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (FALLBACK, "n"))).finish()
    assert (done.code, text_lines(done.out)) == (0, [" nothing declared", NOTHING_NEXT]), done.shown()
    assert not (repo / ".tessera").exists(), done.shown()
    again = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (FALLBACK, ""))).finish()
    assert again.code == 0, again.shown()
    assert tomllib.loads(written(repo).decode("utf-8"))["registries"]["adr"]["storage"]["path"] == "docs/adr"
    (repo / CONFIG).unlink()
    (repo / "docs/adr").mkdir(parents=True)
    declared = world.tessr(repo, "setup", "declare", "docs/adr")
    assert declared.code == 0, declared.out + declared.err


PROSE = {"handbook/onboarding/welcome.md": "# Welcome\n", "notes/weekly.md": "# Weekly\n", **NO_FOLDER}
PROSE_FALLBACK = ("2 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision "
                  "records? [y/N]")
PROSE_REFUSAL = ("tessr: error[E-INIT-EMPTY]: .tessera/registries.toml: init recognises none of your folders of "
                 "documents, and creates docs/adr beside them only on a yes; expected a folder it recognises, or yes to "
                 "docs/adr, found 2 folders of documents, none numbered or recognised.\n"
                 "  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; if you "
                 "have none yet: mkdir -p docs/adr && tessr setup declare docs/adr\n")


def test_ac366_beside_folders_of_prose_it_asks_for_docs_adr_enter_refuses_init_empty_and_y_declares_it(world):
    repo = acme(world, files=PROSE)
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (PROSE_FALLBACK, ""))).finish()
    assert (done.code, done.err.decode("utf-8")) == (1, PROSE_REFUSAL), done.shown()
    assert not (repo / ".tessera").exists(), done.shown()
    again = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (PROSE_FALLBACK, "y"))).finish()
    assert again.code == 0, again.shown()
    assert tomllib.loads(written(repo).decode("utf-8"))["registries"]["adr"]["storage"]["path"] == "docs/adr", \
        again.shown()
    assert (repo / ".git/hooks/pre-commit").is_file(), again.shown()


def test_ac366_with_a_configuration_present_init_asks_nothing_and_runs_its_other_steps(world):
    repo = acme(world)
    twin = copy(world, repo, "twin")
    assert world.tessr(repo, "init", "--defaults").code == 0
    assert world.tessr(twin, "init", "--defaults").code == 0
    on_pipe = world.tessr(twin, "init")
    terminal = Asked(world, repo, "init")
    done = terminal.finish()
    assert done.code == on_pipe.code == 1, done.shown()
    assert done.out.decode("utf-8") == on_pipe.out and done.err.decode("utf-8") == on_pipe.err, done.shown()
    assert f"next: {LANDING_NEXT}" in on_pipe.err, on_pipe.err


def test_ac366_two_runs_given_the_same_answers_write_the_same_bytes(world):
    repo = acme(world)
    twin = copy(world, repo, "twin")
    answers = ((PROJECT, "acme-docs"), (SCOPE, ""), (ROADMAP, ""), ("  key [roadmap]", "road"), ("  prefix [RM]", "ROAD"),
               ("  title [Roadmap items]", "Road"), (ADR, ""), ("  key [adr]", ""), ("  prefix [ADR]", ""),
               ("  title [Architecture decision records]", ""), (CHANGES, "exclude"),
               ("  pattern [technical_docs/change_requests/**]", ""), (HISTORY, ""), (HISTORY_PATTERN, WIDENED))
    for clone in (repo, twin):
        done = asked(world, clone, answers).finish()
        assert done.code == 0, done.shown()
    assert written(repo) == written(twin)
    drafted = tomllib.loads(written(repo).decode("utf-8"))
    assert (drafted["project"]["name"], list(drafted["registries"])) == ("acme-docs", ["road", "adr"]), drafted


def history_answered(world: World, answers: tuple[tuple[str, str], ...]) -> list[str]:
    """The lines `init` prints on a terminal after AC-366's questions, Enter on each up to the history's, then
    `answers`; the run exits 0."""
    repo = acme(world)
    done = asked(world, repo, ENTER[:QUESTIONS.index(HISTORY)] + answers).finish()
    assert done.code == 0, done.shown()
    return [line.strip() for line in text_lines(done.out)]


def test_ac366_a_second_numbering_excluded_at_a_terminal_says_it_is_excluded_with_the_pattern_as_answered(world):
    """ADR-26.2.21: once the draft holds the exclusion, the line says so, with the pattern as answered, and no line
    advises it."""
    printed = history_answered(world, ((HISTORY, ""), (HISTORY_PATTERN, WIDENED)))
    assert ("excluded: technical_docs/history/adr-v1 holds 2 numbered documents titled under ADR, the prefix of adr at "
            f'technical_docs/adr: "{WIDENED}" is in citations.exclude') in printed, printed
    assert [line for line in printed if "citations.exclude" in line or "if it is a history" in line] == [
        "excluded: technical_docs/history/adr-v1 holds 2 numbered documents titled under ADR, the prefix of adr at "
        f'technical_docs/adr: "{WIDENED}" is in citations.exclude'], printed


def test_ac366_a_second_numbering_judged_at_a_terminal_says_it_is_judged_as_it_stands(world):
    printed = history_answered(world, ((HISTORY, "judge"),))
    assert "judged as it stands: technical_docs/history/adr-v1" in printed, printed
    assert not any("citations.exclude" in line or line.startswith("not declared: technical_docs/history")
                   for line in printed), printed


def test_ac366_a_second_numbering_declared_at_a_terminal_prints_its_drafted_line(world):
    printed = history_answered(world, ((HISTORY, "declare"), ("  key [adr-v1]", ""), ("  prefix", "OLD")))
    drafted = [line for line in printed if line.startswith("drafted adr-v1 at technical_docs/history/adr-v1: ")]
    assert drafted == ["drafted adr-v1 at technical_docs/history/adr-v1: 2 files, {n:04}-{title}.md"], printed
    assert not any(line.startswith(("excluded: technical_docs/history", "judged as it stands: technical_docs/history",
                                    "not declared: technical_docs/history")) for line in printed), printed


def test_ac366_a_folders_question_counts_the_files_its_drafted_line_counts_a_readme_left_out_by_both(world):
    """AC-366: the proposed `exclude` leaves `README.md` out, so neither the question nor the `drafted` line counts
    it."""
    repo = acme(world, files={"technical_docs/adr/001-x.md": "# X\n", "technical_docs/adr/002-y.md": "# Y\n",
                              "technical_docs/adr/README.md": "# Decision records\n"})
    question = "technical_docs/adr: 2 files. Declare it as a registry? [Y/n]"
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (question, ""), ("  key [adr]", ""), ("  prefix [ADR]", ""),
                               ("  title [Architecture decision records]", ""))).finish()
    assert done.code == 0, done.shown()
    assert "drafted adr at technical_docs/adr: 2 files, {n:03}-{title}.md" in [
        line.strip() for line in text_lines(done.out)], done.shown()
    assert tomllib.loads(written(repo).decode("utf-8"))["registries"]["adr"]["storage"]["exclude"] == ["README.md"]


@pytest.mark.parametrize("argv", [(), ("--json",)], ids=["text", "json"])
def test_ac367_without_a_terminal_init_refuses_and_writes_nothing(world, argv):
    repo = acme(world)
    before = worktree_files(repo)
    result = world.tessr(repo, "init", *argv)
    assert result.code == 1 and worktree_files(repo) == before, result.out + result.err
    if argv:
        answer = result.json()
        assert (answer["refused"], answer["error"]["code"], answer["steps"]) == ("draft", "E-INIT-ASK", []), answer
    else:
        assert (result.out, result.err) == ("", ASK_REFUSAL), result.out + result.err


def test_ac367_the_one_message_naming_defaults_is_e_init_ask_next():
    """`--defaults` is named by its option and by `E-INIT-ASK`'s `next:` alone, which says the owner chose them
    (ADR-26.2.23): no other string `tessr` prints names it. Every string constant of the package is read but a string
    standing alone as a statement, a docstring, which nothing prints."""
    named = []
    for path in sorted(SOURCE.rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        docstrings = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        named += [f"{path.relative_to(SOURCE)}:{node.lineno}" for node in ast.walk(tree)
                  if isinstance(node, ast.Constant) and isinstance(node.value, str) and "--defaults" in node.value
                  and id(node) not in docstrings]
    wire = (SOURCE / "foundation/wire.py").read_text("utf-8").splitlines()
    assert named == ["doors/cli.py:" + str(next(
        number for number, line in enumerate((SOURCE / "doors/cli.py").read_text("utf-8").splitlines(), start=1)
        if 'add_argument("--defaults"' in line))] + [f"foundation/wire.py:{number}" for number, line in
                                                     enumerate(wire, start=1) if "{command} --defaults" in line], named


def test_ac367_the_plan_prints_the_proposal_and_the_bytes_defaults_writes_and_asks_and_writes_nothing(world):
    repo = acme(world)
    twin = copy(world, repo, "twin")
    before = worktree_files(repo)
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0 and worktree_files(repo) == before, plan.out + plan.err
    on_terminal = Asked(world, repo, "init", "--plan").finish()
    assert (on_terminal.code, on_terminal.out.decode("utf-8")) == (0, plan.out), on_terminal.shown()
    assert world.tessr(twin, "init", "--defaults").code == 0
    shown, _, draft = plan.out.partition(f"would write {CONFIG}:\n")
    assert draft.encode("utf-8") == written(twin), plan.out
    assert text_lines(shown.encode("utf-8")) == [
        "init would ask, and this plan takes each default in brackets:", *(f"  {question}" for question in QUESTIONS),
        "not declared: technical_docs/change_requests holds 2 numbered documents: tessr setup declare "
        "technical_docs/change_requests --key change-requests --prefix CR",
        "would exclude: technical_docs/history/adr-v1 holds 2 numbered documents titled under ADR, the prefix of adr "
        'at technical_docs/adr: "technical_docs/history/adr-v1/**" is in citations.exclude',
        'would draft cite_policy = "strict" for adr: the tree holds another numbering of ADR '
        "(technical_docs/history/adr-v1 …), so a padded id is refused, never read as ADR's; set cite_policy = "
        '"relaxed" to read every padding'], plan.out
    answer = world.tessr(repo, "init", "--plan", "--json").json()
    assert answer["steps"][0]["answer"]["draft"].encode("utf-8") == written(twin), answer
    assert answer["steps"][0]["answer"]["questions"] == list(QUESTIONS), answer
    assert answer["next"] is None and worktree_files(repo) == before, answer


def test_ac367_the_plan_saved_with_its_answers_written_gives_the_terminals_configuration_and_lands(world, tmp_path):
    repo = acme(world)
    twin = copy(world, repo, "twin")
    draft = world.tessr(repo, "init", "--plan", "--json").json()["steps"][0]["answer"]["draft"]
    (repo / ".tessera").mkdir()
    write_lf(repo / CONFIG, draft.replace("technical_docs/history/adr-v1/**", WIDENED))
    terminal = asked(world, twin, ENTER[:-1] + ((HISTORY_PATTERN, WIDENED),)).finish()
    assert terminal.code == 0, terminal.shown()
    assert written(repo) == written(twin)
    chained = world.tessr(repo, "init")
    assert chained.code == 1 and f"  next: {LANDING_NEXT}\n" in chained.err, chained.out + chained.err
    assert chained.err.startswith("tessr: error[E-CONFIG-SOURCE]: "), chained.err
    landed = run_shell(world, repo, LANDING_NEXT, tmp_path)
    assert landed.returncode == 0, landed.stdout + landed.stderr
    assert world.git(repo, "rev-parse", "HEAD") == world.git(repo, "rev-parse", "origin/main")
    assert world.git(repo, "show", f"origin/main:{CONFIG}") + "\n" == written(twin).decode("utf-8")


def test_ac367_defaults_asks_nothing_terminal_or_not(world):
    repo = acme(world)
    twin = copy(world, repo, "twin")
    done = Asked(world, repo, "init", "--defaults").finish()
    assert done.code == 0 and text_lines(done.out)[0] == f"drafted {CONFIG}", done.shown()
    assert world.tessr(twin, "init", "--defaults").code == 0
    assert written(repo) == written(twin)


def test_ac367_with_a_draft_init_on_a_pipe_asks_nothing_and_refuses_what_it_refused_before(world, tmp_path):
    repo = acme(world)
    assert world.tessr(repo, "init", "--defaults").code == 0
    first = world.tessr(repo, "init")
    assert first.code == 1 and "error[E-CONFIG-SOURCE]" in first.err and "E-INIT-ASK" not in first.err, first.err
    landed = run_shell(world, repo, LANDING_NEXT, tmp_path)
    assert landed.returncode == 0, landed.stdout + landed.stderr
    again = world.tessr(repo, "init", "--json")
    assert again.code == 0 and [step["step"] for step in again.json()["steps"]] == [
        "draft", "validate", "converge", "hooks"], json.dumps(again.json())


# -- What decides that init asks, and what it asks of a preset's table ------------------------------------------------

def test_init_asks_only_when_standard_input_and_output_are_both_a_terminal_and_json_is_not_given(world):
    """A terminal on standard input alone, or `--json` on a terminal, is nobody to ask: `E-INIT-ASK`, nothing written."""
    repo = acme(world)
    master, slave = os.openpty()
    try:
        piped = run_bounded([sys.executable, "-m", "tessr", "init"], cwd=repo, env={**world.env, "NO_COLOR": "1"},
                            stdin=slave, capture_output=True, encoding="utf-8")
    finally:
        os.close(slave)
        os.close(master)
    assert (piped.returncode, piped.stdout, piped.stderr) == (1, "", ASK_REFUSAL), piped.stdout + piped.stderr
    as_json = Asked(world, repo, "init", "--json").finish()
    assert as_json.code == 1 and json.loads(as_json.out)["error"]["code"] == "E-INIT-ASK", as_json.shown()
    assert not (repo / ".tessera").exists()


def test_a_key_a_ledger_records_is_refused_where_given(world):
    repo = acme(world)
    world.git(repo, "update-ref", "refs/tessera/fetched/origin/roadmap", commit_of(world, repo, {"prefixes": "RM\n"}))
    held = "[y/N]"
    answers = ((PROJECT, ""), (SCOPE, ""), (ROADMAP.replace("[Y/n]", held), "y"), ("  key [roadmap]", ""),
               (refused("roadmap recorded by the ledger refs/tessera/alloc/roadmap", "  key [roadmap]"), "road"),
               ("  prefix [RM]", ""),
               (refused("RM recorded by the ledger refs/tessera/alloc/roadmap", "  prefix [RM]"), "ROAD"),
               ("  title [Roadmap items]", ""), (ADR, "n"), (CHANGES, ""),
               ("technical_docs/history/adr-v1: 2 numbered documents. Declare it, exclude it, or judge it as it stands? "
                "[judge]", ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    drafted = tomllib.loads(written(repo).decode("utf-8"))["registries"]
    assert (list(drafted), drafted["road"]["prefix"]) == (["road"], "ROAD"), drafted


def test_a_presets_table_moved_to_a_recognised_folder_takes_the_prefix_and_title_answered(world):
    """`--preset decisions` declares `adr` at `docs/adr`, which holds no file: the recognised `technical_docs/adr`
    takes that table, its prefix and title defaulting to the preset's, each answer written in place."""
    repo = acme(world, files={"technical_docs/adr/001-x.md": "# X\n"})
    twin = copy(world, repo, "twin")
    answers = ((PROJECT, ""), (SCOPE, ""), (ADR, ""), ("  key [adr]", ""), ("  prefix [ADR]", "DEC"),
               ("  title [Architecture decision records]", "Decisions"))
    done = asked(world, repo, answers, "--preset", "decisions").finish()
    assert done.code == 0, done.shown()
    assert "drafted adr at technical_docs/adr (moved from docs/adr): 1 file, {n:03}-{title}.md" in \
        done.out.decode("utf-8"), done.shown()
    adr = tomllib.loads(written(repo).decode("utf-8"))["registries"]["adr"]
    assert (adr["prefix"], adr["title"], adr["storage"]["path"]) == ("DEC", "Decisions", "technical_docs/adr"), adr
    assert world.tessr(twin, "init", "--defaults", "--preset", "decisions").code == 0
    assert written(repo) == written(twin).replace(b'prefix = "ADR"', b'prefix = "DEC"').replace(
        b'title = "Architecture decision records"', b'title = "Decisions"')


@pytest.mark.parametrize("body", [{"plan": "yes"}, {"defaults": 1}, {"answers": "y"}, {"answers": ["y", 2]}],
                         ids=["plan", "defaults", "answers", "answer"])
def test_the_engine_refuses_an_init_request_whose_fields_are_not_their_types(world, body):
    repo = acme(world)
    world.clones.append(repo)
    status, answer = Client(repo).request("POST", "/v1/init", {"preset": None, **body})
    assert answer["error"]["code"] == "E-CLI-USAGE" and not (repo / ".tessera").exists(), (status, answer)


def test_a_project_name_and_a_prefix_outside_the_configurations_grammar_are_refused_where_given(world):
    repo = acme(world, files={"docs/roadmap/RM-1.md": "# RM-1\n"})
    answers = ((PROJECT, "My Project"),
               (refused("My Project is no project name: a lowercase letter, then up to 63 lowercase letters, digits "
                        "or -", PROJECT), "acme-docs"), (SCOPE, ""),
               (ROADMAP, ""), ("  key [roadmap]", ""), ("  prefix [RM]", "road"),
               (refused("road is no prefix: a capital letter, then up to 7 capital letters or digits", "  prefix [RM]"),
                "ROAD9"), ("  title [Roadmap items]", ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    drafted = tomllib.loads(written(repo).decode("utf-8"))
    assert (drafted["project"]["name"], drafted["registries"]["roadmap"]["prefix"]) == ("acme-docs", "ROAD9"), drafted


def test_declining_the_only_folder_recognised_declares_nothing_and_writes_nothing(world):
    repo = acme(world, files={"docs/roadmap/RM-1.md": "# RM-1\n"})
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (ROADMAP, "n"))).finish()
    assert (done.code, text_lines(done.out)) == (0, [" nothing declared", NOTHING_NEXT]), done.shown()
    assert not (repo / ".tessera").exists(), done.shown()


def test_a_preset_asks_no_default_registry_where_no_folder_holds_documents(world):
    """A preset declares its registries, so a repository holding no folder of documents is asked its project name
    and its scope alone."""
    repo = acme(world, files=NO_FOLDER)
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, "")), "--preset", "decisions").finish()
    assert done.code == 0 and text_lines(done.out)[0] == f" drafted {CONFIG}", done.shown()
    assert list(tomllib.loads(written(repo).decode("utf-8"))["registries"]) == ["design-notes", "adr"]


# -- AC-374 (ADR-26.2.24.2): the preconditions before the questions, the options carried, the end of input, the plan --

DN = {"docs/dn/DN-001.md": "# One\n", "docs/dn/DN-002.md": "# Two\n"}
"""AC-374's repository: one folder of documents, `docs/dn`, which `init` does not recognise."""
DN_QUESTION = "docs/dn: 2 numbered documents (DN). Declare it, exclude it, or judge it as it stands? [judge]"
UNCOMMENT_NEXT = "uncomment the table of each folder to declare in .tessera/registries.toml, then run again: tessr init"
DECLARE_DN = "tessr setup declare docs/dn --key dn --prefix DN"
INIT_EMPTY_GENERIC = ("if your documents are in a folder, as a not declared: line above names it: tessr setup "
                      "declare <folder> --prefix <PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup "
                      "declare docs/adr")


def plan_bytes(world: World, repo: Path) -> str:
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0 and not (repo / ".tessera").exists(), plan.out + plan.err
    return plan.out.split(f"would write {CONFIG}:\n", 1)[1]


def uncommented(text: str) -> str:
    """`text` with `# ` removed from the start of each line of a commented table: every line after a `# To exclude
    it` line, up to the next line that is no comment."""
    out, inside = [], False
    for line in text.splitlines(keepends=True):
        if line.startswith("# To exclude it"):
            inside = True
            out.append(line)
            continue
        inside = inside and line.startswith("#")
        out.append(line.removeprefix("# ") if inside else line)
    return "".join(out)


def test_ac374_the_plan_prints_the_question_and_the_declarations_tables_commented(world, tmp_path):
    repo = acme(world, files=DN)
    twin = copy(world, repo, "twin")
    text = plan_bytes(world, repo)
    assert f"# {DN_QUESTION}\n" in text, text
    declared = world.tessr(twin, "setup", "declare", "docs/dn", "--key", "dn", "--prefix", "DN", env=shim(tmp_path))
    assert declared.code == 0, declared.out + declared.err
    tables = written(twin).decode("utf-8").split("\n[registries.dn]\n", 1)[1]
    commented = "".join(f"# {line}" if line.strip() else "#\n"
                        for line in ("[registries.dn]\n" + tables).splitlines(keepends=True))
    assert commented in text, f"expected the tables setup declare writes, commented:\n{commented}\nin:\n{text}"
    assert all(line.startswith("# ") for line in commented.splitlines() if line != "#"), commented
    answer = world.tessr(repo, "init", "--plan", "--json")
    assert answer.code == 0 and answer.json()["steps"][0]["answer"]["draft"] == text, answer.out


def test_ac374_the_plan_uncommented_gives_the_terminals_configuration_and_saved_unchanged_refuses_init_empty(world):
    repo = acme(world, files=DN)
    twin, unchanged = copy(world, repo, "twin"), copy(world, repo, "unchanged")
    text = plan_bytes(world, repo)
    done = asked(world, twin, ((PROJECT, ""), (SCOPE, ""), (DN_QUESTION, "declare"), ("  key [dn]", ""),
                               ("  prefix [DN]", ""))).finish()
    assert done.code == 0, done.shown()
    for hook in ("pre-commit", "pre-merge-commit", "post-merge", "post-rewrite"):
        (twin / ".git/hooks" / hook).unlink()  # the terminal's draft wrote them (AC-421); the saved plan's clone has none
    world.git(twin, "config", "--local", "--unset-all", "remote.origin.fetch", "refs/tessera/")  # and its fetch lines
    (repo / ".tessera").mkdir()
    write_lf(repo / CONFIG, uncommented(text))
    assert tomllib.loads(written(repo).decode("utf-8")) == tomllib.loads(written(twin).decode("utf-8")), \
        f"plan uncommented:\n{written(repo).decode()}\nterminal:\n{written(twin).decode()}"
    ran, terminal = world.tessr(repo, "init"), world.tessr(twin, "init")
    assert (ran.code, ran.out, ran.err) == (terminal.code, terminal.out, terminal.err), ran.err + terminal.err
    assert "E-INIT-EMPTY" not in ran.err, ran.err
    (unchanged / ".tessera").mkdir()
    write_lf(unchanged / CONFIG, text)
    refused_empty = world.tessr(unchanged, "init")
    assert refused_empty.code == 1 and refused_empty.err.startswith("tessr: error[E-INIT-EMPTY]: "), refused_empty.err
    assert refused_empty.err.splitlines()[-1] == f"  next: {UNCOMMENT_NEXT}", refused_empty.err
    assert written(unchanged) == text.encode("utf-8"), "a refused init wrote"


def test_ac374_enter_on_every_question_ends_nothing_declared(world):
    repo = acme(world, files=DN)
    done = asked(world, repo, ((PROJECT, ""), (SCOPE, ""), (DN_QUESTION, ""))).finish()
    assert (done.code, text_lines(done.out)) == (0, [" nothing declared", NOTHING_NEXT]), done.shown()
    assert not (repo / ".tessera").exists() and b"E-INIT-EMPTY" not in done.out + done.err, done.shown()


def test_ac374_defaults_refuses_init_empty_naming_the_folders_declaration_which_runs(world, tmp_path):
    repo = acme(world, files=DN)
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 1 and result.err.startswith("tessr: error[E-INIT-EMPTY]: "), result.out + result.err
    assert result.err.splitlines()[-1] == f"  next: {DECLARE_DN}", result.err
    ran = run_bounded(["sh", "-c", DECLARE_DN], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr


def test_ac374_init_empty_with_two_folders_names_each_declaration_in_print_order(world):
    repo = acme(world, files={**DN, "docs/rfc/RFC-1.md": "# One\n", "docs/rfc/RFC-2.md": "# Two\n"})
    result = world.tessr(repo, "init", "--defaults")
    assert result.err.splitlines()[-1] == (f"  next: {DECLARE_DN}; tessr setup declare docs/rfc --key rfc --prefix "
                                           "RFC"), result.err


def test_ac374_with_no_terminal_e_init_ask_carries_the_preset(world):
    repo = acme(world, files=DN)
    result = world.tessr(repo, "init", "--preset", "planning")
    assert result.code == 1 and result.err.startswith("tessr: error[E-INIT-ASK]: "), result.out + result.err
    assert result.err.splitlines()[-1] == (
        "  next: to take every default, when the repository's owner chose them: tessr init --preset planning "
        "--defaults; to answer in writing, print the proposal for the repository's owner and save the answers as "
        ".tessera/registries.toml: tessr init --preset planning --plan"
    ), result.err


def test_ac374_an_end_of_input_at_a_terminal_is_told_from_no_terminal(world):
    repo = acme(world, files=DN)
    before = worktree_files(repo)
    terminal = Asked(world, repo, "init")
    terminal.end_input(PROJECT)
    done = terminal.finish()
    assert worktree_files(repo) == before, done.shown()
    err = done.err.decode("utf-8")
    assert done.code == 1 and err.splitlines()[0] == (
        "tessr: error[E-INIT-ASK]: .tessera/registries.toml: the input ended before every question was answered, and "
        "nothing was written; expected an answer to Project name, found the end of input."), done.shown()
    assert "no terminal" not in err + done.out.decode("utf-8"), done.shown()


def test_ac374_a_remote_head_not_recorded_of_a_remote_that_does_not_answer_is_refused_before_the_first_question(
        world):
    repo = acme(world, files=DN)
    world.git(repo, "remote", "set-head", "origin", "--delete")
    world.git(repo, "remote", "set-url", "origin", str(world.root / "missing.git"))
    before = worktree_files(repo)
    done = Asked(world, repo, "init").finish()
    err = done.err.decode("utf-8")
    assert done.code == 1 and err.startswith("tessr: error[E-CONFIG-SOURCE]: "), done.shown()
    assert err.splitlines()[-1] == ("  next: once origin answers: git remote set-head origin --auto; offline: git "
                                    "remote set-head origin <branch>, <branch> the branch origin's HEAD names"), \
        done.shown()
    assert "?" not in done.out.decode("utf-8") and worktree_files(repo) == before, done.shown()


def test_ac374_a_folder_whose_names_state_no_prefix_keeps_the_generic_next(world):
    repo = acme(world, files={**DN, "docs/notes/one.md": "# One\n", "docs/notes/0002-two.md": "# Two\n",
                              "docs/notes/0003-three.md": "# Three\n"})
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 1 and result.err.startswith("tessr: error[E-INIT-EMPTY]: "), result.out + result.err
    assert "not declared: docs/notes holds" in result.out and "--prefix <PREFIX>" in result.out, result.out
    nexts = [line.removeprefix("  next: ") for line in result.err.splitlines() if line.startswith("  next: ")]
    assert nexts == [INIT_EMPTY_GENERIC], result.err
    assert not any(line.startswith("tessr ") and "<PREFIX>" in line for line in nexts), nexts


def test_ac374_with_a_recognised_folder_the_plan_is_the_defaults_bytes_with_no_commented_table(world):
    files = {**DN, "docs/adr/0001-a.md": "# A\n"}
    repo = acme(world, files=files)
    twin = copy(world, repo, "twin")
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0 and not (repo / ".tessera").exists(), plan.out + plan.err
    assert ("not declared: docs/dn holds 2 numbered documents: " + DECLARE_DN) in plan.out.splitlines(), plan.out
    text = plan.out.split(f"would write {CONFIG}:\n", 1)[1]
    assert world.tessr(twin, "init", "--defaults").code == 0
    assert text.encode("utf-8") == written(twin) and "# [registries." not in text, text


ROUNDS = 1000
LATE_SIGNAL = """\
import os, signal, sys, threading
from tessr.doors.doorlog import Answers

class Late(Answers):
    def _raw_line(self):
        if self.where == "before":
            os.kill(os.getpid(), signal.SIGINT)
        else:
            threading.Timer(0.001, os.kill, (os.getpid(), signal.SIGINT)).start()
        return super()._raw_line()

signal.signal(signal.SIGINT, signal.default_int_handler)
reading, _ = os.pipe()
os.dup2(reading, sys.stdin.fileno())
ended = 0
for round in range(int(sys.argv[1])):
    answers = Late()
    answers.where = sys.argv[2]
    try:
        answers.line()
    except KeyboardInterrupt:
        ended += 1
print(ended, threading.active_count() - 1)
"""
"""`doorlog.Answers` driven with SIGINT sent by its own reader thread right before that thread's blocking read of a
standard input that never brings a line (`before`), or 1 ms into that read (`during`). The first is the window that
hung `tessr init`: a signal the C-level handler takes after Python last looked for one and before the read blocks.
Sent from the reader itself, it lands in that window on every round."""


@pytest.mark.parametrize("where", ["before", "during"])
def test_ac366_an_interrupt_just_before_or_during_the_blocking_read_ends_every_wait(where):
    probe = run_bounded([sys.executable, "-c", LATE_SIGNAL, str(ROUNDS), where], capture_output=True,
                        encoding="utf-8", env={**os.environ, "PYTHONPATH": str(SOURCE.parent)})
    assert probe.returncode == 0, probe.stderr
    ended, readers = map(int, probe.stdout.split())
    assert ended == ROUNDS, f"{ROUNDS - ended} of {ROUNDS} waits did not end on their interrupt: {probe.stderr}"
    assert readers == ROUNDS, f"{readers} readers left waiting, one per interrupted round expected"


PIPED_ANSWERS = """\
import signal, sys
from tessr.doors.doorlog import Answers

if sys.argv[1] == "ignored":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
answers = Answers()
print(repr([answers.line(), answers.line(), answers.line()]))
print(signal.getsignal(signal.SIGINT) is (signal.SIG_IGN if sys.argv[1] == "ignored" else signal.default_int_handler),
      signal.set_wakeup_fd(-1))
"""


@pytest.mark.parametrize("inherited", ["default", "ignored"])
def test_ac366_answers_read_line_by_line_and_leave_the_handlers_as_they_were(inherited):
    """Two lines given in one write are two answers, then the end of input; the SIGINT handler and the wake-up
    descriptor are as they were before each wait, an ignored SIGINT kept ignored."""
    probe = run_bounded([sys.executable, "-c", PIPED_ANSWERS, inherited], capture_output=True,
                        input="first\nsecond é\n".encode("utf-8"),
                        env={**os.environ, "PYTHONPATH": str(SOURCE.parent), "PYTHONIOENCODING": "utf-8"})
    assert probe.returncode == 0, probe.stderr.decode("utf-8", "replace")
    assert probe.stdout.decode("utf-8").splitlines() == [repr(["first\n", "second é\n", ""]), "True -1"], probe.stdout


def test_ac366_an_interrupt_just_before_the_first_questions_read_exits_130_writing_nothing(world):
    """`init`'s questions are read through `doorlog.Answers` (`support.terminal.LATE_INTERRUPT`)."""
    repo = acme(world)
    before = worktree_files(repo)
    terminal = Asked(world, repo, "init", launcher=late_interrupted("init"))
    terminal.expect(PROJECT)
    done = terminal.finish()
    assert (done.code, done.err) == (130, b""), done.shown()
    assert worktree_files(repo) == before and not (repo / ".tessera").exists(), done.shown()
