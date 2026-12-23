"""AC-351: on a repository shaped as a real documentation repository (`support.docs_repo_shape`), the `next:` lines
from `tessr init` adopt its decision records and design notes in place, with no document modified. The criteria
AC-338 to AC-350 prove each adoption fix alone; this proves they compose, end to end through the CLI, git, the commit
hook and a bare remote.

The answers are written, as a user who is not at a terminal writes them (ADR-26.2.23): `tessr init --plan --json`'s
`"draft"` saved as `.tessera/registries.toml`, the second numbering's pattern widened to `technical_docs/history/**`
and the `technical_docs/history` unit's lines deleted from `[citations] debt`, as its comment says: the answers a user
of that repository gives, every other folder keeping its default, debt. From `tessr init`, only each command a step names next is run, as
printed, with `sh` from the clone's root (`docs_repo_shape.replay`): the last `next:` line of a step that exits 0, the
refusal's `next:` of one that does not; no other command changes the clone. The commands the tests then run, `check`,
`resolve` and `brief`, read and write nothing a step reads. The replay runs twice, each from a fresh fixture built at
the same path, every commit dated (`COMMIT_DATES`, `REPLAY_DATE`), so the two transcripts are compared byte for byte
with nothing masked. Both runs are made once per process (`replayed`), and each bullet of AC-351 is its own test.

No finding lies on an Entry's title line, a record of `adr` or `design-notes` (RUL-156.4), nor under
`technical_docs/history`, which the answers exclude. The study's 4-digit citations `ADR-00<nn>` are `E-CITE-WIDTH`, the
template's 3-digit padded ones outside the history `E-CITE-PADDED`, and only the twelve of markdown files are planned by
`tessr fix --plan`, which touches no file of the history and no line of the script of deliberate fixtures, whose padded
and fake ids name the exclusion (AC-369)."""

from __future__ import annotations

import json
import re
import shutil
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest

from support import docs_repo_shape as shape
from support.check import shim
from support.world import World, remove_tree, run_bounded
from tessr.citations.directives import IGNORE

ADR_REF = "refs/tessera/alloc/adr"
CONFIG = ".tessera/registries.toml"
WIDENED = f"{shape.HISTORY_ROOT}/**"
"""The one answer written: the second numbering's pattern, widened to the history's folder."""
NOTES_REF = "refs/tessera/alloc/design-notes"
DECLARING = "Declare Tessera registries"
AGENTS_SETUP = "tessr setup agents"
SECOND_NUMBERING = (f"would exclude: {shape.HISTORY_DIR} holds 20 numbered documents titled under ADR, the prefix of "
                    f"adr at {shape.ADR_DIR}: \"{shape.HISTORY_DIR}/**\" is in citations.exclude")
"""The line AC-351 states for `history/adr-v1` under `--plan`: a second numbering of the prefix `adr` drafts, never a
declaration, whose exclusion the draft holds, so the line advises nothing."""
STRICT = (f'would draft cite_policy = "strict" for adr: the tree holds another numbering of ADR ({shape.HISTORY_DIR} …), '
          "so a padded id is refused, never read as ADR's; set cite_policy = \"relaxed\" to read every padding")
"""The line AC-351 states for `adr` under `--plan`: the second numbering drafts its cite policy `strict` (ADR-7.2)."""
REPORTED = ("not declared: ", "would exclude: ", STRICT)
"""The plan's lines naming a folder it does not declare, then the cite policy it drafts, before its debt line."""
DEBT_STAKE = "debt: the registries declared above give "
"""The start of the plan's debt line, before one question per folder holding findings (AC-394)."""
DEBT_ASKED = ". Keep it as debt, record it as history, exclude it, or fix it? [debt]"
"""The end of each folder's question in the plan, its default `debt`."""
PADDED_NEXT = (f"if it means ADR-{6}, write ADR-{6}; if it is a fixture, write {IGNORE} <reason> on its line, or list "
               "its file in citations.exclude")
