"""AC-draft-9c0c28-1, the repair (ADR-8.2): a tree that repairs the configuration the Default branch holds refused
takes no leniency from itself. Every key that loosens judging is read from the last valid configuration, each row of
the criterion's table a repair staged in one repository (`support.keyclasses`); what that configuration holds no value
for is the tree's; and what only tightens is still the tree's.

The planted tree holds every row's defect at once, so the finding a row's change would take away is looked for among all
of them, and a change that took another row's finding fails too."""

from __future__ import annotations

import pytest

from support.keyclasses import (CITES, LANDED, OWED, OWING, PLANTED, ROWS, TITLE, UNKNOWN_SECTION, UNREGISTERED, Change,
                                base, changed, directory, dumped, judged, land, only, repository, stage, unfinished)
from support.upgrade import CONFIG, RELEASED, TOOL, printed

STAGED = [row for row in ROWS if not row.unfinished]
EVERY = sorted({row.finding for row in STAGED})
"""The findings of the planted tree, whatever row a repair adds."""
OLD_SECTION = "See DEC-1.8.\n"


def broken(world, name: str = "classed", schema: int = TOOL):
    """The fixture, its last valid configuration at `schema`, then a commit that sets a title to 7, at the tool's."""
    repo = repository(world, schema, name=name, landed=LANDED)
    land(repo, changed(base(), TITLE), "a title that is no string")
    return repo


# -- The table --------------------------------------------------------------------------------------------------------

def test_control_the_repair_alone_gives_every_planted_finding(world):
    # refs: AC-draft-9c0c28-1
    repo = broken(world)
    stage(repo, base(), PLANTED)
    assert sorted(judged(repo)) == EVERY


