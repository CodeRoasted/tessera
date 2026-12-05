"""The working tree and the staged tree judge the same bytes alike (UG-7.1, DEC-26.2.17): when the index holds exactly
what the working tree holds, `tessr check` on the working tree gives the staged tree's findings, less those the unfinished
allowance leaves out of the working tree, and only those. The allowance is what UGD-7.1's arms table, UG-1.2's
cite-from and retired-name rows, UG-7.1's provisional row, UG-14's table and AC-161 and AC-162 state: C3
(`E-ENTRY-UNREGISTERED`, `E-NAME-UNREGISTERED`), C6 (`E-SHAPE-*`), `E-CITE-FROM`, `E-CITE-PROVISIONAL` and
`E-CITE-NAME-RETIRED` are refused in a staged tree and allowed in the working tree. Any other difference is a defect:
a finding the working tree misses lets an agent's `tessr check` pass on bytes the commit hook refuses.

Each fixture also states the codes of its staged findings, the unfinished ones among them, so no fixture holds nothing to
compare, and a change that widens or narrows the allowance fails here, beside the arm tests that state it."""

from __future__ import annotations

import re
from support.fixing import offered
from support.world import local_repo_with, write_lf

UNFINISHED = frozenset({"E-ENTRY-UNREGISTERED", "E-NAME-UNREGISTERED", "E-SHAPE-SECTION", "E-SHAPE-FIELD",
                      "E-SHAPE-LINES", "E-SHAPE-COUNT", "E-CITE-FROM", "E-CITE-PROVISIONAL", "E-CITE-NAME-RETIRED",
                      "E-MOVES-DRAFTING"})
"""The codes the working tree allows while it drafts, and the staged tree refuses (the criteria the module names)."""

REGISTRIES = """\
schema = 14

[project]
name = "wtstaged"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.rulings]
prefix = "VER"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2

[[registries.rulings.shape.fields]]
name = "Informs"
cites = ["adr", "rulings"]

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""

RULINGS = ("# Rulings\n\n"
           "## VER-1 — First\n\n**Informs:** DEC-1.\n\nThe first ruling.\n\n"
           "## VER-2 — Second\n\n**Informs:** VER-1.\n\nThe second ruling.\n")
BASE = {"docs/adr/DEC-1.md": "# DEC-1 — One\n\nThe first decision.\n",
        "docs/rulings.md": RULINGS,
        "docs/tasks.md": "# Tasks\n\n## JOB-1 — First\n\nDo it, as VER-1 says.\n"}


def ruling_two(body: str = "The second ruling.\n", informs: str | None = "VER-1.") -> dict[str, str]:
    """`docs/rulings.md` with VER-2's Informs value `informs` (no field when None) and its prose `body`."""
    field = "" if informs is None else f"**Informs:** {informs}\n\n"
    return {"docs/rulings.md": RULINGS.split("## VER-2")[0] + f"## VER-2 — Second\n\n{field}{body}"}


FIXTURES = {
    "clean edit": (ruling_two("The second ruling, after DEC-1.\n"), set()),
    "a row cites a temporary entry in its prose and its field": (
        ruling_two("The second ruling, after JOB-1.\n", "VER-1; JOB-1."), {"E-CITE-FROM", "E-SHAPE-FIELD"}),
    "a required field removed": (ruling_two(informs=None), {"E-SHAPE-FIELD"}),
    "an unregistered heading row": (
        {"docs/rulings.md": RULINGS + "\n## VER-7 — By hand\n\n**Informs:** DEC-1.\n\nWritten by hand.\n"},
        {"E-ENTRY-UNREGISTERED"}),
    "an unknown id": (ruling_two("The second ruling, after DEC-9.\n"), {"E-CITE-UNKNOWN"}),
    "a broken link and an anchor": (
        ruling_two("See [the plan](missing.md) and [one](adr/DEC-1.md#nowhere).\n"), {"E-LINK-TARGET", "E-LINK-ANCHOR"}),
    "a durable file cites a temporary entry": ({"README.md": "# Readme\n\nSee JOB-1.\n"}, {"E-CITE-FROM"}),
    "every kind at once": (
        {**ruling_two("After JOB-1 and DEC-9; see [the plan](missing.md).\n", "JOB-1."),
         "README.md": "# Readme\n\nSee JOB-1 and VER-9.\n"},
        {"E-CITE-FROM", "E-SHAPE-FIELD", "E-CITE-UNKNOWN", "E-LINK-TARGET"}),
}


