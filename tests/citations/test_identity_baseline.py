"""AC-125, the identity baseline (ADR-6.2, UGD-7.1): `[identity] baseline = "<commit>"` bounds the history a
Citation's judgement reads. Every attribution names `^<C>`, C the effective identity baseline; a line git credits to C
is judged as introduced there, a record's by its Address alone; a line credited to another boundary commit keeps its own
introduction. The declaration is verified by `check` (`E-CHECK-BASELINE`), a repository's first one may be vouched for
by a ruling, the baseline advances by itself across the commits that touch no judged path, and it is carried over a
schema bump through configuration-only commits (`E-CHECK-BUMP` when it is not).

Each fixture is a local-mode repository whose `docs/specs/SPEC-1.md` holds `## 2. Errors` and whose `NOTES.md` cites
`SPEC-1.2`."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from support.world import configured as configured_for, write_lf as _write_lf

REGISTRIES = """\
schema = 15

[project]
name = "baseline"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/specs"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
SCHEMA_8_REGISTRIES = configured_for(REGISTRIES, "").replace("schema = 15\n", "schema = 8\n", 1)
"""`REGISTRIES` at schema 8, a schema this build does not read, in one file as schema 14 holds it."""
RULINGS = """
[registries.rul]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "directory"
path = "docs/rulings"
"""
CONFIG = ".tessera/registries.toml"
SPEC = "docs/specs/SPEC-1.md"
SPEC_DOC = "# SPEC-1 — Spec\n\n## 1. Intro\n\nThe intro.\n\n## 2. Errors\n\nThe errors it raises.\n"
REWRITTEN = SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", "## 2. Faults\n\nAnother text.")
RENUMBERED = ("# SPEC-1 — Spec\n\n## 1. Intro\n\nThe intro.\n\n## 2. Limits\n\nThe limits it keeps.\n\n"
              "## 3. Errors\n\nThe errors it raises.\n")
NOTES = "NOTES.md"
NOTES_AT = "NOTES.md:3:5"
CITING = "# Notes\n\nSee SPEC-1.2 for the errors.\n"
BASELINE_AT = ".tessera/registries.toml#identity.baseline"


def write_lf(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


KEYS = {"docs/specs": "spec", "docs/rulings": "rul"}
"""The Registry each storage path of these fixtures holds."""


def adopt(world, repo: Path, *storages: str) -> None:
    """Each storage's documents adopted. The fixtures commit their configuration, then documents numbered by hand,
    before the first convergence: the first install ADR-2.2 names, whose Ledger `--new-ledger` creates."""
    named = [word for storage in storages for word in ("--new-ledger", KEYS[storage])]
    for argv in (("setup", "converge", *named, "--json"), *(("adopt", storage, "--json") for storage in storages)):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"{argv}: {result.out}{result.err}"


def cited(world, name: str = "repo", registries: str = REGISTRIES) -> tuple[Path, str, str]:
    """A first commit, then P writing the spec and `NOTES.md` citing `SPEC-1.2`, adopted; then C, a commit changing
    neither. The repository, P and C."""
    repo = world.repo(name)
    world.write_config(repo, registries, remote="")
    write_lf(repo, "README.md", "# Readme\n")
    world.commit_all(repo, "the first commit")
    write_lf(repo, SPEC, SPEC_DOC)
    write_lf(repo, NOTES, CITING)
    p = world.commit_all(repo, "P: the spec, and NOTES.md citing SPEC-1.2")
    adopt(world, repo, "docs/specs")
    write_lf(repo, "src/x.py", "x = 1\n")
    c = world.commit_all(repo, "C: a file no Citation names")
    return repo, p, c


def declare(world, repo: Path, commit: str, vouched: str | None = None) -> None:
    """`[identity] baseline = <commit>` (and `vouched`) staged in place of the table the configuration holds."""
    text = (repo / CONFIG).read_text("utf-8").split("\n[identity]\n", 1)[0]
    table = f'\n[identity]\nbaseline = "{commit}"\n' + (f'vouched = "{vouched}"\n' if vouched is not None else "")
    write_lf(repo, CONFIG, text + table)
    world.git(repo, "add", CONFIG)


def check(world, repo: Path, tree: str, env: dict[str, str] | None = None) -> dict:
    result = world.tessr(repo, "check", "--tree", tree, "--json", env=env)
    payload = result.json()
    assert result.code == payload["exit"], result.out + result.err
    return payload


def located(payload: dict) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in payload["errors"]]