"""The `next:` of each padded id of the script of deliberate fixtures (AC-369)."""
RESOLVED = f"ADR-{6}.D1"
RETITLED = [f"ADR-{n}.D{k}" for n, k in shape.RETITLED]
"""The 5 sections retitled and edited before the first `init`, each spelled as `RESOLVED` is."""
PADDED_3 = re.compile(r"\bADR-0\d\d\b")
WIDTH_4 = re.compile(r"\bADR-00\d\d\b")
"""The decision heading AC-351 resolves, spelled so that it is not a citation of this repository's own records."""


def in_dir(files: dict[str, str], folder: str) -> dict[str, str]:
    return {path.removeprefix(folder + "/"): text for path, text in files.items() if path.startswith(folder + "/")}


def test_ac351_the_fixture_has_the_shape_the_criterion_states():
    """The generator builds the shape AC-351 states, counted from its files, not from its own constants."""
    files, gone = shape.tree()
    adrs = in_dir(files, shape.ADR_DIR)
    records = {name: text for name, text in adrs.items() if name != "README.md"}
    assert "README.md" in adrs and sorted(records) == sorted(f"{n:03d}-{shape.slug(n)}.md" for n in range(1, 41))
    for name, text in records.items():
        n = int(name[:3])
        assert text.startswith(f"# ADR-0{n} — " if n >= 29 else f"# ADR-{n} — "), name
        assert "**En clair\u00a0:**" in text and "**Domain:**" in text and "\n## Context\n" in text, name
        assert 1 <= len(re.findall(rf"^## ADR-{n}\.D\d+ — ", text, re.M)) <= 3, name
    assert sum(bool(re.search(r"^## ADR-\d+\.O1 — ", text, re.M)) for text in records.values()) == 6
    notes = in_dir(files, shape.NOTES_DIR)
    numbers = sorted(int(re.match(r"DN-(\d{3})-", name).group(1)) for name in notes)
    assert len(notes) == 67 and numbers[-1] == 163 and numbers[0] >= 1
    assert sum(text.splitlines()[0].find("v0") > 0 for text in notes.values()) == 1
    drained = {int(re.search(r"/DN-(\d{3})-", path).group(1)) for path in gone}
    assert len(drained) == 66 and not drained & set(numbers) and max(drained) < 163
    history = in_dir(files, shape.HISTORY_DIR)
    assert sorted(history) == sorted(f"{n:04d}-{shape.slug(n + 300)}.md" for n in range(1, 21))
    assert sum(bool(re.match(r"# ADR \d{4}: ", text)) for text in history.values()) == 17
    assert sum(bool(re.match(r"# ADR 0018 — |# ADR 00(19|20) — ", text)) for text in history.values()) == 3
    assert len(WIDTH_4.findall("\n".join(history.values()))) == 30
    studies = in_dir(files, shape.STUDIES_DIR)
    assert sorted(studies) == [f"001-{shape.slug(401)}.md", f"002-{shape.slug(402)}.md"]
    assert studies[f"001-{shape.slug(401)}.md"].count(shape.STUDY_CITES) == 2 and not WIDTH_4.search(
        studies[f"002-{shape.slug(402)}.md"])
    first = shape.commits()[0][1]
    for n, k in shape.RETITLED:
        path = f"{shape.ADR_DIR}/{n:03d}-{shape.slug(n)}.md"
        before, after = (re.search(rf"^## ADR-{n}\.D{k} — .*?(?=^## |\Z)", text, re.M | re.S).group(0)
                         for text in (first[path], files[path]))
        assert before.splitlines()[0] != after.splitlines()[0] and before.splitlines()[1:] != after.splitlines()[1:]
    assert shape.commits()[-1][0] == "Five decisions retitled"
    audits = sorted(in_dir(files, shape.AUDITS_DIR))
    assert len([a for a in audits if re.fullmatch(r"\d{4}-\d\d-\d\d-v\d+\.md", a)]) == 5
    assert len([a for a in audits if re.fullmatch(r"\d\d-[a-z-]+\.md", a)]) == 2 and len(audits) == 7
    assert len([c for c in in_dir(files, shape.CR_DIR) if re.fullmatch(r"CR-\d+-[a-z-]+\.md", c)]) == 10
    bibles = in_dir(files, shape.BIBLES_DIR)
    assert len(bibles) == 2 and all(Counter(re.findall(r"^## .+$", text, re.M)).most_common(1)[0][1] == 2
                                    for text in bibles.values())
    assert re.search(r"DN-(\d+)", files[shape.HOOK_SCRIPT]).group(1) in {str(n) for n in drained}
    assert shape.UNKNOWN_NOTE in files[shape.TEST_FIXTURE]
    script = files[shape.GATE_FIXTURES]
    assert PADDED_3.findall(script) == [f"ADR-{6:03d}"] * 3, script
    assert re.findall(r"\bADR-\d+\b", script) == [f"ADR-{6:03d}"] * 3 + [f"ADR-{9999}"] * 2, script
    body = "\n".join(line for text in files.values() for line in text.splitlines() if not line.startswith("#"))
    assert len(re.findall(r"\bADR-[1-9]\d*\.D\d+\b", body)) == 300
    outside = "\n".join(line for path, text in files.items()
                        if not path.startswith(shape.HISTORY_ROOT + "/") and path.endswith(".md")
                        for line in text.splitlines() if not line.startswith("#"))
    assert len(PADDED_3.findall(outside)) == 12 and len(WIDTH_4.findall(body)) == 32
    notes_of_release = {name: files[f"{shape.HISTORY_ROOT}/{name}"] for name in shape.RELEASE_NOTES}
    assert sorted(notes_of_release) == ["1.9.0.md", "1.9.1.md"], notes_of_release
    assert all(text.count(shape.RELEASE_CITES) == 2 and shape.RELEASE_CITES == f"ADR-{6:03d}"
               for text in notes_of_release.values()), notes_of_release
    cited = {f"ADR-{n}.D{k}" for n, k in shape.RETITLED} & set(re.findall(r"\bADR-\d+\.D\d+\b", "\n".join(
        notes.values())))
    assert len(cited) == 5
    assert f"]({shape.SIBLING_LINK})" in files["README.md"]


