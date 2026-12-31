"""AC-394: `tessr init` keeps as debt every file with a citation or a link finding, asks nothing about it, and names the files
that it could not read whole (ADR-26.2.25.2 to .4, RUL-168, RUL-169). The lines are proven on every small tree in
`tests/config/test_debt_kept.py`.

A terminal is a pseudo-terminal for standard input and output (`support.terminal.Asked`), standard error a pipe, so
each test reads the questions as a user would and types each answer."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.check import shim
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


KEPT = ["  by code: E-CITE-UNKNOWN 5, E-LINK-TARGET 1",
        "  by folder: root files 2, technical_docs 2, docs/adr 1, and 1 more folder 1"]
SAID = ["debt: 6 findings in 4 files, kept as debt: counted, never blocking", *KEPT,
        "  to pay it: tessr check --debt lists each finding with what to do",
        "  to leave a folder out, or to keep it as history (read, never judged): add a pattern to citations.exclude or "
        "citations.history in .tessera/registries.toml"]
PLANNED = ["debt: 6 findings in 4 files, would be kept as debt: counted, never blocking", *KEPT]


def landing(world: World, repo: Path, tmp_path: Path, *paths: str):
    """The first landing, `paths` staged beside the draft, committed through the hook that `init` installed."""
    world.git(repo, "add", CONFIG, *paths)
    return run_bounded(["git", "commit", "-q", "-m", "Declare Tessera registries"], cwd=repo,
                       env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")


def test_ac394_init_asks_nothing_about_a_finding_and_its_draft_lands(world, tmp_path):
    """At a terminal, its questions on the project and on `docs/adr` answered and no other asked; and `--defaults` writes the
    same bytes. The draft lands as it is, and with a folder kept as history by the line that the run prints."""
    repo = acme(world)
    terminal = asked(world, repo, DECLARING)
    terminal.no_more()
    done = terminal.finish()
    assert done.code == 0, done.shown()
    lines = done.out.decode("utf-8").removeprefix(" ").splitlines()
    assert SAID[0] in lines and lines[lines.index(SAID[0]):][:len(SAID)] == SAID, done.shown()
    assert lines.index(SAID[-1]) < lines.index(f"drafted {CONFIG}"), done.shown()
    assert written(repo).decode("utf-8").endswith("\n\n" + DEBT_LIST), written(repo).decode("utf-8")
    other = acme(world, "acme-defaults")
    ran = world.tessr(other, "init", "--defaults", env=shim(tmp_path))
    assert ran.code == 0, ran.out + ran.err
    assert written(other).replace(b'"acme-defaults"', b'"acme"') == written(repo)

    passed = landing(world, repo, tmp_path)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    write_lf(other / CONFIG, written(other).decode("utf-8").replace(
        "[citations]\n", '[citations]\nhistory = ["technical_docs/**"]\n'))
    passed = landing(world, other, tmp_path)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    counted = "debt: 3 findings in 2 files, not counted in the verdict (tessr check --debt lists them)"
    assert counted in world.tessr(other, "check").out.splitlines()


def test_ac394_a_file_that_could_not_be_read_is_named_and_never_taken_for_one_without_a_finding(world, tmp_path):
    """Each is listed and named, with what `check` read of it uncounted. The lines that the run prints, followed as printed,
    lead to the landing: of the mended files, the one that holds an old wrong citation is debt, the others leave the list."""
    unread = {"docs/bin.md": ("E-CHECK-BINARY", "No \0 text.\n", "Text.\nADR-77.\n"),
              "docs/deep.md": ("E-CHECK-DEPTH", "> " * 40 + "ADR-41.\n", "Text.\n"),
              "docs/merge.md": ("E-CHECK-CONFLICT", "<<<<<<< ours\nADR-42.\n=======\nADR-43.\n>>>>>>> theirs\n", "Text.\n")}
    repo = acme(world, files={**FIXTURE, **{path: text for path, (_, text, _) in unread.items()}})
    debt = world.tessr(repo, "init", "--plan", "--json").json()["steps"][0]["answer"]["debt"]
    assert debt["unread"] == [{"path": path, "code": code} for path, (code, _, _) in unread.items()], debt
    ran = world.tessr(repo, "init", "--defaults", env=shim(tmp_path))
    lines = ran.out.splitlines()
    assert ran.code == 0 and lines[lines.index(SAID[0]):][:len(SAID) + 2] == [
        *SAID, "to mend: 3 files that tessr check cannot read whole, and refuses: docs/bin.md (E-CHECK-BINARY), "
        "docs/deep.md (E-CHECK-DEPTH), docs/merge.md (E-CHECK-CONFLICT)",
        "  before you commit the configuration: mend each as tessr check says, commit it, then run tessr fix; the findings it "
        "then holds are debt"], ran.out + ran.err
    kept = ["README.md", "docs/adr/001-a.md", "docs/bin.md", "technical_docs/journal.md", "technical_docs/log/2026.md"]
    assert tomllib.loads(written(repo).decode("utf-8"))["citations"] == {"debt": sorted([*kept, "docs/deep.md", "docs/merge.md"])}
    refused = landing(world, repo, tmp_path)
    assert refused.returncode == 1 and all(code in refused.stderr for code, _, _ in unread.values()), refused.stderr
    world.git(repo, "reset", "-q")

    for path, (_, _, mended) in unread.items():
        write_lf(repo / path, mended)
    world.git(repo, "add", "docs")
    for line in ("git commit -q -m Mend", "tessr fix", lines[-1].removeprefix("next: ")):
        followed = run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                               encoding="utf-8")
        assert followed.returncode == 0, f"{line}\n{followed.stdout}{followed.stderr}"
    assert tomllib.loads(written(repo).decode("utf-8"))["citations"] == {"debt": kept}
    judged = world.tessr(repo, "check", "--tree", "default", "--json").json()
    assert (judged["errors"], len(judged["debt"])) == ([], 7), judged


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


def test_ac394_the_plan_writes_nothing_and_prints_what_would_be_kept_with_the_defaults_bytes(world):
    repo = acme(world)
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0 and not (repo / CONFIG).exists(), plan.out + plan.err
    lines = plan.out.splitlines()
    at = lines.index(PLANNED[0])
    assert lines[at:at + 4] == [*PLANNED, f"would write {CONFIG}:"], plan.out
    defaults = acme(world, "acme-defaults")
    assert world.tessr(defaults, "init", "--defaults").code == 0
    assert "\n".join(lines[at + 4:]) + "\n" == written(defaults).decode("utf-8").replace('"acme-defaults"', '"acme"')
    debt = world.tessr(repo, "init", "--plan", "--json").json()["steps"][0]["answer"]["debt"]
    assert (sorted(debt), debt["computed"], debt["reason"], debt["unread"]) == (
        ["computed", "reason", "units", "unread"], True, None, []), debt
    assert [unit["unit"] for unit in debt["units"]] == [".", "docs/adr", "technical_docs", "technical_docs/log"], debt
    assert debt["units"][0] == {"unit": ".", "findings": 2, "files": 1, "codes": {"E-CITE-UNKNOWN": 1, "E-LINK-TARGET": 1},
                                "paths": ["README.md"]}, debt["units"][0]


def test_ac394_folders_holding_no_finding_get_no_debt_line_and_no_question(world):
    repo = acme(world, files={"docs/adr/001-a.md": "# A\n", "README.md": "Nothing cited.\n"})
    plan = world.tessr(repo, "init", "--plan")
    assert plan.code == 0 and "debt" not in plan.out, plan.out
    done = asked(world, repo, declaring(files=1)).finish()
    assert done.code == 0 and "debt" not in done.out.decode("utf-8"), done.shown()
    assert "citations" not in tomllib.loads(written(repo).decode("utf-8"))


def test_ac394_a_second_numbering_excluded_at_its_own_question_is_not_kept(world):
    files = {**FIXTURE, "technical_docs/history/adr-v1/0001-a.md": f"# ADR 0001: A\n\nSee ADR-{20}.\n",
             "technical_docs/history/adr-v1/0002-b.md": "# ADR 0002: B\n"}
    repo = acme(world, files=files)
    plan = world.tessr(repo, "init", "--plan", "--json")
    answer = plan.json()["steps"][0]["answer"]
    assert [unit["unit"] for unit in answer["debt"]["units"]] == [
        ".", "docs/adr", "technical_docs", "technical_docs/log"], answer["debt"]
    citations = tomllib.loads(answer["draft"])["citations"]
    assert citations["exclude"] == ["technical_docs/history/adr-v1/**"], citations
    assert not any(path.startswith("technical_docs/history/") for path in citations["debt"]), citations


SHALLOW = ("debt: not computed: E-CHECK-SHALLOW: this clone is shallow, so the identity of cited sections cannot be "
           "judged; found a shallow clone")
"""AC-394's bullet amended on 2026-12-08: a stop that wraps no finding is named by its three fields."""


