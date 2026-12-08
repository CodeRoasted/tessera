"""AC-395: `tessr setup declare` computes the debt it brings, asks per folder or takes `--debt`, `--history`,
`--exclude` and `--fix`, refuses `E-DECLARE-ASK` with no terminal, and lands in one commit (ADR-26.2.25.2 to .4)."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.check import shim
from support.paste import judge, paste_defects
from support.terminal import POSIX_ONLY, Asked, late_interrupted
from support.world import run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

pytestmark = POSIX_ONLY

CONFIG = ".tessera/registries.toml"
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "declaring"

[citations]
debt = ["notes.md"]

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
RECORD = "docs/adr/ADR" + "-1.md"
"""The one record's path, spelled so that this file cites no section."""
FILES = {RECORD: "# ADR-1 — One\n\nThe first record.\n", "docs/specs/auth.md": "# Auth\n",
         "docs/specs/wire.md": "# Wire\n", "README.md": "See SPEC-3.\n", "docs/guides/a.md": "See SPEC-4.\n",
         "notes.md": "See [gone](gone.md).\nAnd SPEC-5.\n"}
DECLARE = ("setup", "declare", "docs/specs", "--prefix", "SPEC")
ASK = ("tessr: error[E-DECLARE-ASK]: docs/specs: declaring specs gives findings in 2 folders whose outcome its owner "
       "decides, and no terminal is here to ask; expected a terminal, or an answer for each such folder, found "
       "neither.\n"
       "  next: to answer at a terminal: tessr setup declare docs/specs --prefix SPEC; to answer in writing, read the "
       "findings it brings: tessr setup declare docs/specs --prefix SPEC --plan, then answer each folder: tessr setup "
       "declare docs/specs --prefix SPEC --debt README.md --debt docs/guides\n")
GROWTH = "adds 1 finding to the debt of notes.md (1 → 2)"
STAKE = ("debt: declaring specs gives 2 findings in 2 files, in 1 folder and 1 file at the repository root. For each "
         "one asked below: debt (judged and counted, never blocks a commit), history (read, never judged), exclude "
         "(not read), or fix (judged, blocks a commit until fixed).")
ASKED = "Keep it as debt, record it as history, exclude it, or fix it? [debt]"
README = f"README.md: 1 finding (E-CITE-UNKNOWN 1). {ASKED}"
GUIDES = f"docs/guides: 1 finding in 1 file (E-CITE-UNKNOWN 1). {ASKED}"