@dataclass(frozen=True)
class Run:
    """One replay on a fresh fixture, and what the tests read once it ended."""

    plan: shape.Step
    plan_status: str
    draft: str
    steps: list[shape.Step]
    tip: str
    drafted: dict
    ledgers: dict[str, dict[str, str | None]]
    head: str
    remote_main: str
    docs_adr: bool
    diff_stat: str
    check: shape.Step
    check_json: dict
    check_debt: shape.Step
    resolve: shape.Step
    retitled: list[shape.Step]
    brief: shape.Step
    fix_plan: shape.Step
    fix_root: shape.Step

    def transcript(self) -> bytes:
        return "\n".join(step.shown() for step in (self.plan, *self.steps, self.check, self.check_debt, self.resolve,
                                                    *self.retitled, self.brief, self.fix_plan,
                                                    self.fix_root)).encode("utf-8")


def without_unit(draft: str, unit: str) -> str:
    """`draft` with the lines of `unit` deleted from `[citations] debt`, as its comment says for an answer of history
    or exclude: the comment naming the unit, and each path below it up to the next comment or the list's end."""
    out, skipping = [], False
    for line in draft.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("# "):
            skipping = stripped.startswith(f"# {unit}: ")
        elif not stripped.startswith('"'):
            skipping = False
        if not skipping:
            out.append(line)
    kept = "".join(out)
    assert kept != draft, f"the draft holds no debt comment for {unit}:\n{draft}"
    return kept