def test_control_each_change_takes_its_own_finding_away_once_it_has_landed(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """What gives the table its weight: read from the Default branch, each change removes the finding of its row."""
    repo, kept = repository(world, landed=LANDED), []
    stage(repo, base(), PLANTED)
    repo.git("commit", "-q", "--no-verify", "-m", "the planted defects")
    for row in ROWS:
        land(repo, changed(base(), row.change), row.name)
        if row.unfinished:
            repo.git("rm", "-q", "--cached", UNREGISTERED)
            repo.git("commit", "-q", "--no-verify", "-m", "an untracked file")
            repo.push()
        if row.finding in (unfinished(repo) if row.unfinished else judged(repo)):
            kept.append(row.name)
    assert kept == []


def test_a_repair_takes_no_leniency_from_itself(world):
    # refs: AC-draft-9c0c28-1, AC-381, ADR-8.2
    """Each row in turn, on one repository: the findings are those of the repair alone, the row's own among them."""
    repo, wrong = broken(world), {}
    stage(repo, base(), PLANTED)
    for row in STAGED:
        stage(repo, changed(base(), row.change))
        found = sorted(judged(repo))
        if found != EVERY:
            wrong[row.name] = {"taken away": sorted(set(EVERY) - set(found)), "added": sorted(set(found) - set(EVERY))}
        else:
            assert row.finding in found
    assert wrong == {}, wrong


@pytest.mark.parametrize("schema", (TOOL, *RELEASED))
def test_a_repair_that_makes_every_change_at_once_takes_none(world, schema):
    # refs: AC-draft-9c0c28-1
    """From a last valid configuration of the tool's schema, and of each older released one, the commit that raised the
    number being the refused one."""
    repo = broken(world, schema=schema)
    stage(repo, changed(base(), *(row.change for row in STAGED)), PLANTED)
    assert sorted(judged(repo)) == EVERY


def test_a_repair_does_not_turn_on_the_adoption_that_hides_its_unregistered_file(world):
    # refs: AC-draft-9c0c28-1
    """In the working tree, where `policy.adopt_on_commit` turns the finding into a notice (ADR-26.2.24.6)."""
    [row] = [row for row in ROWS if row.unfinished]
    repo = repository(world)
    land(repo, changed(base(), TITLE), "a title that is no string")
    repo.write({UNREGISTERED: "# Notes\n\nNo number.\n"})
    for document in (base(), changed(base(), row.change)):
        repo.write({CONFIG: dumped(document)})
        assert unfinished(repo) == [row.finding]


def test_a_repair_that_drafts_every_act_changes_no_verdict(world):
    # refs: AC-draft-9c0c28-1
    repo = broken(world)
    found = []
    for document in (base(), changed(base(), Change("policy.draft", "all"))):
        stage(repo, document, PLANTED if not found else None)
        found.append(repo.check("--tree", "staged")["errors"])
    assert found[0] == found[1] and found[0]


# -- What stays the tree's --------------------------------------------------------------------------------------------

TIGHTENED = {
    "citations.history": (Change("citations.history", []), ("E-CITE-SECTION", "docs/attic/old.md:3:5")),
    "citations.exclude": (Change("citations.exclude", []), ("E-CITE-SECTION", "docs/raw/dump.md:3:5")),
    "citations.debt": (Change("citations.debt"), ("E-CITE-SECTION", f"{OWED}:3:5")),
    "check_links": (Change("registries.lax.check_links"), ("E-LINK-TARGET", "docs/lax/LAX-001-one.md:5:1")),
}


def test_a_tightening_beside_a_repair_is_still_the_trees(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo = repository(world)
    good = changed(base(), Change("citations.debt", [OWED]))
    land(repo, good, "a file whose finding is debt", OWING)
    land(repo, changed(good, TITLE), "a title that is no string")
    stage(repo, good)
    assert judged(repo) == []
    found = {}
    for name, (change, _) in TIGHTENED.items():
        stage(repo, changed(good, change))
        found[name] = judged(repo)
    assert found == {name: [finding] for name, (_, finding) in TIGHTENED.items()}


def test_what_gives_no_verdict_and_what_a_registry_is_are_the_trees(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """A Row form, which is structure, and the keys no verdict reads, beside the repair: it passes the hook."""
    repo = repository(world)
    land(repo, changed(base(), TITLE), "a title that is no string")
    stage(repo, changed(base(), Change("registries.dec.title", "Else"), Change("registries.dec.description", "Why."),
                        Change("registries.brief.max_age", 30), Change("mcp.clients", ["reader"]),
                        Change("registries.dec.document.labels",
                               [{"on": "heading", "shape": "number", "syntax": "{label}) "}])),
          {"docs/dec/DEC-001-one.md": "# One\n\n## 1) First\n\nText one.\n\n## 2) Second\n\nText two.\n",
           CITES: "# Cites\n\nSee DEC-1.1.\n"})
    repo.passes_hook("the repair, its form and its texts")


LOG = Change("registries.log", directory("LOG", "log", check_links=False, storage={"exclude": ["raw.md"]}))
LOGGED = {"docs/log/raw.md": "# Raw\n\n[gone](nowhere.md)\n\nNo number.\n"}


def test_a_registry_the_refused_commit_declared_keeps_the_keys_the_tree_gives_it(world):
    # refs: AC-draft-9c0c28-1
    repo = repository(world)
    land(repo, changed(base(), LOG, TITLE), "log declared, and a title that is no string", LOGGED)
    stage(repo, changed(base(), LOG))
    assert judged(repo) == []
    repo.passes_hook("the title put back")


MOVED_TO = "docs/decisions"


def test_a_folder_the_refused_commit_moved_keeps_its_candidates_and_not_its_patterns(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    """Where a storage's path differs from the last valid configuration's, `candidates` alone is the tree's, as a
    relocation's is: the file the template does not name is no candidate, and the pattern beside it leaves no file out.
    The planted Citation keeps the judgement from asking for a fetch, a repair's having its own rule (AC-381)."""
    repo = repository(world)
    moved = changed(base(), Change("registries.dec.storage.path", MOVED_TO),
                    Change("registries.dec.storage.candidates", "named"),
                    Change("registries.dec.storage.exclude", ["DEC-003-*"]))
    repo.git("mv", "docs/dec", MOVED_TO)
    land(repo, changed(moved, TITLE), "dec moved, and a title that is no string",
         {f"{MOVED_TO}/loose.md": "# Loose\n\nNo number.\n", f"{MOVED_TO}/DEC-003-raw.md": "# Raw\n\nUnregistered.\n"})
    stage(repo, moved, {CITES: PLANTED[CITES]})
    assert judged(repo) == [UNKNOWN_SECTION, ("E-ENTRY-UNREGISTERED", f"{MOVED_TO}/DEC-003-raw.md")]


ROWED = {"kind": "file", "path": "docs/turned.md"}
FOLDED = {"kind": "directory", "path": "docs/turned", "exclude": ["TRN-1.md"], "include": ["kept.md"],
          "candidates": "named"}


@pytest.mark.parametrize("was, now", [(ROWED, FOLDED), (FOLDED, ROWED)], ids=["file to folder", "folder to file"])
def test_a_storage_whose_kind_the_refused_commit_changed_keeps_its_own_keys(world, was, now):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    def turned(storage: dict) -> Change:
        rows = {"rows": {"on": "heading", "level": 2}} if storage["kind"] == "file" else {}
        return Change("registries.turned", {"prefix": "TRN", "title": "Turned", "counter_start": 1, **rows,
                                            "storage": storage})

    repo = repository(world)
    land(repo, changed(base(), turned(was)), "a Registry with no Entry")
    converged = repo.tessr("setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    after = changed(base(), turned(now))
    files = {"docs/turned/TRN-1.md": "# Raw\n\nLeft out.\n"} if now is FOLDED else {"docs/turned.md": "# Turned\n"}
    land(repo, changed(after, TITLE), "its kind changed, and a title that is no string", files)
    stage(repo, after)
    assert judged(repo) == []


def test_a_first_configuration_that_landed_refused_is_repaired_by_its_own_keys(world):
    # refs: AC-draft-9c0c28-1
    """No configuration of the history validated: every key is the tree's, as a first configuration's are."""
    repo = without_history(world, None)
    assert judged(repo) == []
    repo.passes_hook("the title put back")


def test_a_configuration_a_clear_ended_gives_nothing_to_the_repair_of_the_next(world):
    # refs: AC-draft-9c0c28-1
    """The configuration before the clear excluded nothing and set nothing: read, its values would refuse the tree."""
    bare = changed(base(), Change("citations"), Change("links"), Change("registries.lax.check_links"))
    repo = without_history(world, bare)
    assert judged(repo) == []
    repo.passes_hook("the title put back")


def test_a_repair_after_a_clear_is_judged_for_the_start_as_a_first_configuration_is(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2, ADR-6.2
    repo = without_history(world, base(), start=True)
    assert only(repo, "E-CHECK-START", f"{CONFIG}#horizon.start")["next"] == "tessr fix"
    fixed = repo.tessr("fix")
    assert fixed.code == 0, fixed.out + fixed.err
    repo.git("add", "-A")
    repo.passes_hook("the repair, the start written back")


def without_history(world, before: dict | None, start: bool = False):
    """The fixture's documents on a `main` that never held a valid configuration, or whose last one, `before`, a commit
    removed, a start declared in it with `start`; then the configuration landed with a title that is no string, and its
    repair staged."""
    repo = repository(world)
    files = [path for path in repo.git("ls-files").splitlines() if path != CONFIG]
    repo.git("switch", "-q", "--orphan", "first")
    repo.git("checkout", "-q", "main", "--", *files)
    repo.git("commit", "-q", "--no-verify", "-m", "the documents")
    if before is not None:
        declared = [Change("horizon.start", repo.git("rev-parse", "HEAD"))] if start else []
        stage(repo, changed(before, *declared))
        repo.git("commit", "-q", "--no-verify", "-m", "an earlier installation")
        repo.git("rm", "-q", "-r", ".tessera")
        repo.git("commit", "-q", "--no-verify", "-m", "cleared")
    repo.git("branch", "-q", "-M", "main")
    repo.git("push", "-q", "--force", "-u", "origin", "main")
    land(repo, changed(base(), TITLE), "a first configuration, its title no string")
    stage(repo, base())
    return repo


# -- The gate and the landing -----------------------------------------------------------------------------------------

def test_the_hook_refuses_a_repair_for_an_older_finding_of_its_tree(world):
    # refs: AC-draft-9c0c28-1, ADR-26.2.24.6
    repo = repository(world)
    land(repo, base(), "a finding, past the hook", {"docs/new.md": "# New\n\n" + OLD_SECTION})
    land(repo, changed(base(), TITLE), "a title that is no string")
    stage(repo, base())
    done = repo.hooked("the repair")
    assert done.returncode == 1, done.stderr
    assert [found[:2] for found in printed(done)] == [("E-CITE-SECTION", "docs/new.md:3:5")], done.stderr


def test_what_a_repair_loosens_takes_effect_once_it_lands(world):
    # refs: AC-draft-9c0c28-1, ADR-8.2
    repo = repository(world)
    land(repo, changed(base(), TITLE), "a title that is no string")
    loosened = changed(base(), Change("citations.history", ["docs/attic/**", CITES]))
    stage(repo, loosened, {CITES: PLANTED[CITES]})
    assert judged(repo) == [UNKNOWN_SECTION]
    land(repo, loosened, "landed past the hook")
    assert judged(repo, "--tree", "default") == []