def test_ac394_a_draft_its_check_cannot_judge_prints_not_computed_and_writes_no_debt(world):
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


def test_ac394_the_debt_reads_no_untracked_file_beside_the_storage_it_does_not_declare(world):
    """Only the draft's own Registries and the files they cite are judged: a new untracked file outside every storage
    is not read (ADR-26.2.17), so it is no debt."""
    repo = acme(world)
    write_lf(repo / "scratch.md", "ADR-31.\n")
    plan = world.tessr(repo, "init", "--plan", "--json")
    units = plan.json()["steps"][0]["answer"]["debt"]["units"]
    assert "scratch.md" not in [path for unit in units for path in unit["paths"]], units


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


def test_ac394_a_debt_file_inside_a_storage_folder_is_named_once_after_what_is_kept(world):
    """ADR-26.2.24.7: `docs/adr/notes.md`, a candidate debt never covers, and `docs/adr/raw.md`, which `check` cannot read, are
    each named with the adoption once the declaration lands or the exclusion, in a plan and in a run; no line names
    `README.md` or `technical_docs`'s, which are none."""
    repo = acme(world, "notes", {**NOTES, "docs/adr/raw.md": "No \0 text.\n"})
    debt = world.tessr(repo, "init", "--plan", "--json").json()["steps"][0]["answer"]["debt"]
    assert debt["unregistered"] == [{"path": f"docs/adr/{name}.md", "registry": "adr"} for name in ("notes", "raw")], debt
    named = "to mend: 1 file that tessr check cannot read whole, and refuses: docs/adr/raw.md (E-CHECK-BINARY)"
    for argv, between in ((("--plan",), 0), (("--defaults",), 1)):
        ran = world.tessr(repo, "init", *argv)
        lines = ran.out.splitlines()
        assert ran.code == 0 and named in lines, ran.out + ran.err
        after = lines[lines.index(named) + 1 + between:]
        assert after[:2] == [CANDIDATE, CANDIDATE.replace("notes.md", "raw.md")], ran.out
        assert len([line for line in lines if " is a candidate of registry " in line]) == 2, ran.out