def run_once(world: World, env: dict[str, str]) -> Run:
    """The fixture built at `world.root / "run"`, its clone replayed, then read; its engines stopped and the tree
    removed, so the next run is built at the same path."""
    base = world.root / "run"
    base.mkdir()
    remote = base / "docs-repo.git"
    world.git(base, "init", "--bare", "-q", str(remote))
    world.start(remote)
    seed = base / "seed"
    seed.mkdir()
    world.git(seed, "init", "-q")

    def fixture_git(repo: Path, extra: dict[str, str], *args: str) -> str:
        ran = run_bounded(["git", *args], cwd=repo, env={**world.env, **extra}, capture_output=True,
                          encoding="utf-8")
        assert ran.returncode == 0, f"git {' '.join(args)}: {ran.stderr}"
        return ran.stdout.strip()

    tip = shape.build(seed, fixture_git)[-1]
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = base / "docs-repo"
    world.git(base, "clone", "-q", str(remote), str(clone))
    world.clones.append(clone)
    tessr = shutil.which("tessr", path=env["PATH"])
    assert tessr is not None, f"no tessr on the shim's PATH {env['PATH']}"

    def read(*argv: str) -> shape.Step:
        # The shim's path: a bare name is looked up on this process's PATH, and on Windows as a `.exe` alone.
        ran = run_bounded([tessr, *argv], cwd=clone, env=env, capture_output=True, encoding="utf-8")
        return shape.Step(f"tessr {' '.join(argv)}", ran.returncode, ran.stdout, ran.stderr)

    try:
        plan = read("init", "--plan")
        plan_status = world.git(clone, "status", "--porcelain", "--untracked-files=all")
        draft = json.loads(read("init", "--plan", "--json").out)["steps"][0]["answer"]["draft"]
        (clone / ".tessera").mkdir()
        (clone / CONFIG).write_bytes(without_unit(draft.replace(f'"{shape.HISTORY_DIR}/**"', f'"{WIDENED}"'),
                                                  shape.HISTORY_ROOT).encode("utf-8"))
        steps = shape.replay(clone, env)
        declaring = world.git(clone, "log", "--first-parent", "--format=%H", f"--grep={DECLARING}", f"{tip}..HEAD")
        drafted = tomllib.loads(world.git(clone, "show", f"{declaring.splitlines()[-1]}:{CONFIG}")
                                if declaring else "")
        checked = read("check")
        checked_json = read("check", "--json")
        listed = read("check", "--debt")
        return Run(
            plan=plan, plan_status=plan_status, draft=draft, steps=steps, tip=tip, drafted=drafted,
            ledgers={ref: {name: world.ledger_file(remote, ref, name) for name in ("counter", "entries")}
                     for ref in (ADR_REF, NOTES_REF)},
            head=world.git(clone, "rev-parse", "HEAD"), remote_main=world.git(remote, "rev-parse", "main"),
            docs_adr=(clone / "docs/adr").exists(),
            diff_stat=world.git(clone, "diff", "--stat", tip, "HEAD", "--", "technical_docs"),
            check=checked, check_json=json.loads(checked_json.out or "{}"), check_debt=listed,
            resolve=read("resolve", RESOLVED),
            retitled=[read("resolve", address) for address in RETITLED], brief=read("brief", "DN-13"),
            fix_plan=read("fix", "--plan"), fix_root=read("fix", "--plan", "."))
    finally:
        world.stop_all()
        world.clones.clear()
        remove_tree(base)


@pytest.fixture(scope="module")
def replayed(tmp_path_factory: pytest.TempPathFactory) -> tuple[Run, Run]:
    world = World(tmp_path_factory.mktemp("ac351"))
    env = {**world.env, **shim(world.root / "shim"), **shape.IDENTITY, "GIT_AUTHOR_DATE": shape.REPLAY_DATE,
           "GIT_COMMITTER_DATE": shape.REPLAY_DATE}
    return run_once(world, env), run_once(world, env)


def transcript(run: Run) -> str:
    return run.transcript().decode("utf-8")


def drafting(run: Run) -> shape.Step:
    """`tessr init --plan`, the draft's lines and the bytes it would write: the first `init` of the route, whose
    answers are written rather than typed."""
    step = run.plan
    assert (step.command, step.code) == ("tessr init --plan", 0), step.shown()
    return step


def undeclared(run: Run) -> dict[str, str]:
    """Each line of the draft naming a folder it does not declare, `not declared:` or `would exclude:`, by that
    folder."""
    out = {}
    for line in drafting(run).out.splitlines():
        if line.startswith(REPORTED):
            out[line.split(": ", 1)[1].split(" ", 1)[0]] = line
    return out


