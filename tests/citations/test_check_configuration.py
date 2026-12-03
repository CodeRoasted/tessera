"""AC-141: every verb that plans or judges names the configuration it really read; AC-170: renumber and confirm
judge with check's configuration selection (UGD-7.1, ADR-8.2)."""

from __future__ import annotations

from pathlib import Path

from support.check import stamp_block
from support.names import names_fixture
from support.world import configured, write_lf

REGISTRIES = """\
schema = 14

[project]
name = "lines"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
OLD = """
[registries.old]
prefix = "OLD"
title = "Old"
counter_start = 1

[registries.old.storage]
kind = "directory"
path = "docs/old"
"""
NOTE_1 = "# NOTE-1 — First\n\n## Old {#old}\n\nThe old body.\n"
NOTE_1_RENAMED = "# NOTE-1 — First\n\n## New {#old}\n\nA rewritten body, saying something else.\n"
OLD_BODY = "4f4e639905fd8c6b2a0f5dd4cd0d78f0aaf407dc"
"""The body hash of NOTE-1's section `old` before the change (`\nThe old body.\n`, ADR-6.2): the `<body>` field of the
lines `confirm` and `renumber` write for it."""
NOTE_2 = "# NOTE-2 — Second\n\n## Gamma\n\nBody.\n"
PLAN = "# Plan\n\nSee NOTE-1.old for the rule.\nSee NOTE-2.gamma too.\n"
DETECT = "configuration: working tree (detect proposes against it)"


def lines_fixture(world, name: str = "lines") -> tuple[Path, str]:
    """A local-mode repository whose default branch's commit C declares `notes` (NOTE-1 and NOTE-2; docs/plan.md
    cites NOTE-1's section `old`, since retitled in place with a changed body, refused E-CITE-IDENTITY, and NOTE-2's
    `gamma`, since renamed `delta` with its body unchanged, E-CITE-STALE) and whose withdrawn registry `old` granted
    OLD-1, retired; returns the repository and C."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES + OLD, remote="")
    files = {"docs/notes/NOTE-1.md": NOTE_1, "docs/notes/NOTE-2.md": NOTE_2, "docs/plan.md": PLAN,
             "docs/old/OLD-1.md": "# OLD-1 — Gone\n"}
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "notes and old")
    converged = world.tessr(repo, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    retired = world.tessr(repo, "retire", "--now", "OLD-1", "--force", "--reason", "withdrawn", "--json")
    assert retired.code == 0, retired.out + retired.err
    world.write_config(repo, REGISTRIES, remote="")
    (repo / "docs/old/OLD-1.md").unlink()
    write_lf(repo / "docs/notes/NOTE-1.md", NOTE_1_RENAMED)
    write_lf(repo / "docs/notes/NOTE-2.md", NOTE_2.replace("## Gamma", "## Delta"))
    commit = world.commit_all(repo, "withdraw old; rename NOTE-1.old in place; rename NOTE-2.gamma")
    assert world.tessr(repo, "setup", "converge").code == 0
    return repo, commit


DEFAULT_VERBS = (("status",), ("adopt", "docs/notes", "--plan"), ("setup", "converge", "--plan"),
                 ("ledger", "reset", "notes", "--plan"), ("ledger", "purge", "old", "--plan"))
JUDGED_VERBS = (("resolve", "NOTE-1"), ("brief", "NOTE-1"), ("fix", "renumber", "--plan", "NOTE-1.old=NOTE-1"),
                ("fix", "confirm", "NOTE-1.old", "--plan"))
MIGRATE = ("registry", "migrate", "notes", "--plan")
OUTCOME_LISTS = "; outcome lists: worktree (only the lists differ from the default branch)"
"""The clause of `check`'s and `brief`'s line on an outcome-only change (AC-141): they read the tree's own lists."""
MOVE = ("registry", "move", "notes", "--path", "docs/moved", "--plan")


def line_and_json(world, repo: Path, argv: tuple[str, ...]) -> tuple[list[str], dict]:
    """The text output's lines and the `--json` response of one successful call; `check`, `brief` and `resolve`
    print their `configuration:` line under `--verbose` (AC-319)."""
    verbose = ("--verbose",) if argv[0] in ("check", "brief", "resolve") else ()
    text, data = world.tessr(repo, *argv, *verbose), world.tessr(repo, *argv, "--json")
    assert (text.code, data.code) == (0, 0), f"tessr {' '.join(argv)}: {text.out}{text.err}{data.out}"
    return text.out.splitlines(), data.json()


def fixed_plan(world, repo: Path) -> tuple[list[str], dict]:
    """`tessr fix --plan`'s text lines and its `--json`, its configuration less its `baseline`, null on these fixtures
    (UGD-7.1): the plan judges as `check --tree worktree` does, and exits with its code."""
    text, data = world.tessr(repo, "fix", "--plan"), world.tessr(repo, "fix", "--plan", "--json")
    payload = data.json()
    configuration = dict(payload["configuration"])
    assert configuration.pop("baseline") is None, configuration
    return text.out.splitlines(), {**payload, "configuration": configuration}


def expect(world, repo: Path, argv: tuple[str, ...], line: str, configuration: dict) -> None:
    lines, payload = line_and_json(world, repo, argv)
    assert line in lines, f"tessr {' '.join(argv)}: no line {line!r} in:\n" + "\n".join(lines)
    assert payload.get("configuration") == configuration, (argv, payload.get("configuration"))


def check_stamp(world, repo: Path, *argv: str) -> tuple[str | None, dict]:
    """The configuration line of `check`'s stamp block (UG-7.1) and its `--json` configuration, less its `baseline`,
    which is null on these fixtures: they declare no identity baseline (UGD-7.1)."""
    text, data = world.tessr(repo, "check", "--verbose", *argv), world.tessr(repo, "check", *argv, "--json")
    configuration = dict(data.json()["configuration"])
    assert configuration.pop("baseline") is None, configuration
    return stamp_block(text.out).configuration, configuration


def test_ac141_every_verb_names_the_configuration_it_read(world):
    """The working tree equal to C's `.tessera/`, then changing only `citations.exclude`, no declaration: every verb
    prints the default form, the second time with the differs clause, `check`'s and `brief`'s then with the
    outcome-lists clause. Then changing only the title of `notes`, a
    declaration: the planners print the default form with the differs clause, the judges `worktree (edits notes)`,
    `confirm --plan` among them, since it writes its line into the tree's moves file (UGD-7.1). Then changing only
    `notes`'s storage, a relocation."""
    repo, commit = lines_fixture(world)
    c12 = commit[:12]
    default = f"configuration: default branch at {c12}"
    registries = (repo / ".tessera/registries.toml").read_text("utf-8")
    scenarios = [
        ("equal", registries, []),
        ("exclude", registries + '\n[citations]\nexclude = ["drafts/**"]\n', [".tessera/registries.toml"]),
    ]
    for scenario, registries_text, differs in scenarios:
        write_lf(repo / ".tessera/registries.toml", registries_text)
        clause = (f"; your working tree's {differs[0]} differs, and takes effect once it lands on main" if differs
                  else "")
        form = {"source": "default", "commit": commit, "branch": "main", "worktree_differs": differs}
        lists = OUTCOME_LISTS if differs else ""
        for argv in DEFAULT_VERBS + JUDGED_VERBS:
            expect(world, repo, argv, default + clause + (lists if argv[0] == "brief" else ""), form)
        line, configuration = check_stamp(world, repo)
        assert line == default + clause + lists, (scenario, line)
        assert configuration == form, (scenario, configuration)
        expect(world, repo, MIGRATE, f"{default}, target working tree{clause}", {**form, "target": "worktree"})
        if not differs:
            expect(world, repo, MOVE, f"{default}, notes as the working tree declares it",
                   {**form, "registry_from": "worktree"})
        for argv in (("setup", "detect", "--plan"), ("setup", "detect")):
            expect(world, repo, argv, f"{DETECT}; declared set from default branch at {c12}",
                   {"source": "worktree", "declared_from": commit})
            write_lf(repo / ".tessera/registries.toml", registries_text)

    retitled = registries.replace('title = "Notes"', 'title = "Notes, retitled"')
    assert retitled != registries, registries
    write_lf(repo / ".tessera/registries.toml", retitled)
    clause = "; your working tree's .tessera/registries.toml differs, and takes effect once it lands on main"
    form = {"source": "default", "commit": commit, "branch": "main", "worktree_differs": [".tessera/registries.toml"]}
    for argv in (("status",), ("adopt", "docs/notes", "--plan"), ("setup", "converge", "--plan"),
                 ("ledger", "reset", "notes", "--plan"), ("ledger", "purge", "old", "--plan")):
        expect(world, repo, argv, default + clause, form)
    expect(world, repo, MIGRATE, f"{default}, target working tree{clause}", {**form, "target": "worktree"})
    edits = {"source": "tree", "tree": "worktree", "declares": [], "redeclares": [], "edits": ["notes"], "removes": []}
    for argv in JUDGED_VERBS:
        expect(world, repo, argv, "configuration: worktree (edits notes)", edits)
    line, configuration = check_stamp(world, repo)
    assert line == "configuration: worktree (edits notes)" and configuration == edits, line

    relocated = registries.replace('path = "docs/notes"\n', 'path = "docs/notes"\nfile_name = "NOTE-{n}.md"\n')
    assert relocated != registries, registries
    write_lf(repo / ".tessera/registries.toml", relocated)
    clause = "; your working tree's .tessera/registries.toml differs, and takes effect once it lands on main"
    form = {"source": "default", "commit": commit, "branch": "main", "worktree_differs": [".tessera/registries.toml"]}
    for argv in (("status",), ("setup", "converge", "--plan")):
        expect(world, repo, argv, default + clause, form)
    waiting = world.tessr(repo, "adopt", "docs/notes", "--plan")
    assert (waiting.code, waiting.err.split("]")[0]) == (1, "tessr: error[E-ADOPT-CONFIG"), \
        f"an adoption waits for the storage change in flight (ADR-26.2.21): {waiting.err}"
    tree_form = {"source": "tree", "tree": "worktree", "relocates": ["notes"]}
    for argv in JUDGED_VERBS:
        expect(world, repo, argv, "configuration: worktree (relocates notes)", tree_form)
    line, configuration = check_stamp(world, repo)
    assert line == "configuration: worktree (relocates notes)" and configuration == tree_form, line
    line, configuration = check_stamp(world, repo, "--tree", "default")
    assert line == default + clause and configuration == form, line
    expect(world, repo, ("resolve", "NOTE-1", "--tree", "default"), default + clause, form)


IGNORED = """schema = 1

[[ignore]]
code = "E-CITE-STALE"
path = "docs/plan.md"
address = "NOTE-2.gamma"
count = 1
reason = "{reason}"
"""
LIST_ONLY = "; ignore list: worktree (only the list differs from the default branch)"


def test_ac141_check_alone_names_a_changed_ignore_list_and_no_verb_names_the_moves_file(world):
    """The default branch's commit C holding a valid `.tessera/ignore.toml`: the working tree changing it and
    `citations.exclude` makes `check`'s line name both files in byte order, and `brief`'s, `resolve`'s and `status`'s
    the configuration file alone, `brief` and `resolve` reading no ignore list; changing it alone makes `check`'s line
    name it, then its list-only clause (UG-7.3), and every other line carry no clause; a `.tessera/moves` the working
    tree adds, read from the Judged tree only, is named by no line."""
    repo, _ = lines_fixture(world)
    write_lf(repo / ".tessera/ignore.toml", IGNORED.format(reason="A rename kept for now."))
    commit = world.commit_all(repo, "ignore the stale citation")
    default = f"configuration: default branch at {commit[:12]}"
    registries = (repo / ".tessera/registries.toml").read_text("utf-8")
    write_lf(repo / ".tessera/ignore.toml", IGNORED.format(reason="A rename kept until the plan is rewritten."))
    write_lf(repo / ".tessera/registries.toml", registries + '\n[citations]\nexclude = ["drafts/**"]\n')
    both = [".tessera/ignore.toml", ".tessera/registries.toml"]
    line, configuration = check_stamp(world, repo)
    assert line == (f"{default}; your working tree's .tessera/registries.toml differs, and takes effect once it lands "
                    "on main; your working tree differs (.tessera/ignore.toml)"), line
    assert configuration == {"source": "default", "commit": commit, "branch": "main", "worktree_differs": both}, configuration
    alone = {"source": "default", "commit": commit, "branch": "main", "worktree_differs": [".tessera/registries.toml"]}
    for argv in (("brief", "NOTE-1"), ("resolve", "NOTE-1"), ("status",)):
        expect(world, repo, argv, f"{default}; your working tree's .tessera/registries.toml differs, and takes effect "
               "once it lands on main", alone)

    write_lf(repo / ".tessera/registries.toml", registries)
    line, configuration = check_stamp(world, repo)
    assert line == f"{default}; your working tree differs (.tessera/ignore.toml){LIST_ONLY}", line
    assert configuration["worktree_differs"] == [".tessera/ignore.toml"], configuration
    clean = {"source": "default", "commit": commit, "branch": "main", "worktree_differs": []}
    for argv in (("brief", "NOTE-1"), ("resolve", "NOTE-1"), ("status",)):
        expect(world, repo, argv, default, clean)

    for scratch, read in (("scratch.txt", False), ("docs/notes/NOTE-9.md", True)):
        alone = world.tessr(repo, "check", "--json").json()
        write_lf(repo / scratch, "# NOTE-9 — Scratch\n")
        beside = world.tessr(repo, "check", "--json").json()
        (repo / scratch).unlink()
        changed = (beside["coordinate"] != alone["coordinate"], beside["ignore_list"] != alone["ignore_list"])
        assert alone["ignore_list"] == "tree" and changed == (read, read), (
            f"an untracked {scratch} changed (stamp, ignore_list) {changed}: {alone['coordinate']} "
            f"{alone['ignore_list']} -> {beside['coordinate']} {beside['ignore_list']}")

    world.git(repo, "checkout", "--", ".tessera/ignore.toml")
    write_lf(repo / ".tessera/moves", "# moves\n")
    line, configuration = check_stamp(world, repo)
    assert line == default and configuration == clean, line
    for argv in (("brief", "NOTE-1"), ("resolve", "NOTE-1"), ("status",)):
        expect(world, repo, argv, default, clean)


def test_ac141_a_name_act_s_line_names_no_ignore_list(world):
    """`mint global "Gate" --plan` and `retire --name "Ledger" --by "Allocation ledger" --plan`, the working tree
    changing only `.tessera/ignore.toml`: their previews list citations, never findings, and read no ignore list, so
    their line carries no clause (UGD-7.1)."""
    repo = names_fixture(world)
    write_lf(repo / ".tessera/ignore.toml", "schema = 1\n")
    commit = world.commit_all(repo, "an empty ignore list")
    write_lf(repo / ".tessera/ignore.toml", "schema = 1\n# a working-tree edit\n")
    line = f"configuration: default branch at {commit[:12]}"
    for argv in (("mint", "global", "Gate", "--plan"), ("retire", "--name", "Ledger", "--by", "Allocation ledger", "--plan")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"tessr {' '.join(argv)}: {result.out}{result.err}"
        assert line in result.out.splitlines(), f"tessr {' '.join(argv)}: no line {line!r} in:\n{result.out}"


def test_ac141_a_refusal_carries_no_configuration(world):
    repo, _ = lines_fixture(world)
    for argv in (("resolve", "NOTE-9"), ("adopt", "docs/nowhere", "--plan"), ("reset", "nope", "--plan")):
        text, data = world.tessr(repo, *argv), world.tessr(repo, *argv, "--json")
        assert text.code != 0 and data.code != 0, (argv, text.out)
        assert "configuration" not in text.out + text.err and "configuration" not in data.json(), (argv, data.out)


def test_ac170_renumber_and_confirm_judge_with_checks_configuration(world):
    """AC-170 (UGD-7.1): while the working tree relocates `notes`, `renumber` judges with that relocation, as
    `check --tree worktree` does, with a pair too, writing its line to the moves file and no Ledger, and `confirm
    --plan` judges with it too, printing the line it would append and writing nothing; with `.tessera/` equal to the
    default branch's, both judge with the default branch's configuration, and `confirm` appends its line."""
    repo, commit = lines_fixture(world)
    moved = world.tessr(repo, "registry", "move", "notes", "--path", "docs/moved")
    assert moved.code == 0, moved.out + moved.err
    judged = world.tessr(repo, "check", "--tree", "worktree", "--json")
    stale = sorted(error["location"] for error in judged.json()["errors"] if error["code"] == "E-CITE-STALE")
    assert stale == ["docs/plan.md:4:5"], judged.out
    tree_form = {"source": "tree", "tree": "worktree", "relocates": ["notes"]}
    lines, plan = fixed_plan(world, repo)
    assert "configuration: worktree (relocates notes)" in lines, lines
    assert plan["configuration"] == tree_form, plan["configuration"]
    proposed = sorted(item["location"] for item in plan["fix_plan"]["rewrites"] if len(item["rewrites"]) == 1)
    assert proposed == stale, (proposed, stale)
    refs = world.git(repo, "for-each-ref", "refs/tessera")
    confirm_line = f"confirm\tNOTE-1.old\tOld\tNew\t{OLD_BODY}"
    lines, confirming = line_and_json(world, repo, ("fix", "confirm", "NOTE-1.old", "--plan"))
    assert f"would append to .tessera/moves: {confirm_line}" in lines and "configuration: worktree (relocates notes)" in lines, lines
    assert (confirming["lines"], confirming["configuration"]) == ([confirm_line], tree_form), confirming
    assert not (repo / ".tessera/moves").exists(), "confirm --plan wrote the moves file"
    planned = world.tessr(repo, "fix", "renumber", "--plan", "NOTE-1.old=NOTE-1", "--json")
    assert planned.code == 0 and planned.json()["configuration"] == tree_form, planned.out
    applied = world.tessr(repo, "fix", "renumber", "NOTE-1.old=NOTE-1", "--json")
    assert applied.code == 0, applied.out
    assert (repo / ".tessera/moves").read_bytes() == f"section\tNOTE-1.old\tOld\tNOTE-1\t\t{OLD_BODY}\n".encode(), \
        "the apply wrote another line than its move"
    assert world.git(repo, "for-each-ref", "refs/tessera") == refs, "renumber with a pair moved a ledger ref"
    (repo / ".tessera/moves").unlink()
    (repo / ".tessera/.gitattributes").unlink()

    world.git(repo, "reset", "-q", "--hard")
    lines, plan = fixed_plan(world, repo)
    default = {"source": "default", "commit": commit, "branch": "main", "worktree_differs": []}
    assert f"configuration: default branch at {commit[:12]}" in lines and plan["configuration"] == default, lines
    confirmed = world.tessr(repo, "fix", "confirm", "NOTE-1.old", "--json")
    assert confirmed.code == 0, confirmed.out
    assert (repo / ".tessera/moves").read_text("utf-8") == confirm_line + "\n", "confirm appends its one line"
    assert world.git(repo, "for-each-ref", "refs/tessera") == refs, "confirm moved a ledger ref"


def test_ac141_the_clause_names_the_default_branch_the_configuration_was_read_on(world):
    """ADR-32.2.11: `takes effect once it lands on <default branch>` names the branch the Desired state was read from, carried as the
    default form's `branch`, here a Local mode's `trunk`, in the configuration line and in the stamp."""
    repo = world.repo("trunk")
    world.git(repo, "checkout", "-q", "-b", "trunk")
    text = configured(REGISTRIES, "").replace('default_branch = "main"', 'default_branch = "trunk"', 1)
    assert 'default_branch = "trunk"' in text, text
    world.write_config(repo, text, remote=None)
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/notes/NOTE-1.md", NOTE_1)
    commit = world.commit_all(repo, "notes on trunk")
    assert world.tessr(repo, "setup", "converge").code == 0
    write_lf(repo / ".tessera/registries.toml", text + '\n[citations]\nexclude = ["drafts/**"]\n')
    expect(world, repo, ("status",), f"configuration: default branch at {commit[:12]}; your working tree's "
           ".tessera/registries.toml differs, and takes effect once it lands on trunk",
           {"source": "default", "commit": commit, "branch": "trunk", "worktree_differs": [".tessera/registries.toml"]})
    stamped = world.tessr(repo, "check").out.splitlines()[-1]
    assert f" · default branch {commit[:12]} (your working tree differs, and takes effect once it lands on trunk) · " \
        in stamped, stamped


def test_ac141_validate_and_a_sync_that_fetched_nothing_name_a_configuration_in_flight_and_only_then(world):
    """ADR-32.2.11: the two verbs that print no configuration line of their own say, once the working tree's file
    differs, that the edit takes effect once it lands; with it equal, they print their own line alone."""
    repo, commit = lines_fixture(world, "in-flight")
    plan = world.tessr(repo, "sync", "--plan")
    for before in (world.tessr(repo, "setup", "validate"), plan):
        assert before.code == 0, before.out + before.err
        assert not any(line.startswith("configuration: ") for line in before.out.splitlines()), before.out
    worktree = world.tessr(repo, "setup", "validate", "--worktree")
    text = (repo / ".tessera/registries.toml").read_text("utf-8")
    write_lf(repo / ".tessera/registries.toml", text.replace('path = "docs/notes"\n',
                                                             'path = "docs/notes"\nfile_name = "{PREFIX}-{n:03}.md"\n'))
    line = (f"configuration: default branch at {commit[:12]}; your working tree's .tessera/registries.toml differs, and "
            "takes effect once it lands on main")
    validated = world.tessr(repo, "setup", "validate")
    assert (validated.code, validated.out.splitlines()) == (0, ["valid (default)", line]), validated.out
    assert world.tessr(repo, "setup", "validate", "--json").json()["configuration"] == {
        "source": "default", "commit": commit, "branch": "main", "worktree_differs": [".tessera/registries.toml"]}
    synced = world.tessr(repo, "sync", "--plan")
    assert (synced.code, synced.out.splitlines()) == (0, [line, *plan.out.splitlines()]), synced.out
    again = world.tessr(repo, "setup", "validate", "--worktree")
    assert (again.out, worktree.out) == ("valid (worktree)\n", "valid (worktree)\n"), again.out + worktree.out