def declaring_clone(world, tmp_path: Path, name: str, remote: Path | None = None) -> Path:
    """A clone named `name` of the fixture's remote, `remote` when given, converged, its hooks installed."""
    clone = world.clone(remote if remote is not None else world.seeded_remote(REGISTRIES, FILES), name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    hooked = world.tessr(clone, "setup", "hooks", env=shim(tmp_path))
    assert hooked.code == 0, hooked.out + hooked.err
    return clone


def citations(clone: Path) -> dict:
    return tomllib.loads((clone / CONFIG).read_text("utf-8")).get("citations", {})


def test_ac395_with_no_terminal_an_unanswered_folder_is_refused_and_the_printed_answer_lands_in_one_commit(
        world, tmp_path):
    clone = declaring_clone(world, tmp_path, "ask")
    before = (clone / CONFIG).read_bytes()
    refused = world.tessr(clone, *DECLARE)
    assert (refused.code, refused.err) == (1, ASK), refused.out + refused.err
    assert (clone / CONFIG).read_bytes() == before
    answered = world.tessr(clone, *DECLARE, "--debt", "README.md", "--debt", "docs/guides")
    assert answered.code == 0, answered.out + answered.err
    lines = answered.out.splitlines()
    assert GROWTH in lines, answered.out
    assert citations(clone)["debt"] == ["README.md", "docs/guides/a.md", "notes.md"], citations(clone)
    assert "specs" in tomllib.loads((clone / CONFIG).read_text("utf-8"))["registries"]
    assert world.git(clone, "status", "--porcelain") == "M .tessera/registries.toml", "one file written"
    world.git(clone, "add", CONFIG)
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    payload = staged.json()
    assert (staged.code, payload["errors"]) == (0, []), staged.out
    spec = sorted((item["location"].rsplit(":", 2)[0], item["found"]) for item in payload["debt"]
                  if item["code"] == "E-CITE-UNKNOWN")
    assert spec == [("README.md", "SPEC-3"), ("docs/guides/a.md", "SPEC-4"), ("notes.md", "SPEC-5")], payload["debt"]
    committed = run_bounded(["git", "commit", "-q", "-m", "Declare specs"], cwd=clone,
                            env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr


def test_ac395_each_written_answer_writes_its_list_and_an_answer_no_folder_needs_is_a_usage_error(world, tmp_path):
    clone = declaring_clone(world, tmp_path, "written")
    pristine = (clone / CONFIG).read_bytes()
    ran = world.tessr(clone, *DECLARE, "--history", "docs/guides/**", "--debt", "README.md")
    assert ran.code == 0, ran.out + ran.err
    assert citations(clone) == {"history": ["docs/guides/**"], "debt": ["README.md", "notes.md"]}, citations(clone)
    (clone / CONFIG).write_bytes(pristine)
    ran = world.tessr(clone, *DECLARE, "--fix", "README.md", "--debt", "docs/guides")
    assert ran.code == 0, ran.out + ran.err
    assert citations(clone) == {"debt": ["docs/guides/a.md", "notes.md"]}, citations(clone)
    (clone / CONFIG).write_bytes(pristine)
    needless = world.tessr(clone, *DECLARE, "--debt", "docs/adr", "--debt", "README.md", "--debt", "docs/guides",
                           "--json")
    assert (needless.code, needless.error()["code"]) == (1, "E-CLI-USAGE"), needless.out
    partial = world.tessr(clone, *DECLARE, "--history", "docs/guides/x/**", "--debt", "README.md", "--json")
    assert (partial.code, partial.error()["code"]) == (1, "E-CLI-USAGE"), partial.out
    assert partial.error()["message"] == "the pattern leaves docs/guides/a.md unmatched, which holds 1 finding", \
        partial.error()
    assert (clone / CONFIG).read_bytes() == pristine


def test_ac395_at_a_terminal_it_asks_each_folder_and_enter_writes_what_the_debt_answers_write(world, tmp_path):
    clone = declaring_clone(world, tmp_path, "terminal")
    terminal = Asked(world, clone, *DECLARE)
    shown = terminal.answer(README, "")
    assert shown == f"{GROWTH}\n{STAKE}\n{README}", terminal.printed()
    assert terminal.answer(GUIDES, "") == f" {GUIDES}", terminal.printed()
    done = terminal.finish()
    assert done.code == 0, done.shown()
    written = (clone / CONFIG).read_bytes()
    other = declaring_clone(world, tmp_path, "terminal-written", world.git(clone, "remote", "get-url", "origin"))
    assert world.tessr(other, *DECLARE, "--debt", "README.md", "--debt", "docs/guides").code == 0
    assert (other / CONFIG).read_bytes() == written


def test_ac395_an_input_ended_after_the_first_answer_writes_nothing_and_refuses_with_inits_end_of_input_message(
        world, tmp_path):
    """ADR-26.2.25.3: an end of input at a terminal is no missing terminal; `E-DECLARE-ASK` then carries `init`'s
    end-of-input message, naming the question it ended at, and the `next:` of the refusal with no terminal."""
    clone = declaring_clone(world, tmp_path, "ended")
    before = (clone / CONFIG).read_bytes()
    terminal = Asked(world, clone, *DECLARE)
    terminal.answer(README, "")
    terminal.end_input(GUIDES)
    done = terminal.finish()
    err = done.err.decode("utf-8")
    assert done.code == 1 and err.splitlines()[0] == (
        "tessr: error[E-DECLARE-ASK]: docs/specs: the input ended before every folder was answered, and nothing was "
        "written; expected an answer to docs/guides: 1 finding in 1 file (E-CITE-UNKNOWN 1). Keep it as debt, record "
        "it as history, exclude it, or fix it?, found the end of input."), done.shown()
    assert err.splitlines()[1] == ASK.splitlines()[1], done.shown()
    assert "no terminal" not in err + done.out.decode("utf-8"), done.shown()
    assert (clone / CONFIG).read_bytes() == before, "an ended input wrote the configuration"


def test_ac395_the_plan_writes_nothing_and_prints_the_diff_the_growth_the_debt_line_and_the_questions(world, tmp_path):
    clone = declaring_clone(world, tmp_path, "plan")
    before = (clone / CONFIG).read_bytes()
    plan = world.tessr(clone, *DECLARE, "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert (clone / CONFIG).read_bytes() == before
    lines = plan.out.splitlines()
    assert lines[0].startswith("would declare specs at docs/specs"), plan.out
    assert '+  "README.md",' in lines and '+  "docs/guides/a.md",' in lines, plan.out
    at = lines.index(GROWTH)
    assert lines[at:at + 4] == [GROWTH, STAKE, README, GUIDES], plan.out
    payload = world.tessr(clone, *DECLARE, "--plan", "--json").json()
    assert [unit["unit"] for unit in payload["debt"]["units"]] == ["README.md", "docs/guides"], payload["debt"]
    assert payload["grown"] == [{"path": "notes.md", "added": 1, "before": 1, "after": 2}], payload["grown"]


def test_ac395_a_second_declaration_beside_the_first_ones_debt_entries_is_not_mixed(world, tmp_path):
    clone = declaring_clone(world, tmp_path, "second")
    assert world.tessr(clone, *DECLARE, "--debt", "README.md", "--debt", "docs/guides").code == 0
    (clone / "docs/runbooks").mkdir(parents=True)
    write_lf(clone / "docs/runbooks/one.md", "# One\n")
    second = world.tessr(clone, "setup", "declare", "docs/runbooks", "--prefix", "RUN", "--json")
    assert second.code == 0, second.out
    assert "error" not in second.json(), second.out


@POSIX_ONLY
def test_ac395_an_interrupt_just_before_the_first_folders_read_exits_130_writing_nothing(world, tmp_path):
    """`setup declare`'s debt questions are read through `doorlog.Answers` (`support.terminal.LATE_INTERRUPT`)."""
    clone = declaring_clone(world, tmp_path, "interrupted")
    before = (clone / CONFIG).read_bytes()
    terminal = Asked(world, clone, *DECLARE, launcher=late_interrupted(*DECLARE))
    terminal.expect(README)
    done = terminal.finish()
    assert (done.code, done.err) == (130, b""), done.shown()
    assert (clone / CONFIG).read_bytes() == before, "an interrupted declaration wrote the configuration"


HAND = "add each file of docs/guides that holds a finding to citations.debt"
LANDED = " and commit that change alone on the default branch"


def known_next(world, clone: Path, *options: str) -> str:
    """The `next:` of `E-DECLARE-KNOWN` for the declaration run again with `options`, which writes nothing."""
    before = (clone / CONFIG).read_bytes()
    again = world.tessr(clone, *DECLARE, *options, "--json")
    assert (again.code, again.error()["code"]) == (1, "E-DECLARE-KNOWN"), again.out + again.err
    assert (clone / CONFIG).read_bytes() == before, "a refused declaration wrote"
    return again.error()["next"]


def test_ac395_run_again_with_an_answer_it_names_the_hand_edit_of_the_list(world, tmp_path):
    """ADR-26.2.19: given `--debt`, `--history` or `--exclude` on a folder already declared, `E-DECLARE-KNOWN` names the
    edit of each list by hand, committed alone on the default branch once the declaration is landed, before its
    landing while it is not; `--fix` alone keeps the landing. Each line passes the `next:` grammar."""
    clone = declaring_clone(world, tmp_path, "known")
    declared = world.tessr(clone, *DECLARE, "--debt", "README.md", "--history", "docs/guides/**")
    assert declared.code == 0, declared.out + declared.err
    landing = known_next(world, clone)
    assert known_next(world, clone, "--fix", "README.md") == landing
    unlanded = known_next(world, clone, "--debt", "docs/guides")
    assert unlanded == f"{HAND} in {CONFIG} by hand; {landing}", unlanded
    route = run_bounded(["sh", "-c", declared.out.splitlines()[-1].removeprefix("next: ")], cwd=clone,
                        env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert route.returncode == 0, route.stdout + route.stderr
    adopted = world.tessr(clone, "adopt", "docs/specs")
    assert adopted.code == 0, adopted.out + adopted.err
    both = known_next(world, clone, "--debt", "docs/guides", "--history", "README.md")
    assert both == f'{HAND}, and "README.md" to citations.history, in {CONFIG} by hand,{LANDED}', both
    excluded = known_next(world, clone, "--exclude", "docs/guides/**")
    assert excluded == f'add "docs/guides/**" to citations.exclude in {CONFIG} by hand,{LANDED}', excluded
    three = known_next(world, clone, "--exclude", "x.md", "--debt", "README.md", "--debt", "docs/guides",
                       "--history", "y.md")
    assert three == (f'add "README.md" and each file of docs/guides that holds a finding to citations.debt, "y.md" to '
                     f'citations.history, and "x.md" to citations.exclude, in {CONFIG} by hand,{LANDED}'), three
    assert [defect for line in (landing, unlanded, both, excluded, three)
            for defect in [*judge().line_defects(line), *paste_defects(line)]] == []
    text = (clone / CONFIG).read_text("utf-8")
    assert text.count('"notes.md"') == 1, text
    write_lf(clone / CONFIG, text.replace('history = ["docs/guides/**"]', "history = []").replace(
        '"notes.md"', '"docs/guides/a.md", "notes.md"'))
    assert citations(clone) == {"history": [], "debt": ["README.md", "docs/guides/a.md", "notes.md"]}, citations(clone)
    world.git(clone, "add", CONFIG)
    committed = run_bounded(["sh", "-c", "git commit -q -m 'Keep docs/guides/a.md as debt' && git push -q origin main"],
                            cwd=clone, env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    judged = world.tessr(clone, "check", "--tree", "default", "--json")
    payload = judged.json()
    assert judged.code == 0 and "E-DEBT-STALE" not in judged.out, judged.out
    assert ("docs/guides/a.md", "SPEC-4") in [(item["location"].rsplit(":", 2)[0], item["found"])
                                             for item in payload["debt"]], payload["debt"]


def test_ac395_a_debt_file_inside_the_declared_folder_is_named_after_its_question(world, tmp_path):
    """ADR-26.2.24.7: `setup declare` says what `init` says of a file of a unit that stays an unregistered candidate of
    the Registry it declares: the line follows the unit's question in the plan."""
    remote = world.seeded_remote(REGISTRIES, {**FILES, "docs/specs/auth.md": "# Auth\n\nSee SPEC-7.\n"})
    clone = declaring_clone(world, tmp_path, "inside", remote)
    plan = world.tessr(clone, *DECLARE, "--plan")
    lines = plan.out.splitlines()
    candidate = ("docs/specs/auth.md is a candidate of registry specs that debt does not cover, so every commit that "
                 "changes it is refused; if it is a record, adopt it once the declaration lands: tessr adopt "
                 "docs/specs/auth.md --plan; if it is not: exclude it in registries.specs.storage.exclude")
    question = f"docs/specs: 1 finding in 1 file (E-CITE-UNKNOWN 1). {ASKED}"
    assert plan.code == 0 and question in lines and lines[lines.index(question) + 1] == candidate, \
        plan.out + plan.err


FIRST = {"text/0001-one.md": "# One\n", "text/0002-two.md": "# Two\n",
         "README.md": "# Proposals\n\nSee [the template](0000-template.md).\n",
         "process/guide.md": "Read [the rules](rules.md).\n"}
"""rust-lang/rfcs's and swiftlang/swift-evolution's day one, small: a remote holding no configuration, the records in
`text`, and two files outside it that each hold a link to a file no tree holds, findings that exist before any
declaration."""
FIRST_ASK = ("tessr: error[E-DECLARE-ASK]: text: declaring rfcs gives findings in 2 folders whose outcome its owner "
             "decides, and no terminal is here to ask")


def test_ac395_the_first_declaration_asks_the_findings_no_configuration_judged_so_check_passes_after_the_adoption(
        world, tmp_path):
    """ADR-26.2.25.2: while the default branch holds no configuration, `setup declare` asks about every debt finding
    of the check the declaration would give, its Registry's or not, as `init`'s draft does: none of them was
    classified when it arose, since no configuration judged it. Answered, the declaration lands, the Ledger's creation
    adopts the records, and `check` exits 0 on the very next run."""
    seed = world.repo("first-seed")
    for rel, text in FIRST.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    remote = world.bare("first.git")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = world.clone(remote, "first")
    declare = ("setup", "declare", "text", "--key", "rfcs", "--prefix", "RFC")
    planned = world.tessr(clone, *declare, "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    units = [(unit["unit"], unit["codes"]) for unit in planned.json()["debt"]["units"]]
    assert units == [("README.md", {"E-LINK-TARGET": 1}), ("process", {"E-LINK-TARGET": 1})], (
        f"the plan of the first declaration must ask about the findings outside the folder it declares, found the "
        f"units {units}\n{planned.out}")
    refused = world.tessr(clone, *declare)
    assert refused.code == 1 and refused.err.startswith(FIRST_ASK), (
        f"with no terminal, the first declaration must refuse E-DECLARE-ASK for the two units it leaves unanswered, "
        f"exit {refused.code}\n{refused.out}{refused.err}")
    assert not (clone / CONFIG).exists(), "a refused declaration wrote the configuration"
    answered = world.tessr(clone, *declare, "--debt", "README.md", "--debt", "process")
    assert answered.code == 0, answered.out + answered.err
    assert citations(clone)["debt"] == ["README.md", "process/guide.md"], citations(clone)
    (clone / "guides").mkdir()
    write_lf(clone / "guides/one.md", "# One\n")
    second = world.tessr(clone, "setup", "declare", "guides", "--prefix", "GUIDE", "--plan", "--json")
    assert second.code == 0 and second.json()["debt"]["units"] == [], (
        f"a second declaration before the landing must not ask again about the files the first one wrote into "
        f"citations.debt\n{second.out}{second.err}")
    landed = run_bounded(["sh", "-c", 'git add .tessera/registries.toml && git commit -q -m "Declare Tessera registries" '
                          "&& git push -q origin main && tessr init"], cwd=clone,
                         env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert landed.returncode == 0, landed.stdout + landed.stderr
    assert world.tessr(clone, "resolve", "RFC-2").code == 0, "the Ledger's creation did not adopt the records"
    checked = world.tessr(clone, "check")
    assert checked.code == 0, (f"check right after a clean adoption must pass, every finding answered at the "
                               f"declaration; exit {checked.code}\n{checked.out}{checked.err}")


def test_ac395_once_a_configuration_landed_a_finding_outside_the_declared_registry_is_not_asked(world, tmp_path):
    """ADR-26.2.25.2: once the default branch holds a configuration, `setup declare` asks only about its own
    Registry's findings; a dead link written in another folder of the working tree is not its to ask."""
    clone = declaring_clone(world, tmp_path, "landed-other")
    (clone / "docs/other").mkdir()
    write_lf(clone / "docs/other/page.md", "Read [the rules](rules.md).\n")
    world.git(clone, "add", "docs/other/page.md")
    judged = world.tessr(clone, "check", "--json")
    assert [error["code"] for error in judged.json()["errors"]] == ["E-LINK-TARGET"], judged.out
    planned = world.tessr(clone, *DECLARE, "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    units = [unit["unit"] for unit in planned.json()["debt"]["units"]]
    assert units == ["README.md", "docs/guides"], (
        f"the declaration of specs must ask only about the findings it brings, found the units {units}")


NESTED = {"README.md": "# Proposals\n\nSee [the old page](old.md).\n", "docs/0001-one.md": "# One\n\nSee [gone](gone.md).\n",
          "docs/0002-two.md": "# Two\n", "docs/inner/0001-x.md": "# X\n\nSee [three](0003-missing.md).\n",
          "docs/inner/0002-y.md": "# Y\n"}
"""swiftlang/swift-evolution's `proposals` and `proposals/testing`, small: a remote holding no configuration, a Registry
folder `docs` holding a nested one, `docs/inner`, each with a record holding a dead link, and `README.md` holding one
outside both."""
OUTER = ("setup", "declare", "docs", "--key", "docs", "--prefix", "DOC")
INNER = ("setup", "declare", "docs/inner", "--key", "inner", "--prefix", "IN")


def nested_clone(world, name: str) -> Path:
    """A clone of a remote whose default branch holds `NESTED` and no configuration."""
    seed = world.repo(f"{name}-seed")
    for rel, text in NESTED.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    remote = world.bare(f"{name}.git")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name)


def citations_table(clone: Path) -> str:
    """The `[citations]` table of the clone's configuration as written, up to the next table."""
    text = (clone / CONFIG).read_text("utf-8")
    start = text.index("[citations]\n")
    end = text.find("\n[", start + 1)
    return text[start:] if end < 0 else text[start:end + 1]


def declared_in_order(world, tmp_path: Path, name: str, first: tuple[str, ...], answers: tuple[str, ...],
                      second: tuple[str, ...], paid: str) -> Path:
    """The two declarations of `NESTED` in one order: the first answered `answers`, which lists `paid` as debt, the
    second paying `paid` with its `check_links = false`; the second's plan, its `--json` and its write each drop the
    entry, and the commit its `next:` names passes the gate and the commit hook."""
    clone = nested_clone(world, name)
    declared = world.tessr(clone, *first, *answers)
    assert declared.code == 0, declared.out + declared.err
    assert citations(clone)["debt"] == ["README.md", paid], citations(clone)
    before = (clone / CONFIG).read_bytes()
    line = f"debt: {paid} (no finding left)"
    planned = world.tessr(clone, *second, "--plan")
    assert planned.code == 0 and f"would drop {line}" in planned.out.splitlines(), (
        f"the plan of the declaration that pays {paid} must say it would drop its entry, exit {planned.code}\n"
        f"{planned.out}{planned.err}")
    assert f'\n-  "{paid}",\n' in planned.out, f"the plan's diff must remove the entry {paid}\n{planned.out}"
    assert (clone / CONFIG).read_bytes() == before, "a plan wrote the configuration"
    as_json = world.tessr(clone, *second, "--plan", "--json")
    assert as_json.code == 0 and as_json.json()["debt_dropped"] == [paid], as_json.out + as_json.err
    written = world.tessr(clone, *second)
    assert written.code == 0 and f"dropped {line}" in written.out.splitlines(), (
        f"the declaration that pays {paid} must drop its entry in its write, exit {written.code}\n"
        f"{written.out}{written.err}")
    assert citations(clone)["debt"] == ["README.md"], citations(clone)
    world.git(clone, "add", CONFIG)
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert staged.code == 0, (f"the commit the declaration's next: names must pass the gate, exit {staged.code}\n"
                              f"{staged.out}{staged.err}")
    committed = run_bounded(["git", "commit", "-q", "-m", "Declare Tessera registries"], cwd=clone,
                            env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    return clone


def test_ac395_a_declaration_drops_each_debt_entry_it_pays_in_either_order(world, tmp_path):
    """ADR-8.2, *a declaration drops the entries it pays*: a Registry nested in another's folder, declared second, writes
    `check_links = false` over its folder, so the first declaration's debt entry of a file there holds no finding the
    gate judges; the second declaration drops it in the same diff, and both orders write the same `[citations]`."""
    outer_first = declared_in_order(world, tmp_path, "outer-first", OUTER,
                                     ("--debt", "README.md", "--debt", "docs/inner"), INNER, "docs/inner/0001-x.md")
    inner_first = declared_in_order(world, tmp_path, "inner-first", INNER, ("--debt", "README.md", "--debt", "docs"),
                                    OUTER, "docs/0001-one.md")
    assert citations_table(outer_first) == citations_table(inner_first) == '[citations]\ndebt = [\n  "README.md",\n]\n\n', (
        f"both orders must leave the same [citations] table, byte for byte, its one debt entry README.md\n"
        f"{citations_table(outer_first)!r}\n{citations_table(inner_first)!r}")


def test_ac395_a_history_answer_drops_the_landed_debt_entry_it_covers(world, tmp_path):
    """Once a configuration landed, the entry dropped is judged by the check the declaration would give, its own
    `--history` answer included, never by the default branch's lists, which still judge `docs/guides/old.md` as debt."""
    landed = REGISTRIES.replace('debt = ["notes.md"]', 'debt = ["docs/guides/old.md", "notes.md"]')
    remote = world.seeded_remote(landed, {**FILES, "docs/guides/old.md": "See [gone](gone.md).\n"})
    clone = declaring_clone(world, tmp_path, "history-paid", remote)
    ran = world.tessr(clone, *DECLARE, "--history", "docs/guides/**", "--debt", "README.md")
    assert ran.code == 0 and "dropped debt: docs/guides/old.md (no finding left)" in ran.out.splitlines(), (
        f"the history answer covers the landed debt file, whose entry the declaration must drop, exit {ran.code}\n"
        f"{ran.out}{ran.err}")
    assert '-debt = ["docs/guides/old.md", "notes.md"]' in ran.out, ran.out
    assert citations(clone) == {"history": ["docs/guides/**"], "debt": ["README.md", "notes.md"]}, citations(clone)
    world.git(clone, "add", CONFIG)
    staged = world.tessr(clone, "check", "--tree", "staged")
    assert staged.code == 0, staged.out + staged.err


def test_ac395_an_entry_naming_no_file_is_kept_whatever_pattern_matches_it(world, tmp_path):
    """ADR-8.2: an entry found `no such file` is a choice, a move to write or an entry to remove by hand, so the
    declaration keeps it, even when its own `--history` answer matches the path."""
    landed = REGISTRIES.replace('debt = ["notes.md"]', 'debt = ["docs/guides/moved.md", "notes.md"]')
    clone = declaring_clone(world, tmp_path, "history-gone", world.seeded_remote(landed, FILES))
    ran = world.tessr(clone, *DECLARE, "--history", "docs/guides/**", "--debt", "README.md", "--json")
    assert ran.code == 0 and ran.json()["debt_dropped"] == [], ran.out + ran.err
    assert "docs/guides/moved.md" in citations(clone)["debt"], citations(clone)


def history_remote(world, name: str, duplicate: bool = False) -> Path:
    """A remote whose `main` holds no configuration, a `README.md` with a dead link, and a folder `text` whose history
    gives the number 5 to two documents one after the other; with `duplicate`, `text` also holds two files stating 3."""
    seed = world.repo(f"{name}-seed")
    write_lf(seed / "README.md", "See [gone](gone.md).\n")
    (seed / "text").mkdir()
    for number, title in ((1, "one"), (2, "two"), (4, "four")):
        write_lf(seed / f"text/000{number}-{title}.md", f"# {title.title()}\n")
    write_lf(seed / "text/0005-first.md", "# First five\n")
    world.commit_all(seed, "add 5")
    world.git(seed, "rm", "-q", "text/0005-first.md")
    world.commit_all(seed, "delete 5")
    write_lf(seed / "text/0005-second.md", "# Second five\n")
    if duplicate:
        write_lf(seed / "text/0003-c.md", "# C\n")
        write_lf(seed / "text/0003-d.md", "# D\n")
    world.commit_all(seed, "add 5 again")
    remote = world.bare(f"{name}.git")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return remote


def test_ac395_the_ask_refusal_keeps_every_option_typed_and_its_last_command_runs(world, tmp_path):
    """AC-395's bullet amended on 2026-12-07 (PR #79): with no terminal, `E-DECLARE-ASK`'s three commands are the
    command as typed, `--reused`, `--title`, `--record` and `--candidates` kept, with `--plan` or the `--debt` answer
    added; the last one, run as printed, exits 0."""
    typed = ("setup", "declare", "text", "--key", "rfcs", "--prefix", "RFC", "--title", "RFCs")
    cases = (("plain", False, ("--reused", "RFC-5")), ("named", False, ("--reused", "RFC-5", "--candidates", "named")),
             ("record", True, ("--record", "text/0003-c.md", "--reused", "RFC-5")))
    for name, duplicate, extra in cases:
        clone = world.clone(history_remote(world, name, duplicate), name)
        refused = world.tessr(clone, *typed, *extra)
        assert refused.code == 1 and refused.err.startswith("tessr: error[E-DECLARE-ASK]: "), refused.out + refused.err
        command = "tessr " + " ".join(typed + extra)
        assert refused.err.splitlines()[-1] == (
            f"  next: to answer at a terminal: {command}; to answer in writing, read the findings it brings: "
            f"{command} --plan, then answer each folder: {command} --debt README.md"), (
            f"{name}: each command of the route is the command as typed\n{refused.err}")
        assert not (clone / ".tessera").exists(), refused.err
        if clone not in world.clones:
            world.clones.append(clone)
        ran = run_bounded(["sh", "-c", f"{command} --debt README.md"], cwd=clone, env={**world.env, **shim(tmp_path)},
                          capture_output=True, encoding="utf-8")
        assert ran.returncode == 0, f"{name}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"


def test_ac395_the_plans_record_line_keeps_every_option_typed(world):
    """The plan's `record:` line, which names `--record`, is the command as typed with it, `--reused` kept, as the
    refusal's route is (AC-395's bullet amended on 2026-12-07, PR #79)."""
    clone = world.clone(history_remote(world, "record-line", duplicate=True), "record-line")
    planned = world.tessr(clone, "setup", "declare", "text", "--key", "rfcs", "--prefix", "RFC", "--reused", "RFC-5",
                          "--plan")
    assert planned.code == 0, planned.out + planned.err
    assert ("  record: when one file of a duplicate is the record, name it: tessr setup declare text --key rfcs "
            "--prefix RFC --reused RFC-5 --record <path>") in planned.out.splitlines(), planned.out
