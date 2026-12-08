"""AC-394: `tessr init` asks, for each folder its declared registries leave with findings, debt, history, exclude or
fix, debt by default, and writes each answer one way (ADR-26.2.25.2 to .4, RUL-168, RUL-169).

A terminal is a pseudo-terminal for standard input and output (`support.terminal.Asked`), standard error a pipe, so
each test reads the questions as a user would and types each answer. The debt line is printed once, on its own line,
before the first folder's question; a refused answer's reason on its own line before the question again."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.terminal import POSIX_ONLY, Asked
from support.world import World, run_bounded, write_lf
from tessr.foundation import wire

pytestmark = POSIX_ONLY

CONFIG = ".tessera/registries.toml"
FIXTURE = {
    "docs/adr/001-a.md": "# A\n\nSee ADR-9.\n",
    "docs/adr/002-b.md": "# B\n",
    "technical_docs/journal.md": "ADR-1, ADR-7 and ADR-8.\n",
    "technical_docs/log/2026.md": "ADR-6.\n",
    "README.md": "ADR-5 and [gone](gone.md).\n",
}
"""AC-394's repository: `docs/adr` recognised, `001-a.md` citing `ADR-9`; the journal citing `ADR-1`, `ADR-7` and
`ADR-8`, the last two never allocated; the log citing `ADR-6`; the README citing `ADR-5` and linking `gone.md`."""


def declaring(name: str = "acme", files: int = 2) -> tuple[tuple[str, str], ...]:
    """The declaration questions before the debt's in a clone named `name`, each answered by Enter."""
    return ((f"Project name [{name}]", ""), (f"Scope [{name}] (from origin's URL)", ""),
            (f"docs/adr: {files} file{'s' if files != 1 else ''}. Declare it as a registry? [Y/n]", ""),
            ("  key [adr]", ""), ("  prefix [ADR]", ""), ("  title [Architecture decision records]", ""))


DECLARING = declaring()
STAKE = ("debt: the registries declared above give 6 findings in 4 files, in 3 folders and 1 file at the repository "
         "root. For each one asked below: debt (judged and counted, never blocks a commit), history (read, never "
         "judged), exclude (not read), or fix (judged, blocks a commit until fixed).")
ASKED = "Keep it as debt, record it as history, exclude it, or fix it? [debt]"
README = f"README.md: 2 findings (E-CITE-UNKNOWN 1, E-LINK-TARGET 1). {ASKED}"
DOCS = f"docs/adr: 1 finding in 1 file (E-CITE-UNKNOWN 1). {ASKED}"
TECHNICAL = f"technical_docs: 2 findings in 1 file (E-CITE-UNKNOWN 2). {ASKED}"
LOG = f"technical_docs/log: 1 finding in 1 file (E-CITE-UNKNOWN 1). {ASKED}"
QUESTIONS = (README, DOCS, TECHNICAL, LOG)
DEBT_LIST = ('[citations]\ndebt = [\n  "README.md",\n  "docs/adr/001-a.md",\n  "technical_docs/journal.md",\n'
             '  "technical_docs/log/2026.md",\n]\n')


def acme(world: World, name: str = "acme", files: dict[str, str] | None = None, depth: int | None = None) -> Path:
    """A clone named `name` of a remote whose HEAD names `main`, holding `files` (AC-394's by default) and no
    `.tessera/`; with `depth`, a shallow clone of that depth."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in (FIXTURE if files is None else files).items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    write_lf(seed / "CHANGES.md", "A second commit.\n")
    world.commit_all(seed, "changes")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    if depth is None:
        return world.clone(remote, name)
    target = remote.parent / name
    run_bounded(["git", "clone", "-q", "--depth", str(depth), f"file://{remote}", str(target)], env=world.env,
                check=True, capture_output=True)
    world.clones.append(target)
    return target


def asked(world: World, repo: Path, answers: tuple[tuple[str, str], ...]) -> Asked:
    """`tessr init` on a terminal, each question of `answers` awaited, then its answer typed: what the terminal printed
    before each question is exactly the space after the question before, a line the question's text holds aside."""
    terminal = Asked(world, repo, "init")
    for position, (question, answer) in enumerate(answers):
        shown = terminal.answer(question, answer)
        assert shown == ("" if position == 0 else " ") + question, f"expected {question!r}, read {shown!r}; " \
            + terminal.printed()
    return terminal


def first(question: str) -> str:
    """The first folder's question, the debt line printed on its own line before it."""
    return f"{STAKE}\n{question}"