def test_ac351_the_first_init_drafts_adr_and_design_notes_in_place_and_exits_0(replayed):
    run = replayed[1]
    step = drafting(run)
    adr, notes = run.drafted["registries"]["adr"], run.drafted["registries"]["design-notes"]
    assert adr["storage"] == {"kind": "directory", "path": shape.ADR_DIR, "file_name": "{n:03}-{title}.md",
                              "exclude": ["README.md"]}, step.shown()
    assert adr["document"].get("unlabelled") == "default", step.shown()
    labels = [(label["on"], label["syntax"]) for label in adr["document"]["labels"]]
    assert labels == [("heading", "{id}.{label} — ")], step.shown()
    assert notes["storage"] == {"kind": "directory", "path": shape.NOTES_DIR,
                                "file_name": "{PREFIX}-{n:03}-{title}.md"}, step.shown()
    printed = step.out.splitlines()
    assert not any(line.startswith("drafted adr at docs/adr") for line in printed), step.shown()
    assert not any(line.startswith("rename:") for line in printed), step.shown()


def test_ac351_the_plan_prints_the_drafts_lines_then_the_bytes_with_the_history_excluded_and_writes_nothing(replayed):
    run = replayed[1]
    step = drafting(run)
    shown, _, bytes_shown = step.out.partition(f"would write {CONFIG}:\n")
    assert bytes_shown == run.draft, step.shown()
    assert tomllib.loads(run.draft)["citations"]["exclude"] == [f"{shape.HISTORY_DIR}/**"], run.draft
    assert any(path.startswith(shape.HISTORY_ROOT + "/") for path in tomllib.loads(run.draft)["citations"]["debt"]), \
        run.draft
    assert SECOND_NUMBERING in shown.splitlines() and STRICT in shown.splitlines(), step.shown()
    assert tomllib.loads(run.draft)["registries"]["adr"]["cite_policy"] == "strict", run.draft
    questions = [line for line in shown.splitlines() if line.startswith(("init would ask", "  "))]
    assert questions[:3] == ["init would ask, and this plan takes each default in brackets:",
                             "  Project name [docs-repo]", "  Scope [docs-repo] (from origin's URL)"], step.shown()
    lines = [line for line in shown.splitlines() if line not in questions]
    stake = next((index for index, line in enumerate(lines) if line.startswith(DEBT_STAKE)), len(lines))
    assert all(line.startswith(REPORTED) for line in lines[:stake]), \
        f"the plan prints its not declared: and would exclude: lines, no drafted line and no next:\n{step.shown()}"
    asked = lines[stake + 1:]
    assert stake < len(lines) and asked and all(line.endswith(DEBT_ASKED) for line in asked), \
        f"then its debt line, and one question per folder holding findings, each with the default debt:\n{step.shown()}"
    folders = [line.split(": ", 1)[0] for line in asked]
    assert len(set(folders)) == len(folders) and shape.HISTORY_ROOT in folders, step.shown()
    assert run.plan_status == "", f"the plan wrote:\n{run.plan_status}"
    assert run.drafted["citations"]["exclude"] == [WIDENED], run.drafted
    assert not any(path.startswith(shape.HISTORY_ROOT + "/") for path in run.drafted["citations"]["debt"]), run.drafted


def test_ac351_the_first_init_names_change_requests_audits_and_studies_with_their_prefix(replayed):
    lines = undeclared(replayed[1])
    declare = f"tessr setup declare {shape.CR_DIR} --key change-requests --prefix CR"
    assert lines.get(shape.CR_DIR, "").endswith(declare), lines
    assert lines.get(shape.AUDITS_DIR, "").endswith("--prefix <PREFIX>"), lines
    assert lines.get(shape.STUDIES_DIR, "").endswith("--prefix <PREFIX>"), lines


def test_ac351_the_first_init_reports_the_history_as_a_second_numbering_and_names_no_bibles_or_claude(replayed):
    lines = undeclared(replayed[1])
    assert lines.get(shape.HISTORY_DIR) == SECOND_NUMBERING, lines
    assert "tessr setup declare" not in lines[shape.HISTORY_DIR], lines
    assert not any("if it is a history" in line for line in drafting(replayed[1]).out.splitlines()), lines
    named = [folder for folder in lines if folder.startswith((shape.BIBLES_DIR, ".claude"))]
    assert named == [], "\n".join(lines[folder] for folder in named)