JUDGED = {"the staged tree": "the <judged> tree", "the worktree tree": "the <judged> tree"}
"""The one place a finding names the tree it judges (`E-LINK-TARGET`'s `no tracked path of the <tree> tree`): the two
trees' findings are compared with that name written alike, every other byte as answered."""


def unnamed(value):
    if isinstance(value, str):
        for name, alike in JUDGED.items():
            value = value.replace(name, alike)
        return value
    if isinstance(value, dict):
        return {key: unnamed(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unnamed(item) for item in value]
    return value


def findings(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return unnamed(payload["errors"])


def listed(errors: list[dict]) -> str:
    return "\n".join(f"  {error['code']} {error['location']}: {error['message']}" for error in errors) or "  (none)"


def unfinished(result) -> list[dict]:
    """The unfinished findings of a `check --json` answer of the working tree (AC-350), absent when it holds none."""
    return unnamed(result.json().get("unfinished", []))


def verdict(world, repo) -> str:
    """The first line `tessr check` prints on the working tree: its verdict."""
    return world.tessr(repo, "check").out.splitlines()[0]


def judged_alike(world, repo, name: str, files: dict[str, str], codes: set[str]) -> str | None:
    """None when, for `files` written over `HEAD` and added, the working tree's findings are the staged tree's less the
    unfinished ones, the working tree's unfinished findings are exactly those, every byte alike (AC-350), its verdict is a
    bare `✓ 0 findings` only when the staged tree passes, and the staged tree's codes are `codes`; else what differs,
    with both listings."""
    world.git(repo, "reset", "-q", "--hard", "HEAD")
    world.git(repo, "clean", "-q", "-fd")
    for rel, text in files.items():
        write_lf(repo / rel, text)
    world.git(repo, "add", "-A")
    status = world.git(repo, "status", "--porcelain")
    assert status.strip() and all(line[1] == " " for line in status.splitlines()), \
        f"{name}: the index must hold exactly the working tree's changed bytes; git status:\n{status}"
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    worktree = world.tessr(repo, "check", "--json")
    refused, judged = findings(staged), findings(worktree)
    expected = [error for error in refused if error["code"] not in UNFINISHED]
    context = (f"staged (exit {staged.code}):\n{listed(refused)}\nworking tree (exit {worktree.code}):\n{listed(judged)}\n"
               f"expected in the working tree, the staged findings less the unfinished codes:\n{listed(expected)}")
    found = {error["code"] for error in refused}
    if found != codes:
        return f"{name}: the staged codes are {sorted(found)}, expected {sorted(codes)}\n{context}"
    if judged != expected:
        return f"{name}: the working tree judged these bytes otherwise than the staged tree\n{context}"
    allowed = unfinished(worktree)
    if allowed != [error for error in refused if error["code"] in UNFINISHED]:
        return f"{name}: the working tree's unfinished findings are not the staged tree's unfinished ones\n{context}\n" \
               f"unfinished in the working tree:\n{listed(allowed)}"
    if {(error["code"], error["location"]) for error in judged + allowed} != \
            {(error["code"], error["location"]) for error in refused}:
        return f"{name}: the working tree's findings and unfinished findings are not the staged tree's\n{context}"
    said = verdict(world, repo)
    if (said == "✓ 0 findings") != (staged.code == 0):
        return f"{name}: the working tree's verdict {said!r} and the staged tree's exit {staged.code} disagree\n{context}"
    if (staged.code == 0) != (refused == []) or (worktree.code == 0) != (judged == [] and allowed == []):
        return f"{name}: an exit code disagrees with its findings\n{context}"
    return None


def test_the_working_tree_gives_the_staged_findings_less_the_drafting_ones(world):
    repo = local_repo_with(world, BASE, registries=REGISTRIES, name="wtstaged")
    clean = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (clean.code, findings(clean)) == (0, []), f"the base commit must pass: {clean.out}"
    failures = [failure for name, (files, codes) in FIXTURES.items()
                if (failure := judged_alike(world, repo, name, files, codes)) is not None]
    assert not failures, f"{len(failures)} of {len(FIXTURES)} fixtures:\n\n" + "\n\n".join(failures)


RULINGS_DATED = """\
schema = 14

[project]
name = "unfinished"

[registries.rulings]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2

[[registries.rulings.shape.fields]]
name = "Date"

[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1
lifetime = "temporary"

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
DATED = {"docs/rulings.md": f"# Rulings\n\n## RUL-{1} — First\n\n**Date:** 2026-11-16\n\nThe first ruling.\n",
         "docs/tasks.md": "# Tasks\n\n## JOB-1 — One\n\nDo one.\n\n## JOB-2 — Two\n\nDo two.\n",
         "docs/adr/DEC-1.md": "# DEC-1 — One\n\nThe first decision.\n"}
UNDATED_RULING = "\n## RUL-2 — Second\n\nAfter JOB-1 and JOB-2.\n"


def unfinished_repo(world, name: str):
    """AC-350's fixture: a durable File registry `rulings` whose shape requires `Date`, a temporary one `tasks`, and a
    working tree adding the ruling RUL-2, granted, that cites JOB-1 and JOB-2 and holds no `Date`, the index equal to
    the working tree."""
    repo = local_repo_with(world, DATED, registries=RULINGS_DATED, name=name, adopt=("docs/rulings.md", "docs/tasks.md",
                                                                                     "docs/adr"))
    minted = world.tessr(repo, "mint", "rulings", "Second")
    assert minted.code == 0, minted.err
    write_lf(repo / "docs/rulings.md", DATED["docs/rulings.md"] + UNDATED_RULING)
    world.git(repo, "add", "-A")
    return repo


def notices(err: str) -> list[tuple[str, str]]:
    """Each unfinished notice of standard error, its first line and the `next:` line below it."""
    lines = err.splitlines()
    return [(line, lines[at + 1]) for at, line in enumerate(lines) if line.startswith("tessr: notice[unfinished]: ")]


def test_ac350_the_working_tree_prints_each_drafting_finding_a_commit_refuses(world):
    repo = unfinished_repo(world, "unfinished")
    worktree = world.tessr(repo, "check")
    assert worktree.code == 1, worktree.err
    assert worktree.out.splitlines()[0] == "3 unfinished findings in 1 file, which a commit refuses", worktree.out
    printed = notices(worktree.err)
    assert sorted(line.split(": ")[2] for line, _ in printed) == ["E-CITE-FROM", "E-CITE-FROM", "E-SHAPE-FIELD"], \
        worktree.err
    assert all(after.startswith("  next: ") for _, after in printed), worktree.err
    assert all(re.search(r"; expected .+, found .+\.$", line) for line, _ in printed), \
        f"an unfinished notice is its error's line, full stop included (ADR-26.2.24.5):\n{worktree.err}"

    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 1, staged.err
    refused = [(line, lines_next) for line, lines_next in zip(staged.err.splitlines(), staged.err.splitlines()[1:])
               if line.startswith("tessr: error[")]
    assert sorted(refused) == sorted(
        (line.replace(f"notice[unfinished]: {line.split(': ')[2]}: ", f"error[{line.split(': ')[2]}]: ", 1), after)
        for line, after in printed), f"staged:\n{staged.err}\nworking tree:\n{worktree.err}"


def test_ac350_an_untracked_candidate_judged_too_joins_the_clause(world):
    repo = unfinished_repo(world, "untracked")
    minted = world.tessr(repo, "mint", "adr", "Two")
    assert minted.code == 0, minted.err
    worktree = world.tessr(repo, "check")
    assert worktree.out.splitlines()[0] == \
        "3 unfinished findings in 1 file, which a commit refuses (1 untracked file checked)", worktree.out


def test_ac350_a_bare_verdict_means_a_commit_of_those_bytes_passes(world):
    repo = unfinished_repo(world, "bare")
    write_lf(repo / "docs/rulings.md", DATED["docs/rulings.md"] + "\n## RUL-2 — Second\n\n**Date:** 2026-11-16\n\n"
             "After DEC-1.\n")
    world.git(repo, "add", "-A")
    assert verdict(world, repo) == "✓ 0 findings"
    assert world.tessr(repo, "check", "--tree", "staged").code == 0


NOTES_CITED_FROM_NOTES = """\
schema = 14

[project]
name = "behind"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
cited_from = ["notes"]

[registries.rulings]
prefix = "RUL"
title = "Rulings"
counter_start = 1

[registries.rulings.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rulings.rows]
on = "heading"
level = 2
"""
CITING_RULINGS = f"# Rulings\n\n## RUL-{1} — First\n\nAs NOTE-1.old says.\n"
CITATION = "docs/rulings.md:5:4"
"""Where the ruling's Citation of `NOTE-1.old` stands: line 5, its first character the fourth."""


def retitled_repo(world):
    """AC-350's fixture of a rewrite behind a cite-from finding: a directory registry `notes` cited only from notes, a
    ruling line citing `NOTE-1.old`, committed while `NOTE-1` held `## Old`, then a commit retitling that heading
    `## New`; the index equal to the working tree."""
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n\n## Old\n\nThe text.\n",
                                   "docs/rulings.md": CITING_RULINGS},
                           registries=NOTES_CITED_FROM_NOTES, name="behind", adopt=("docs/notes", "docs/rulings.md"))
    write_lf(repo / "docs/notes/NOTE-1.md", "# NOTE-1 — One\n\n## New\n\nThe text.\n")
    world.commit_all(repo, "retitle the cited heading")
    return repo


