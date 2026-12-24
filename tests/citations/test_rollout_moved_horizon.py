"""AC-180 (ADR-21.2, ADR-6.2): under `enforce = "new"`, what is old is spared by one baseline, the one `check --json`
names, for the citations as for the entries, and never behind the horizon."""

from __future__ import annotations

from support.installed import CONFIGURATION, configured, decision, edit, findings, installed, land, ok
from support.world import write_lf

SHAPE = '\n[registries.adr.shape]\nenforce = "new"\ncited_from = ["unregistered"]\n'
LINE = "See DEC-1.\n"


def tightened(world):
    """A clone whose horizon moved to the commit that wrote `page.md`'s citation, and whose `cited_from`, tightened
    since, no longer admits it; the horizon's commit."""
    repo, _ = installed(world)
    configured(repo, SHAPE)
    land(world, repo, "A shape for what is new")
    decision(world, repo, "One")
    land(world, repo)
    write_lf(repo / "page.md", LINE)
    start = land(world, repo, "A page")
    ok(world, repo, "setup", "horizon", start)
    land(world, repo, "Move the horizon")
    edit(repo / CONFIGURATION, 'cited_from = ["unregistered"]', 'cited_from = ["adr"]')
    land(world, repo, "Cited from the decisions alone")
    return repo, start


def test_a_citation_as_old_as_the_moved_horizon_is_spared(world):
    # refs: AC-180, ADR-21.2, ADR-6.2
    repo, start = tightened(world)
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert judged.json()["baselines"] == {"adr": start}, judged.out
    assert findings(judged) == [], f"page.md is as old as the baseline check names, {start}: {judged.out}"


def test_the_same_line_written_after_the_moved_horizon_is_refused(world):
    # refs: AC-180, ADR-21.2, ADR-6.2
    """In a text of its own: an exact copy of `page.md`, which the baseline holds, passes (ADR-21.2)."""
    repo, _ = tightened(world)
    write_lf(repo / "later.md", f"# Later\n\n{LINE}")
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert ("E-CITE-FROM", "later.md") in findings(judged), judged.out
    land(world, repo, "A later page")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert ("E-CITE-FROM", "later.md") in findings(judged), judged.out


def test_status_counts_the_citations_the_moved_horizon_spares(world):
    # refs: AC-180, ADR-21.2, ADR-6.2
    repo, start = tightened(world)
    shown = ok(world, repo, "status").out
    assert "notice[shape]: adr: 1 grandfathered citation would be refused" in shown, \
        f"page.md's citation is refused the day enforce is all:\n{shown}"
    notices = [notice for notice in ok(world, repo, "status", "--json").json()["notices"] if "baseline" in notice]
    assert [notice["baseline"] for notice in notices] == [start], notices


def test_a_temporary_registrys_own_policy_spares_no_old_citation(world):
    # refs: ADR-21.3
    repo, _ = installed(world)
    configured(repo, '\n[registries.job]\nprefix = "JOB"\ntitle = "Jobs"\ncounter_start = 1\nlifetime = "temporary"\n\n'
                     '[registries.job.storage]\nkind = "directory"\npath = "docs/job"\n')
    land(world, repo, "Jobs")
    ok(world, repo, "init")
    ok(world, repo, "mint", "job", "A task")
    write_lf(repo / "page.md", "See JOB-1.\n")
    land(world, repo, "A lasting page cites a task")
    configured(repo, '\n[registries.job.shape]\nenforce = "new"\nmax_lines = 50\n')
    land(world, repo, "A shape for what is new")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    assert findings(judged) == [("E-CITE-FROM", "page.md")], judged.out