def test_ac351_the_second_init_creates_both_ledgers_counted_from_the_history(replayed):
    run = replayed[1]
    adr, notes = run.ledgers[ADR_REF], run.ledgers[NOTES_REF]
    assert (adr["counter"], notes["counter"]) == ("40\n", "163\n"), run.ledgers
    adr_rows = [line.split("\t")[:3] for line in adr["entries"].splitlines()]
    assert [(int(n), state) for n, state, _ in adr_rows] == [(n, "active") for n in shape.ADRS], adr["entries"]
    assert not any(locator == "README.md" for _, _, locator in adr_rows), adr["entries"]
    states = Counter(line.split("\t")[1] for line in notes["entries"].splitlines())
    assert states == {"active": len(shape.PRESENT), "removed": len(shape.DRAINED)} == {"active": 67, "removed": 66}, \
        notes["entries"]
    removed = sorted(int(line.split("\t")[0]) for line in notes["entries"].splitlines() if "\tremoved\t" in line)
    assert removed == list(shape.DRAINED), removed
    assert not run.docs_adr, transcript(run)


def test_ac351_setup_agents_and_its_next_land(replayed):
    run = replayed[1]
    commands = [step.command for step in run.steps]
    assert AGENTS_SETUP in commands, transcript(run)
    agents = commands.index(AGENTS_SETUP)
    assert len(run.steps) == agents + 2, transcript(run)
    landing = run.steps[agents + 1]
    assert landing.command == shape.next_line(run.steps[agents].out), transcript(run)
    assert landing.command.endswith("git push origin main") and landing.code == 0, landing.shown()
    assert run.head == run.remote_main, f"main at {run.remote_main} on the remote, the clone at {run.head}"


def test_ac351_the_route_ends_by_itself_and_modifies_no_document(replayed):
    """The first `tessr init`, over the draft not landed yet, refuses at its validation and names the landing; every
    later step exits 0, each the command the step before names, until one names none."""
    run = replayed[1]
    first = run.steps[0]
    assert (first.command, first.code) == ("tessr init", 1), first.shown()
    assert first.err.startswith("tessr: error[E-CONFIG-SOURCE]: "), first.shown()
    assert all(step.code == 0 for step in run.steps[1:]), transcript(run)
    assert len(run.steps) <= shape.ROUTE_LIMIT and shape.step_next(run.steps[-1]) is None, transcript(run)
    assert [step.command for step in run.steps[1:]] == [shape.step_next(step) for step in run.steps[:-1]], \
        transcript(run)
    assert run.diff_stat == "", run.diff_stat


def findings(run: Run, code: str) -> list[tuple[str, str]]:
    """Each debt finding of `code` in the check after the route: its location's path, and what it found."""
    return [(error["location"].split(":", 1)[0], error["found"].split(" ", 1)[0])
            for error in run.check_json["debt"] if error["code"] == code]


def test_ac351_check_leaves_exactly_the_findings_the_route_does_not_follow(replayed):
    """The check after the route exits 0: every finding left is debt, its `debt:` line counting them, and `check
    --debt` lists them, each on standard error."""
    run = replayed[1]
    shown = run.check.shown() + "\n" + run.check_debt.shown()
    assert run.check.code == 0 and run.check_json.get("exit") == 0 and run.check_json["errors"] == [], shown
    debt = run.check_json["debt"]
    counted = f"debt: {len(debt)} findings in {len({error['location'].split(':', 1)[0] for error in debt})} files, "
    assert any(line.startswith(counted) for line in run.check.out.splitlines()), shown
    assert run.check_debt.code == 0 and run.check_debt.err.count("tessr: debt[") == len(debt), shown
    assert set(Counter(error["code"] for error in debt)) == {
        "E-CITE-REMOVED", "E-CITE-PADDED", "E-CITE-WIDTH", "E-LINK-TARGET", "E-CITE-UNKNOWN"}, shown
    titles = [error["location"] for error in debt if error["location"].startswith((shape.ADR_DIR, shape.NOTES_DIR))]
    assert titles == [], shown
    history = [error["location"] for error in debt if error["location"].startswith(shape.HISTORY_ROOT + "/")]
    assert history == [], shown
    files, _ = shape.tree()
    widths = Counter((path, found) for path, text in files.items() if path.startswith(shape.STUDIES_DIR + "/")
                     for found in WIDTH_4.findall(text))
    assert sum(widths.values()) == 2 and Counter(findings(run, "E-CITE-WIDTH")) == widths, shown
    assert sorted(found for _, found in findings(run, "E-CITE-PADDED")) == sorted(shape.PADDED + shape.GATE_PADDED), \
        shown
    script = [error for error in debt if error["location"].startswith(shape.GATE_FIXTURES + ":")]
    assert [(error["code"], error["next"]) for error in script if error["code"] == "E-CITE-PADDED"] == [
        ("E-CITE-PADDED", PADDED_NEXT)] * 3, shown
    assert findings(run, "E-LINK-TARGET") == [("README.md", shape.SIBLING_LINK)], shown
    drained = Counter({(shape.HOOK_SCRIPT, f"DN-{shape.HOOK_CITES}"): 1})
    drained.update((f"{shape.AUDITS_DIR}/{name}", f"DN-{n}") for name, cited in zip(shape.AUDITS, shape.AUDIT_CITES)
                   for n in cited)
    assert Counter(findings(run, "E-CITE-REMOVED")) == drained, shown
    assert Counter(findings(run, "E-CITE-UNKNOWN")) == Counter(
        [(shape.TEST_FIXTURE, shape.UNKNOWN_NOTE)] + [(shape.GATE_FIXTURES, fake) for fake in shape.GATE_FAKE]), shown
    unknown = [error["next"] for error in debt if error["code"] == "E-CITE-UNKNOWN"]
    assert unknown == ["tessr system fetch && tessr check --fetched --debt"] * 3, shown