def refused(reason: str, question: str) -> str:
    return f"refused: {reason}\n{question}"


def written(repo: Path) -> bytes:
    return (repo / CONFIG).read_bytes()


def test_ac394_init_asks_each_folder_after_the_declaration_questions_and_enter_writes_the_defaults_bytes(world):
    repo = acme(world)
    answers = (*DECLARING, (first(README), ""), (DOCS, ""), (TECHNICAL, ""), (LOG, ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    terminal = written(repo)
    assert terminal.decode("utf-8").endswith("\n\n" + DEBT_LIST), terminal.decode("utf-8")
    defaults = acme(world, "acme-defaults")
    ran = world.tessr(defaults, "init", "--defaults")
    assert ran.code == 0, ran.out + ran.err
    assert written(defaults).replace(b'"acme-defaults"', b'"acme"') == terminal


def test_ac394_history_asks_its_pattern_and_covers_the_folder_below_exclude_asks_its_own_and_fix_writes_nothing(world):
    repo = acme(world)
    answers = (*DECLARING, (first(README), "fix"), (DOCS, ""), (TECHNICAL, "history"),
               ("Pattern to record as history? [technical_docs/**]", ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    assert LOG not in done.out.decode("utf-8"), done.shown()
    citations = tomllib.loads(written(repo).decode("utf-8"))["citations"]
    assert citations == {"history": ["technical_docs/**"], "debt": ["docs/adr/001-a.md"]}, citations

    excluded = acme(world, "acme-exclude")
    answers = (*declaring("acme-exclude"), (first(README), ""), (DOCS, ""), (TECHNICAL, "exclude"),
               ("Pattern to exclude? [technical_docs/**]", ""))
    done = asked(world, excluded, answers).finish()
    assert done.code == 0, done.shown()
    citations = tomllib.loads(written(excluded).decode("utf-8"))["citations"]
    assert citations == {"exclude": ["technical_docs/**"], "debt": ["README.md", "docs/adr/001-a.md"]}, citations


def test_ac394_a_pattern_leaving_a_file_with_findings_unmatched_and_a_word_of_no_answer_are_asked_again(world):
    repo = acme(world)
    pattern = "Pattern to record as history? [technical_docs/**]"
    answers = (*DECLARING, (first(README), "maybe"),
               (refused("maybe is none of debt, history, exclude, fix", README), ""), (DOCS, ""),
               (TECHNICAL, "history"), (pattern, "technical_docs/log/**"),
               (refused("the pattern leaves technical_docs/journal.md unmatched, which holds 2 findings", pattern), ""))
    done = asked(world, repo, answers).finish()
    assert done.code == 0, done.shown()
    assert tomllib.loads(written(repo).decode("utf-8"))["citations"]["history"] == ["technical_docs/**"]


def test_ac394_the_plan_asks_nothing_prints_the_questions_and_its_saved_bytes_give_the_terminals_configuration(world):
    repo = acme(world)
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert not (repo / CONFIG).exists()
    lines = plan.out.splitlines()
    at = lines.index(STAKE)
    assert lines[at:at + 6] == [STAKE, *QUESTIONS, f"would write {CONFIG}:"], plan.out
    printed = "\n".join(lines[at + 6:]) + "\n"
    defaults = acme(world, "acme-defaults")
    assert world.tessr(defaults, "init", "--defaults").code == 0
    default_lines = written(defaults).decode("utf-8").replace('"acme-defaults"', '"acme"').splitlines()
    comments = [line for line in printed.splitlines() if line.lstrip().startswith("#")]
    assert [line for line in printed.splitlines() if not line.lstrip().startswith("#")] == default_lines, printed
    assert [line.strip().split(":", 1)[0] for line in comments] == [
        "# README.md", "# docs/adr", "# technical_docs", "# technical_docs/log"], comments
    assert comments[2] == ('  # technical_docs: 2 findings in 1 file. For history, add "technical_docs/**" to '
                           'citations.history, or to exclude it, to citations.exclude, and delete these lines; to fix '
                           'it, delete them.'), comments

    saved = printed.replace(comments[2] + "\n", "").replace('  "technical_docs/journal.md",\n', "")
    saved = saved.replace(comments[3] + "\n", "").replace('  "technical_docs/log/2026.md",\n', "")
    saved = saved.replace("[citations]\n", '[citations]\nhistory = ["technical_docs/**"]\n')
    (repo / CONFIG).parent.mkdir()
    write_lf(repo / CONFIG, saved)
    ran = world.tessr(repo, "init")
    assert "unchanged .tessera/registries.toml" in ran.out, ran.out + ran.err
    terminal = acme(world, "acme-terminal")
    answers = (*declaring("acme-terminal"), (first(README), ""), (DOCS, ""), (TECHNICAL, "history"),
               ("Pattern to record as history? [technical_docs/**]", ""))
    assert asked(world, terminal, answers).finish().code == 0
    assert tomllib.loads(saved) == tomllib.loads(written(terminal).decode("utf-8").replace('"acme-terminal"', '"acme"'))


def test_ac394_the_plans_json_names_each_unit_in_the_order_asked(world):
    repo = acme(world)
    plan = world.tessr(repo, "init", "--plan", "--json")
    debt = plan.json()["steps"][0]["answer"]["debt"]
    assert (debt["computed"], debt["reason"]) == (True, None), debt
    assert [unit["unit"] for unit in debt["units"]] == ["README.md", "docs/adr", "technical_docs", "technical_docs/log"]
    assert debt["units"][0] == {"unit": "README.md", "findings": 2, "files": 1,
                                "codes": {"E-CITE-UNKNOWN": 1, "E-LINK-TARGET": 1}, "paths": ["README.md"],
                                "default": "debt"}, debt["units"][0]


def test_ac394_folders_holding_no_finding_get_no_debt_line_and_no_question(world):
    repo = acme(world, files={"docs/adr/001-a.md": "# A\n", "README.md": "Nothing cited.\n"})
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0 and "debt" not in plan.out, plan.out
    done = asked(world, repo, declaring(files=1)).finish()
    assert done.code == 0 and "debt" not in done.out.decode("utf-8"), done.shown()
    assert "citations" not in tomllib.loads(written(repo).decode("utf-8"))


def test_ac394_a_second_numbering_excluded_at_its_own_question_is_not_asked_about(world):
    files = {**FIXTURE, "technical_docs/history/adr-v1/0001-a.md": f"# ADR 0001: A\n\nSee ADR-{20}.\n",
             "technical_docs/history/adr-v1/0002-b.md": "# ADR 0002: B\n"}
    repo = acme(world, files=files)
    plan = world.tessr(repo, "init", "--plan", "--json")
    answer = plan.json()["steps"][0]["answer"]
    assert [unit["unit"] for unit in answer["debt"]["units"]] == [
        "README.md", "docs/adr", "technical_docs", "technical_docs/log"], answer["debt"]
    citations = tomllib.loads(answer["draft"])["citations"]
    assert citations["exclude"] == ["technical_docs/history/adr-v1/**"], citations
    assert not any(path.startswith("technical_docs/history/") for path in citations["debt"]), citations


SHALLOW = ("debt: not computed: E-CHECK-SHALLOW: this clone is shallow, so the identity of cited sections cannot be "
           "judged; found a shallow clone")
"""AC-394's bullet amended on 2026-12-08: a stop that wraps no finding is named by its three fields."""


def test_ac394_a_draft_its_check_cannot_judge_prints_not_computed_asks_nothing_and_writes_no_debt(world):
    repo = acme(world, "acme-shallow", depth=1)
    assert world.git(repo, "rev-parse", "--is-shallow-repository") == "true"
    plan = world.tessr(repo, "init", "--plan")
    not_computed = [line for line in plan.out.splitlines() if line.startswith("debt: ")]
    assert not_computed == [SHALLOW], f"a stop that wraps no finding names what it found\nexpected: {SHALLOW}\n{plan.out}"
    as_json = world.tessr(repo, "init", "--plan", "--json")
    debt = as_json.json()["steps"][0]["answer"]["debt"]
    assert (debt["computed"], debt["reason"], debt["units"]) == (False, SHALLOW.removeprefix("debt: not computed: "), []), \
        debt
    assert (debt["stop"]["code"], debt["wrapped"], "wrapped_next" in debt) == ("E-CHECK-SHALLOW", [], False), debt
    done = asked(world, repo, declaring("acme-shallow")).finish()
    assert done.code == 0, done.shown()
    assert not_computed[0] in done.out.decode("utf-8").splitlines(), done.shown()
    assert "citations" not in tomllib.loads(written(repo).decode("utf-8"))


def test_ac394_the_debt_question_reads_no_untracked_file_beside_the_storage_it_does_not_declare(world):
    """Only the draft's own Registries and the files they cite are judged: a new untracked file outside every storage
    is not read (ADR-26.2.17), so it brings no question."""
    repo = acme(world)
    write_lf(repo / "scratch.md", "ADR-31.\n")
    plan = world.tessr(repo, "init", "--plan", "--json")
    units = plan.json()["steps"][0]["answer"]["debt"]["units"]
    assert "scratch.md" not in [unit["unit"] for unit in units], units


def test_ac394_on_a_terminal_ended_at_a_debt_question_nothing_is_written(world):
    repo = acme(world)
    terminal = asked(world, repo, DECLARING)
    terminal.end_input(first(README))
    done = terminal.finish()
    assert done.code == 1 and not (repo / CONFIG).exists(), done.shown()
    assert "E-INIT-ASK" in done.err.decode("utf-8"), done.err


def test_ac394_the_debt_line_counts_folders_and_root_files_each_part_left_out_at_zero():
    """ADR-26.2.25.3: the units are counted as what they are, a part at 0 left out, so the line never says folders
    before questions on files at the root, nor the other way round."""
    folder = {"unit": "docs/adr", "paths": ["docs/adr/a.md"], "findings": 2, "files": 1}
    root = {"unit": "README.md", "paths": ["README.md"], "findings": 1, "files": 1}
    stakes = [wire.debt_stake_line("x", units).split(". ", 1)[0] for units in ([folder], [root], [folder, root])]
    assert stakes == ["debt: x 2 findings in 1 file, in 1 folder",
                      "debt: x 1 finding in 1 file, in 1 file at the repository root",
                      "debt: x 3 findings in 2 files, in 1 folder and 1 file at the repository root"], stakes


NOTES = {**FIXTURE, "docs/adr/notes.md": "# Notes\n\nSee ADR-9.\n"}
"""AC-394's repository with `docs/adr/notes.md`, citing `ADR-9`: a file no number names, a candidate of `adr`."""
CANDIDATE = ("docs/adr/notes.md is a candidate of registry adr that debt does not cover, so every commit that changes "
             "it is refused; if it is a record, adopt it once the declaration lands: tessr adopt docs/adr/notes.md "
             "--plan; if it is not: exclude it in registries.adr.storage.exclude")

def test_ac394_a_debt_file_inside_a_storage_folder_is_named_after_its_question_whatever_the_answer(world):
    """ADR-26.2.24.7: `docs/adr/notes.md`, a candidate debt never covers, is named after the question of `docs/adr`,
    under `--plan` and at the terminal whatever the answer, once, a refused answer asked again included, with the
    adoption once the declaration lands or the exclusion; no line follows the question of `README.md` or
    `technical_docs`, whose files are no candidates."""
    planned = world.tessr(acme(world, "notes-plan", NOTES), "init", "--plan")
    lines = planned.out.splitlines()
    questions = [line for line in lines if line.endswith(ASKED)]
    stake = next(line for line in lines if line.startswith("debt: "))
    docs = next(question for question in questions if question.startswith("docs/adr: "))
    assert planned.code == 0 and [line for line in lines if " is a candidate of registry " in line] == [CANDIDATE] \
        and lines[lines.index(docs) + 1] == CANDIDATE, planned.out + planned.err
    units = world.tessr(acme(world, "notes-json", NOTES), "init", "--plan", "--json").json()["steps"][0]["answer"][
        "debt"]["units"]
    assert [unit.get("unregistered") for unit in units] == [
        None, [{"path": "docs/adr/notes.md", "registry": "adr"}], None, None], units
    for answer in ("", "fix"):
        name = f"notes-{answer or 'debt'}"
        terminal = asked(world, acme(world, name, NOTES), declaring(name, 3))
        assert terminal.answer(questions[0], "") == f" {stake}\n{questions[0]}", terminal.printed()
        assert terminal.answer(docs, "maybe") == f" {docs}", terminal.printed()
        assert terminal.answer(docs, answer).endswith(
            f"{CANDIDATE}\nrefused: {wire.debt_answer_problem('maybe')}\n{docs}"), terminal.printed()
        assert terminal.answer(questions[2], "") == f" {questions[2]}", terminal.printed()
        assert terminal.answer(questions[3], "") == f" {questions[3]}", terminal.printed()
        done = terminal.finish()
        assert done.code == 0 and terminal.printed().count(CANDIDATE) == 1, done.shown() + terminal.printed()