def at_citation(errors: list[dict]) -> list[str]:
    """The codes of the findings located at the ruling's Citation."""
    return [error["code"] for error in errors if error["location"] == CITATION]


def test_ac350_tessr_fix_rewrites_a_stale_address_whose_one_verdict_is_e_cite_from(world):
    """ADR-8.2's rewrite behind a cite-from finding: the Citation's one verdict is `E-CITE-FROM`, an unfinished notice in
    the working tree and refused when staged, never `E-CITE-STALE` beside it; `tessr fix` plans and writes the
    identity judge's one rewrite, `NOTE-1.old` to `NOTE-1.new`, all the same, and `E-CITE-FROM` stays its verdict."""
    repo = retitled_repo(world)

    worktree = world.tessr(repo, "check", "--json").json()
    assert (at_citation(worktree["errors"]), at_citation(worktree.get("unfinished", []))) == ([], ["E-CITE-FROM"]), \
        worktree
    staged = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert at_citation(staged["errors"]) == ["E-CITE-FROM"], staged

    planned = world.tessr(repo, "fix", "--plan", "--json").json()
    (finding,) = [item for item in offered(world, repo, "unfinished") if item["location"] == CITATION]
    assert (finding["code"], finding["rewrites"]) == (
        "E-CITE-FROM", [{"path": "docs/rulings.md", "line": 5, "column": 4, "old": "NOTE-1.old", "new": "NOTE-1.new"}]), \
        finding
    assert not {"errors", "ignored", "unfinished", "debt"} & set(planned), \
        f"fix --plan --json lists no finding, the unfinished one its worktree holds included: {sorted(planned)}"
    plan = planned["fix_plan"]
    assert (plan["planned"], plan["not_planned"]) == (1, 0), plan
    assert "-As NOTE-1.old says.\n+As NOTE-1.new says.\n" in plan["diff"], plan["diff"]
    text = world.tessr(repo, "fix", "--plan")
    assert text.code == 0 and "fix: 1 planned, 0 not planned" in text.out.splitlines(), text.out + text.err

    fixed = world.tessr(repo, "fix")
    assert (fixed.code, fixed.out.splitlines()) == (
        0, ["wrote docs/rulings.md (not committed)", "fixed: 1 rewritten, 0 left", "next: git add docs/rulings.md"]), \
        fixed.out + fixed.err
    assert (repo / "docs/rulings.md").read_text("utf-8") == CITING_RULINGS.replace("NOTE-1.old", "NOTE-1.new")

    world.git(repo, "add", "-A")
    after = world.tessr(repo, "check", "--json").json()
    assert (at_citation(after["errors"]), at_citation(after.get("unfinished", []))) == ([], ["E-CITE-FROM"]), after
    staged = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert at_citation(staged["errors"]) == ["E-CITE-FROM"], staged
    again = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    assert (again["planned"], again["diff"]) == (0, ""), again