def test_ac351_a_bare_fix_plan_leaves_the_twelve_debt_files_and_counts_them(replayed):
    plan = replayed[1].fix_plan
    assert not any(line.startswith(("--- a/", "+++ b/")) for line in plan.out.splitlines()), plan.shown()
    assert "fix: 0 planned, 0 not planned, 12 in debt not planned (each has one rewrite: tessr check --debt lists " \
        "them)" in plan.out.splitlines(), plan.shown()


def test_ac351_fix_plan_of_the_root_rewrites_the_twelve_padded_citations_of_markdown_files_alone(replayed):
    plan = replayed[1].fix_root
    removed = [line[1:] for line in plan.out.splitlines() if line.startswith("-") and not line.startswith("---")]
    added = [line[1:] for line in plan.out.splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert sorted(found for line in removed for found in PADDED_3.findall(line)) == sorted(shape.PADDED), plan.shown()
    assert [PADDED_3.sub(lambda match: "ADR-" + match.group(0)[5:], line) for line in removed] == added, plan.shown()
    assert any(line.startswith("fix: 12 planned, ") for line in (plan.out + plan.err).splitlines()), plan.shown()
    touched = [line for line in plan.out.splitlines() if line.startswith(("--- a/", "+++ b/"))]
    assert touched and not any(line[6:].startswith(shape.HISTORY_ROOT + "/") for line in touched), plan.shown()
    assert all(line.endswith(".md") for line in touched), plan.shown()
    assert not any(shape.GATE_FIXTURES in line for line in plan.out.splitlines()), plan.shown()


def test_ac351_resolve_and_brief_read_the_adopted_records(replayed):
    run = replayed[1]
    assert run.resolve.code == 0, run.resolve.shown()
    resolved = run.resolve.out.splitlines()[0].split("\t")
    assert resolved[0] == RESOLVED and resolved[1].startswith(f"{shape.ADR_DIR}/006-"), run.resolve.shown()
    assert resolved[-1] == "bound", run.resolve.shown()
    for address, step in zip(RETITLED, run.retitled):
        assert step.code == 0 and step.out.split("\t", 1)[0] == address, step.shown()
        assert step.out.splitlines()[0].endswith("\tbound"), step.shown()
    assert run.brief.code == 0, run.brief.shown()
    text = run.brief.out.split("== text ==\n", 1)[-1].split("\n== ", 1)[0]
    assert shape.note(shape.EDITED, shape.first_cited(shape.EDITED), edited=True).strip() in text, run.brief.shown()


def test_ac351_two_runs_from_fresh_fixtures_print_the_same_bytes(replayed):
    first, second = replayed
    assert first.transcript() == second.transcript(), "the two replays' transcripts differ"