def refused(payload: dict) -> str:
    """The one `E-CHECK-BASELINE` a refused declaration gives, before C2; its message."""
    assert (payload["exit"], located(payload), payload["arms_run"]) == (1, [("E-CHECK-BASELINE", BASELINE_AT)], ["C1"]), \
        payload
    return payload["errors"][0]["message"]


def blames(world, repo: Path, trace: Path, tree: str) -> tuple[dict, list[str]]:
    """`check --tree <tree> --json` run by a fresh engine under `GIT_TRACE`, and every blame it ran."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    write_lf(trace.parent, trace.name, "")
    payload = check(world, repo, tree, {"GIT_TRACE": str(trace)})
    return payload, [line for line in trace.read_text("utf-8").splitlines() if " blame " in line]


def test_ac125_an_identity_baseline_bounds_the_history_read(world, tmp_path):
    repo, _, c = cited(world)
    declare(world, repo, c)
    staged = check(world, repo, "staged")
    assert (staged["exit"], staged["errors"]) == (0, []), staged
    landed = world.commit_all(repo, "L: the identity baseline at C")
    payload, blamed = blames(world, repo, tmp_path / "trace", "default")
    assert payload["errors"] == [], payload
    assert payload["configuration"]["baseline"] == {"declared": c, "effective": landed, "read_at": landed}, payload
    assert blamed == [], f"every line the tree holds is the identity baseline's own, no blame runs:\n{blamed}"
    text = world.tessr(repo, "check", "--tree", "default", "--verbose")
    assert text.out == (f"✓ 0 findings\ncoordinate: commit {landed}\nconfiguration: default branch at {landed[:12]}\nledgers:\n"
                        f"  spec {payload['ledgers']['spec']}\n"), text.out
    write_lf(repo, SPEC, REWRITTEN)
    rewritten = world.commit_all(repo, "R: ## 2. retitled and rewritten")
    after = check(world, repo, "default")
    assert located(after) == [("E-CITE-IDENTITY", NOTES_AT)], after
    assert f"commit {rewritten[:12]}" in after["errors"][0]["message"], after


def test_ac125_a_tree_staged_on_the_identity_baseline_itself_is_judged_without_a_blame(world, tmp_path):
    """`HEAD` is the effective identity baseline L, and the staged tree shortens `NOTES.md`, its Citation moved from line 3
    to line 1: every line `HEAD` holds is the baseline's, so `check --tree staged` judges the staged Citation and runs no
    blame of L, whose range `^L L` holds no commit (git would read the shorter working-tree file in its place)."""
    repo, _, c = cited(world)
    declare(world, repo, c)
    landed = world.commit_all(repo, "L: the identity baseline at C")
    write_lf(repo, NOTES, "See SPEC-1.2 for the errors.\n")
    world.git(repo, "add", NOTES)
    payload, blamed = blames(world, repo, tmp_path / "trace", "staged")
    assert (payload["exit"], payload["errors"]) == (0, []), payload
    assert payload["configuration"]["baseline"]["effective"] == landed, payload["configuration"]
    assert not [line for line in blamed if f" ^{landed} {landed} " in f" {line} "], "\n".join(blamed)
    write_lf(repo, SPEC, REWRITTEN)
    world.git(repo, "add", SPEC)
    rewritten = check(world, repo, "staged")
    assert located(rewritten) == [("E-CITE-IDENTITY", "NOTES.md:1:5")], rewritten


def advanced(world, name: str, first: Callable[[Path], None]) -> tuple[Path, str, str, str]:
    """C declared by L, then three default-branch commits: the first made by `first`, the second editing the spec,
    the third a source file. The repository, C, L and the first commit."""
    repo, _, c = cited(world, name)
    declare(world, repo, c)
    landed = world.commit_all(repo, "L: the identity baseline at C")
    first(repo)
    one = world.commit_all(repo, "X1: the first commit after L")
    write_lf(repo, SPEC, SPEC_DOC.replace("The intro.", "The intro, edited."))
    world.commit_all(repo, "X2: the spec edited")
    write_lf(repo, "src/x.py", "x = 2\n")
    world.commit_all(repo, "X3: a source file")
    return repo, c, landed, one


def configured(old: str, new: str) -> Callable[[Path], None]:
    """A first commit replacing `old` by `new` in the configuration file."""
    def edit(repo: Path) -> None:
        text = (repo / CONFIG).read_text("utf-8")
        assert text.count(old) == 1, text
        write_lf(repo, CONFIG, text.replace(old, new))
    return edit


def test_ac125_the_identity_baseline_advances_by_itself_across_commits_that_touch_no_judged_path(world, tmp_path):
    repo, c, _, first = advanced(world, "repo", lambda repo: write_lf(repo, "README.md", "# Readme\n\nSee SPEC-1.2.\n"))
    payload, blamed = blames(world, repo, tmp_path / "trace", "default")
    assert payload["errors"] == [], payload
    assert (payload["configuration"]["baseline"]["declared"], payload["configuration"]["baseline"]["effective"]) == (
        c, first), payload["configuration"]
    assert blamed and all(f" ^{first} " in f" {line} " for line in blamed), "\n".join(blamed)
    assert check(world, repo, "default") == payload, "the same tree judged twice gave another answer"


def test_ac125_a_gitattributes_change_stops_the_advance(world):
    repo, _, landed, _ = advanced(world, "repo", lambda repo: write_lf(repo, "docs/.gitattributes", "*.md text\n"))
    payload = check(world, repo, "default")
    assert (payload["errors"], payload["configuration"]["baseline"]["effective"]) == ([], landed), payload


def test_ac125_a_settings_only_commit_is_crossed(world):
    repo, _, _, first = advanced(world, "repo", configured('title = "Specs"\n', 'title = "Specs"\ncheck_links = false\n'))
    payload = check(world, repo, "default")
    assert (payload["errors"], payload["configuration"]["baseline"]["effective"]) == ([], first), payload


def test_ac125_a_form_change_stops_the_advance(world):
    repo, _, landed, _ = advanced(world, "repo", configured("required = true\n", "required = false\n"))
    payload = check(world, repo, "default")
    assert (payload["errors"], payload["configuration"]["baseline"]["effective"]) == ([], landed), payload


def history_repo(world) -> tuple[Path, str]:
    """P under schema 8 citing `SPEC-1.2`, the bump to schema 14 declaring `spec` and `rul`, `RUL-7` adopted, and C
    changing neither: `check --tree C` gives `E-CITE-HISTORY`. The repository and C."""
    repo = world.repo("repo")
    write_lf(repo, CONFIG, SCHEMA_8_REGISTRIES)
    write_lf(repo, SPEC, SPEC_DOC)
    write_lf(repo, NOTES, CITING)
    world.commit_all(repo, "P: spec under schema 8, NOTES.md cites SPEC-1.2")
    world.write_config(repo, REGISTRIES + RULINGS, remote="")
    write_lf(repo, f"docs/rulings/RUL-{7}.md", "# RUL-7 — The first identity baseline\n\nDeclared on the Founder's word.\n")
    world.commit_all(repo, "B: the bump to schema 14, and the ruling")
    adopt(world, repo, "docs/specs", "docs/rulings")
    write_lf(repo, "src/x.py", "x = 1\n")
    c = world.commit_all(repo, "C: a file no Citation names")
    assert located(check(world, repo, c)) == [("E-CITE-HISTORY", NOTES_AT)]
    return repo, c


def test_ac125_the_first_identity_baseline_on_the_founder_s_word(world):
    repo, c = history_repo(world)
    declare(world, repo, c)
    assert "E-CITE-HISTORY at NOTES.md:3:5" in refused(check(world, repo, "staged"))
    declare(world, repo, c, "RUL-9")
    assert "[identity] vouched = RUL-9 names no ruling that resolves" in refused(check(world, repo, "staged"))
    declare(world, repo, c, "RUL-7")
    staged = check(world, repo, "staged")
    assert (staged["exit"], staged["errors"]) == (0, []), staged
    world.commit_all(repo, "L: the first identity baseline, on RUL-7")
    assert check(world, repo, "default")["errors"] == []
    write_lf(repo, "src/x.py", "x = 2\n")
    later = world.commit_all(repo, "X: a source file")
    declare(world, repo, later, "RUL-7")
    assert "and the default branch declares" in refused(check(world, repo, "staged"))
    declare(world, repo, later)
    moved = check(world, repo, "staged")
    assert (moved["exit"], moved["errors"]) == (0, []), moved
    world.commit_all(repo, "M: the identity baseline moved, unvouched")
    write_lf(repo, "src/x.py", "x = 3\n")
    newer = world.commit_all(repo, "Y: a source file")
    declare(world, repo, newer, "RUL-7")
    assert "and the default branch declares" in refused(check(world, repo, "staged"))


def forked_before(world) -> tuple[Path, str]:
    """Branch `b` forked at P; on the default branch, `## 2. Errors` moved to `## 3.`, a new `## 2. Limits`, and the
    default branch's line rewritten to `SPEC-1.3`; then C, and L declaring C; `b` then gains a file of its own. The
    repository and L."""
    repo, p, _ = cited(world)
    world.git(repo, "branch", "b", p)
    write_lf(repo, SPEC, RENUMBERED)
    write_lf(repo, NOTES, CITING.replace("SPEC-1.2", "SPEC-1.3"))
    world.commit_all(repo, "## 2. moved to ## 3., a new ## 2. Limits, the default branch's line rewritten")
    write_lf(repo, "src/x.py", "x = 2\n")
    c = world.commit_all(repo, "C: a file no Citation names")
    declare(world, repo, c)
    landed = world.commit_all(repo, "L: the identity baseline at C")
    world.git(repo, "checkout", "-q", "b")
    write_lf(repo, "OTHER.md", "# Other\n")
    world.commit_all(repo, "b: a file of its own")
    world.git(repo, "checkout", "-q", "main")
    return repo, landed


def merged(world, repo: Path, *branches: str) -> str:
    """The merge of `branches` into the checked-out branch, keeping `b`'s `NOTES.md`, which only that file changes
    against the first parent among the files `b` and the default branch both hold."""
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", *branches)
    world.git(repo, "checkout", "b", "--", NOTES)
    world.git(repo, "commit", "-q", "-m", f"the merge of {', '.join(branches)}, keeping b's NOTES.md")
    return world.git(repo, "rev-parse", "HEAD")


def stale_at_notes(payload: dict) -> None:
    assert located(payload) == [("E-CITE-STALE", NOTES_AT)], payload
    assert payload["errors"][0]["expected"] == "SPEC-1.3", payload


def test_ac125_the_merge_case_keeps_its_own_introduction(world):
    """The merge of `b` judged before it lands, the default branch at L: git credits `b`'s line to P, a boundary of
    `^L` other than L, and the line keeps its introduction at P."""
    repo, _ = forked_before(world)
    world.git(repo, "checkout", "-q", "-b", "landing", "main")
    merged(world, repo, "b")
    stale_at_notes(check(world, repo, "HEAD"))


def test_ac125_a_landed_merge_of_a_branch_forked_before_the_baseline_stops_the_advance(world):
    """Landed, the merge M touches only `NOTES.md` against its first parent; it brings commits that are no descendants
    of C, so the advance stops at M's first parent and `b`'s line is still judged from P."""
    repo, landed = forked_before(world)
    merged(world, repo, "b")
    payload = check(world, repo, "default")
    stale_at_notes(payload)
    assert payload["configuration"]["baseline"]["effective"] == landed, payload["configuration"]


def test_ac125_a_merge_bringing_commits_that_are_no_descendants_of_the_baseline_stops_the_advance(world):
    """C an empty commit on F; `b` forked at F, holding a file of its own; L declares C. The merge of `b` changes no
    judged path against either parent but L's configuration-only step, and `b`'s own commit touches none, yet that
    commit is no descendant of C: the advance stops at the merge's first parent."""
    repo, _, _ = cited(world)
    world.git(repo, "branch", "b")
    world.git(repo, "commit", "-q", "--allow-empty", "-m", "C: an empty commit")
    c = world.git(repo, "rev-parse", "HEAD")
    declare(world, repo, c)
    landed = world.commit_all(repo, "L: the identity baseline at C")
    world.git(repo, "checkout", "-q", "b")
    write_lf(repo, "OTHER.md", "# Other\n")
    world.commit_all(repo, "b: a file of its own")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    payload = check(world, repo, "default")
    assert (payload["errors"], payload["configuration"]["baseline"]["effective"]) == ([], landed), payload