def test_ac350_no_rewrite_rides_behind_a_cite_from_finding_whose_address_holds(world):
    """The rewrite behind `E-CITE-FROM` is the identity judge's alone: a Citation outside its policy whose Address
    still names its section carries no rewrite, and `tessr fix` plans nothing for it."""
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n\n## Old\n\nThe text.\n",
                                   "docs/rulings.md": CITING_RULINGS},
                           registries=NOTES_CITED_FROM_NOTES, name="held", adopt=("docs/notes", "docs/rulings.md"))
    planned = world.tessr(repo, "fix", "--plan", "--json").json()
    (finding,) = [item for item in offered(world, repo, "unfinished") if item["location"] == CITATION]
    assert (finding["code"], finding["rewrites"]) == ("E-CITE-FROM", []), finding
    assert (planned["fix_plan"]["planned"], planned["fix_plan"]["diff"]) == (0, ""), planned["fix_plan"]


IGNORING_THE_OLD_TOKEN = """schema = 1

[[ignore]]
code = "E-CITE-FROM"
path = "docs/rulings.md"
address = "NOTE-1.old"
count = 1
reason = "the ruling quotes the note on purpose"
"""


def test_ac350_an_ignore_entry_accepts_the_cite_from_verdict_not_the_citation(world):
    """With an ignore entry, on the default branch, accepting the `E-CITE-FROM` at `NOTE-1.old`: the Citation is judged
    by the verdict after it, `E-CITE-STALE` with `next: tessr fix`, in the working tree and the staged tree alike;
    `tessr fix` rewrites the Citation and never the ignore list, after which the entry is `E-IGNORE-STALE` and
    `NOTE-1.new`'s own `E-CITE-FROM` is reported."""
    repo = retitled_repo(world)
    write_lf(repo / ".tessera/ignore.toml", IGNORING_THE_OLD_TOKEN)
    world.commit_all(repo, "accept the ruling's citation")
    listed = (repo / ".tessera/ignore.toml").read_bytes()

    for tree in ((), ("--tree", "staged")):
        judged = world.tessr(repo, "check", *tree, "--json").json()
        shown = [(error["code"], error["next"]) for error in judged["errors"] if error["location"] == CITATION]
        assert shown == [("E-CITE-STALE", "tessr fix")], (tree, judged)
        assert at_citation(judged.get("unfinished", [])) == [], (tree, judged)
        assert [item["code"] for item in judged["ignored"]] == ["E-CITE-FROM"], (tree, judged)

    fixed = world.tessr(repo, "fix")
    assert fixed.code == 0, fixed.out + fixed.err
    assert (repo / "docs/rulings.md").read_text("utf-8") == CITING_RULINGS.replace("NOTE-1.old", "NOTE-1.new")
    assert (repo / ".tessera/ignore.toml").read_bytes() == listed, "tessr fix never writes the ignore list"

    world.git(repo, "add", "-A")
    after = world.tessr(repo, "check", "--json").json()
    assert [error["code"] for error in after["errors"]] == ["E-IGNORE-STALE"], after
    assert at_citation(after.get("unfinished", [])) == ["E-CITE-FROM"], after
    staged = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert sorted(error["code"] for error in staged["errors"]) == ["E-CITE-FROM", "E-IGNORE-STALE"], staged


def test_ac350_the_verdict_after_an_accepted_one_is_judged_by_the_list_too(world):
    """An entry accepting the `E-CITE-STALE` behind the accepted `E-CITE-FROM` accepts it in its turn: no finding is
    left at the Citation, both are listed ignored, and neither entry is `E-IGNORE-STALE`."""
    repo = retitled_repo(world)
    write_lf(repo / ".tessera/ignore.toml", IGNORING_THE_OLD_TOKEN + IGNORING_THE_OLD_TOKEN.split("\n", 2)[2].replace(
        'code = "E-CITE-FROM"', 'code = "E-CITE-STALE"'))
    world.commit_all(repo, "accept both verdicts")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json").json()
    assert judged["errors"] == [], judged
    assert [item["code"] for item in judged["ignored"]] == ["E-CITE-FROM", "E-CITE-STALE"], judged