def test_ac125_an_octopus_merge_is_read_the_same_way(world):
    repo, landed = forked_before(world)
    world.git(repo, "checkout", "-q", "-b", "after", "main")
    write_lf(repo, "AFTER.md", "# After\n")
    world.commit_all(repo, "a branch forked after C")
    world.git(repo, "checkout", "-q", "main")
    merged(world, repo, "b", "after")
    assert len(world.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 4
    payload = check(world, repo, "default")
    stale_at_notes(payload)
    assert payload["configuration"]["baseline"]["effective"] == landed, payload["configuration"]


def test_ac125_a_branch_that_edits_cites_and_reverts_stops_the_advance(world):
    """A branch forked after L retitles and rewrites `## 2. Errors`, cites `SPEC-1.2` in `NEW.md`, then reverts the
    edit: merged, it changes no judged path against its first parent, yet its commits do. The advance stops before the
    merge, and the line, written against `## 2. Faults`, is judged from there."""
    repo, _, c = cited(world)
    declare(world, repo, c)
    landed = world.commit_all(repo, "L: the identity baseline at C")
    world.git(repo, "checkout", "-q", "-b", "edit")
    write_lf(repo, SPEC, REWRITTEN)
    world.commit_all(repo, "## 2. retitled and rewritten")
    write_lf(repo, "NEW.md", "# New\n\nSee SPEC-1.2 for the faults.\n")
    world.commit_all(repo, "NEW.md cites SPEC-1.2")
    write_lf(repo, SPEC, SPEC_DOC)
    world.commit_all(repo, "the edit reverted")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of edit", "edit")
    payload = check(world, repo, "default")
    assert payload["configuration"]["baseline"]["effective"] == landed, payload["configuration"]
    assert located(payload) == [("E-CITE-IDENTITY", "NEW.md:3:5")], payload


def test_ac125_an_identity_baseline_is_verified_when_declared(world):
    repo, _, c = cited(world)
    assert check(world, repo, "default")["configuration"]["baseline"] is None
    write_lf(repo, SPEC, REWRITTEN)
    broken = world.commit_all(repo, "R: ## 2. retitled and rewritten")
    assert located(check(world, repo, "default")) == [("E-CITE-IDENTITY", NOTES_AT)]
    assert check(world, repo, "default")["baseline_candidate"] is None
    declare(world, repo, broken)
    assert "E-CITE-IDENTITY at NOTES.md:3:5" in refused(check(world, repo, "staged"))
    world.git(repo, "reset", "-q", "--hard", "HEAD")
    write_lf(repo, ".tessera/ignore.toml", f"""schema = 1

[[ignore]]
code = "E-CITE-IDENTITY"
path = "{NOTES}"
address = "SPEC-1.2"
count = 1
reason = "Read once."
""")
    ignored = world.commit_all(repo, "R': the E-CITE-IDENTITY ignored")
    judged = check(world, repo, "default")
    assert (judged["errors"], [item["code"] for item in judged["ignored"]], judged["baseline_candidate"]) == (
        [], ["E-CITE-IDENTITY"], None), judged
    declare(world, repo, ignored)
    assert "E-CITE-IDENTITY at NOTES.md:3:5" in refused(check(world, repo, "staged"))
    world.git(repo, "reset", "-q", "--hard", "HEAD")
    (repo / ".tessera/ignore.toml").unlink()
    write_lf(repo, NOTES, "# Notes\n\nNothing cited now.\n")
    clean = world.commit_all(repo, "the Citation removed")
    assert check(world, repo, "default")["baseline_candidate"] == clean
    world.git(repo, "checkout", "-q", "-b", "other")
    write_lf(repo, "src/x.py", "x = 2\n")
    elsewhere = world.commit_all(repo, "a commit of another branch")
    world.git(repo, "checkout", "-q", "main")
    declare(world, repo, elsewhere)
    assert "no first-parent commit of the default branch" in refused(check(world, repo, "staged"))
    world.git(repo, "reset", "-q", "--hard", "HEAD")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of other", "other")
    declare(world, repo, elsewhere)
    assert "no first-parent commit of the default branch" in refused(check(world, repo, "staged"))
    off_chain = check(world, repo, elsewhere)
    assert (off_chain["errors"], off_chain["baseline_candidate"]) == ([], None), \
        f"a commit of a merged branch, judged clean, is offered as the identity baseline: {off_chain}"
    declare(world, repo, clean)
    assert check(world, repo, "staged")["errors"] == []
    world.commit_all(repo, "L: the identity baseline")
    declare(world, repo, c)
    assert "does not descend from the current identity baseline" in refused(check(world, repo, "staged"))


def test_ac125_a_record_line_credited_to_the_identity_baseline_is_resolved_by_its_address_alone(world):
    repo, _, _ = cited(world, registries=REGISTRIES + '\n[citations]\nhistory = ["RECORD.md"]\n')
    write_lf(repo, "RECORD.md", "# Record\n\nSee SPEC-1.2 and SPEC-1.9.\n")
    write_lf(repo, "src/x.py", "x = 2\n")
    c = world.commit_all(repo, "C: a record citing SPEC-1.2, and SPEC-1.9, never a section")
    assert check(world, repo, "default")["baseline_candidate"] == c
    declare(world, repo, c)
    assert check(world, repo, "staged")["errors"] == []
    world.commit_all(repo, "L: the identity baseline at C")
    write_lf(repo, SPEC, REWRITTEN)
    world.commit_all(repo, "R: ## 2. retitled and rewritten")
    payload = check(world, repo, "default")
    assert located(payload) == [("E-CITE-IDENTITY", NOTES_AT)], payload
    records = {record["address"]: (record["resolves"], record["code"]) for record in payload["history"]}
    assert records == {"SPEC-1.2": (True, None), "SPEC-1.9": (False, "E-CITE-SECTION")}, payload["history"]


def bump_staged(world, between: tuple[str, str] | None = None, moved: bool = False) -> tuple[Path, str, str, str]:
    """`spec` adopted under schema 14; P moving the configuration to schema 8 with `NOTES.md` citing `SPEC-1.2`; P's
    child Q; L declaring the identity baseline at Q; with `between`, (path, text), one more commit writing it; then the
    bump back to schema 14 staged, declaring Q, or P when `moved`. The repository, P, Q and the default branch's tip."""
    repo = world.repo("repo")
    world.write_config(repo, REGISTRIES, remote="")
    write_lf(repo, SPEC, SPEC_DOC)
    world.commit_all(repo, "the spec under schema 14")
    adopt(world, repo, "docs/specs")
    write_lf(repo, CONFIG, SCHEMA_8_REGISTRIES)
    write_lf(repo, NOTES, CITING)
    p = world.commit_all(repo, "P: schema 8, NOTES.md cites SPEC-1.2")
    write_lf(repo, "src/x.py", "x = 1\n")
    q = world.commit_all(repo, "Q: P's child")
    write_lf(repo, CONFIG, SCHEMA_8_REGISTRIES + f'\n[identity]\nbaseline = "{q}"\n')
    tip = world.commit_all(repo, "L: the identity baseline at Q")
    if between is not None:
        write_lf(repo, *between)
        tip = world.commit_all(repo, f"{between[0]} changed after L")
    write_lf(repo, CONFIG, configured_for(REGISTRIES, "") + f'\n[identity]\nbaseline = "{p if moved else q}"\n')
    world.git(repo, "add", "-A")
    return repo, p, q, tip


def refused_bump(world, repo: Path, next_action: str) -> str:
    """The one `E-CHECK-BUMP` a bump gives, before C2, with `next_action` its `next:`; its message."""
    payload = check(world, repo, "staged")
    assert (payload["exit"], [error["code"] for error in payload["errors"]], payload["arms_run"]) == (
        1, ["E-CHECK-BUMP"], ["C1"]), payload
    assert payload["errors"][0]["next"] == next_action, payload
    return payload["errors"][0]["message"]


def test_ac125_an_identity_baseline_is_carried_over_a_bump(world):
    repo, _, q, landed = bump_staged(world)
    payload = check(world, repo, "staged")
    assert (payload["exit"], payload["errors"]) == (0, []), payload
    assert payload["configuration"]["baseline"] == {"declared": q, "effective": landed, "read_at": "staged"}, payload


def test_ac125_a_bump_after_a_commit_changing_no_judged_path_is_carried(world):
    repo, _, q, tip = bump_staged(world, (NOTES, "# Notes\n\nSee SPEC-1.2 for the errors, again.\n"))
    payload = check(world, repo, "staged")
    assert (payload["exit"], payload["errors"]) == (0, []), payload
    assert payload["configuration"]["baseline"] == {"declared": q, "effective": tip, "read_at": "staged"}, payload


def test_ac125_a_bump_the_identity_baseline_does_not_reach_is_e_check_bump(world):
    repo, _, _, tip = bump_staged(world, (SPEC, SPEC_DOC.replace("The intro.", "The intro, edited.")))
    # Its new words: the value quoted, and the build that can commit it named (AC-125, AC-draft-3b2d9d-1).
    assert "a commit since it changes a judged path" in refused_bump(
        world, repo, f'with a tessr that reads schema 8, set baseline = "{tip}" under [identity] and land it alone, '
                     "then stage the bump on it")


def test_ac125_a_bump_that_changes_the_identity_baseline_is_e_check_bump(world):
    # Its new words: the bump alone would pass, so it lands first (AC-125, AC-draft-3b2d9d-1).
    repo, *_ = bump_staged(world, moved=True)
    assert "also changes the identity baseline" in refused_bump(
        world, repo, "commit the schema bump alone, then the change to identity.baseline")


def merged_unread(world, before: str, at_c: str, appended: str = "") -> tuple[Path, str]:
    """`spec` adopted under schema 14; P moving the configuration to schema 8 with `NOTES.md` holding `before`; `b`
    forked at P with a file of its own; on the default branch `NOTES.md` rewritten to `at_c`, then C bumping the
    configuration back to schema 14, then L declaring C; then the merge of `b` keeping `b`'s `NOTES.md`, `appended`
    added to it. Every commit before C is of a schema this build does not read. The repository and C."""
    repo = world.repo("repo")
    world.write_config(repo, REGISTRIES, remote="")
    write_lf(repo, SPEC, SPEC_DOC)
    world.commit_all(repo, "the spec under schema 14")
    adopt(world, repo, "docs/specs")
    write_lf(repo, CONFIG, SCHEMA_8_REGISTRIES)
    write_lf(repo, NOTES, before)
    p = world.commit_all(repo, "P: schema 8, NOTES.md")
    world.git(repo, "branch", "b", p)
    write_lf(repo, NOTES, at_c)
    world.commit_all(repo, "NOTES.md rewritten on the default branch")
    world.write_config(repo, REGISTRIES, remote="")
    c = world.commit_all(repo, "C: the bump back to schema 14")
    declare(world, repo, c)
    world.commit_all(repo, "L: the identity baseline at C")
    world.git(repo, "checkout", "-q", "b")
    write_lf(repo, "OTHER.md", "# Other\n")
    world.commit_all(repo, "b: a file of its own")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    world.git(repo, "checkout", "b", "--", NOTES)
    write_lf(repo, NOTES, (repo / NOTES).read_text("utf-8") + appended)
    world.commit_all(repo, "the merge of b, keeping b's NOTES.md")
    return repo, c


def test_ac125_a_line_the_identity_baseline_holds_is_its_line_through_a_reordering_merge(world, tmp_path):
    """The default branch swaps two lines of `NOTES.md` before C; the merge keeps `b`'s order, so git passes the file
    to the branch and credits its lines to P, a boundary other than C. C's blob holds them: they are C's, never
    attributed again, and no line is `E-CITE-HISTORY`."""
    lines = "See SPEC-1.1 for the intro.\nSee SPEC-1.2 for the errors.\n"
    swapped = "See SPEC-1.2 for the errors.\nSee SPEC-1.1 for the intro.\n"
    repo, c = merged_unread(world, f"# Notes\n\n{lines}End.\n", f"# Notes\n\n{swapped}End.\n")
    credited = world.git(repo, "blame", "--porcelain", f"^{c}", "HEAD", "--", NOTES)
    assert c not in credited and "\nboundary\n" in credited, f"git credits the lines to a boundary other than C:\n{credited}"
    payload, blamed = blames(world, repo, tmp_path / "trace", "default")
    assert payload["errors"] == [], payload
    assert len([line for line in blamed if line.endswith(f" {NOTES}")]) == 1, "\n".join(blamed)


def test_ac125_two_lines_of_the_same_bytes_are_counted_once(world):
    """P's `NOTES.md` holds the line citing `SPEC-1.2` twice, C's once; the merge keeps `b`'s two and adds a line, so
    git credits the first to C and the second to P. C's one line is taken by the line git credits to C: the second
    was written at P, before the readable history, and is `E-CITE-HISTORY`."""
    twice = "# Notes\n\nSee SPEC-1.2 for the errors.\nBetween.\nSee SPEC-1.2 for the errors.\n"
    repo, c = merged_unread(world, twice, "# Notes\n\nSee SPEC-1.2 for the errors.\nBetween.\n", "Merged.\n")
    credited = world.git(repo, "blame", "-l", "-s", f"^{c}", "HEAD", "--", NOTES).splitlines()
    assert credited[2].startswith(f"^{c[:39]}") and not credited[4].startswith(f"^{c[:39]}"), "\n".join(credited)
    payload = check(world, repo, "default")
    assert located(payload) == [("E-CITE-HISTORY", "NOTES.md:5:5")], payload


def test_ac125_two_lines_git_credits_to_another_boundary_take_one_line_of_the_identity_baseline(world):
    """The merge keeps `b`'s `NOTES.md` as it is, so git credits both lines citing `SPEC-1.2` to P. C's blob holds one
    such line, taken by the first in file order; the second is `E-CITE-HISTORY`."""
    twice = "# Notes\n\nSee SPEC-1.2 for the errors.\nBetween.\nSee SPEC-1.2 for the errors.\n"
    repo, c = merged_unread(world, twice, "# Notes\n\nSee SPEC-1.2 for the errors.\nBetween.\n")
    assert c[:39] not in world.git(repo, "blame", "-l", "-s", f"^{c}", "HEAD", "--", NOTES)
    payload = check(world, repo, "default")
    assert located(payload) == [("E-CITE-HISTORY", "NOTES.md:5:5")], payload
