"""AC-draft-afeeb4-6 (ADR-1.2): a prefix changed again before a Ledger records it leaves no Citation as plain text in
silence: `check` refuses a token in it, for a person to settle, and offers no rewrite."""

from __future__ import annotations

import re

import pytest

from support.landed import config, land, landed_repo, ran
from support.prefixes import (EDITED, FILES, MOVED, ONE, PLAN, REGISTRIES, RELAXED, REPLACED, TWO, Said, at, choice,
                              commit, drafted, green, judged, prefix, prefixed, read, verdicts, withdrawn)
from support.recording_git import recorded, recording
from support.world import LOCAL_BRANCH, write_lf

CITED = "See DEC-1.\n"
PLACE = f"{PLAN}:1:5"
STALE = "E-CITE-STALE"
WAITS = [(STALE, PLACE, ())]
FIXTURE = "if it is a fixture, write tessr:ignore <reason> on its line, or list its file in citations.exclude"


def means(new: str, otherwise: str = "if it is no id of dec, write it as code") -> str:
    return f"if it means {new}, write {new}; {otherwise}"


def gave(said: Said, token: str, commit: str, new: str) -> None:
    """`said` refuses `token`, whose prefix `commit` gave `dec`, and says what it may mean, with no rewrite."""
    assert (said.code, said.expected, said.next, said.rewrites) == (STALE, new, means(new), ()), said
    assert said.message == (f"{token} is written in LAW, which commit {commit[:12]} gave registry dec and no ledger "
                            "records"), said.message


def law(world, plan: str = CITED, branch: str | None = "work", **options):
    """The fixture, one commit of `branch` giving `dec` the prefix `LAW` and holding what `tessr fix` wrote. The
    repository and the commit."""
    repo = prefixed(world, plan, **options)
    if branch is not None:
        world.git(repo, "switch", "-q", "-c", branch)
    prefix(repo, "dec", "LAW")
    ran(world.tessr(repo, "fix"))
    return repo, commit(world, repo, "Give dec the prefix LAW")


@pytest.mark.parametrize("again", ["RULE", "DEC"])
def test_a_token_in_a_prefix_a_branch_gave_is_refused(world, again):
    # refs: AC-draft-afeeb4-6, ADR-1.2
    repo, sha = law(world)
    prefix(repo, "dec", again)
    gave(at(world, repo, PLAN), "LAW-1", sha, f"{again}-1")
    for rewriter in ("fix", "sync"):
        world.tessr(repo, rewriter)
        assert read(repo) == "See LAW-1.\n", rewriter
    world.git(repo, "add", "-A")
    gave(at(world, repo, PLAN, "--tree", "staged"), "LAW-1", sha, f"{again}-1")
    commit(world, repo)
    gave(at(world, repo, PLAN, "--tree", "HEAD"), "LAW-1", sha, f"{again}-1")


def test_it_is_refused_through_merges_until_it_lands(world):
    # refs: AC-draft-afeeb4-6, ADR-1.2
    """The default branch merged into the branch, then the merge commit a job checks for the pull request; once that
    commit has landed, the limit: the default branch's tree gives nothing."""
    repo, sha = law(world)
    prefix(repo, "dec", "RULE")
    commit(world, repo, "Give dec the prefix RULE")
    world.git(repo, "switch", "-q", "main")
    land(world, repo, {"other.md": "Of nothing.\n"}, "Work beside")
    world.git(repo, "switch", "-q", "work")
    world.git(repo, "merge", "-q", "--no-verify", "-m", "Take main in", "main")
    gave(at(world, repo, PLAN), "LAW-1", sha, "RULE-1")
    world.git(repo, "switch", "-q", "--detach", "main")
    world.git(repo, "merge", "-q", "--no-verify", "--no-ff", "-m", "Land the branch", "work")
    gave(at(world, repo, PLAN, "--tree", "HEAD"), "LAW-1", sha, "RULE-1")
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    assert judged(world, repo, "--tree", "default") == []


def test_it_is_refused_on_the_default_branch_until_it_is_pushed(world):
    # refs: AC-draft-afeeb4-6
    repo, sha = law(world, branch=None)
    prefix(repo, "dec", "RULE")
    commit(world, repo, "Give dec the prefix RULE")
    gave(at(world, repo, PLAN), "LAW-1", sha, "RULE-1")


def test_a_landed_prefix_no_ledger_recorded_is_refused_once_it_changes(world):
    # refs: AC-draft-afeeb4-6
    repo, sha = law(world, branch=None)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    prefix(repo, "dec", "RULE")
    gave(at(world, repo, PLAN), "LAW-1", sha, "RULE-1")


@pytest.mark.parametrize("branch", [LOCAL_BRANCH, "work"])
def test_the_same_holds_in_local_mode(world, branch):
    # refs: AC-draft-afeeb4-6
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    for path, text in {**FILES, PLAN: CITED}.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    commit(world, repo)
    ran(world.tessr(repo, "setup", "converge"))
    prefix(repo, "dec", "LAW")
    ran(world.tessr(repo, "fix"))
    sha = commit(world, repo, "Give dec the prefix LAW")
    if branch != LOCAL_BRANCH:
        world.git(repo, "switch", "-q", "-c", branch)
    prefix(repo, "dec", "RULE")
    gave(at(world, repo, PLAN), "LAW-1", sha, "RULE-1")


def put_back(world, plan: str, now: str | None = None, *, note: bool = False):
    """`dec` given `LAW` in the working tree, `note` `MEMO` with it when `note`, `tessr fix` run, and the configuration
    alone then restored; `DEC-1` made `now` before."""
    repo = prefixed(world, plan)
    if now is not None:
        land(world, repo, {ONE: now}, "Restructure")
    prefix(repo, "dec", "LAW")
    if note:
        prefix(repo, "note", "MEMO")
    ran(world.tessr(repo, "fix"))
    world.git(repo, "checkout", "-q", "--", ".tessera/registries.toml")
    return repo


def test_the_configuration_alone_put_back_is_refused(world):
    # refs: AC-draft-afeeb4-6, ADR-1.2
    repo = put_back(world, CITED)
    assert read(repo) == "See LAW-1.\n"
    said = at(world, repo, PLAN)
    assert (said.verdict, said.expected, said.next) == (WAITS[0], "DEC-1", means("DEC-1"))
    assert "which your change gave registry dec" in said.message, said.message
    world.tessr(repo, "fix")
    assert read(repo) == "See LAW-1.\n"
    ran(world.tessr(repo, "setup", "hooks"))
    head = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "The rewrite alone", check=False)
    assert world.git(repo, "rev-parse", "HEAD") == head, "the hook let the lost Citation through"
    world.git(repo, "reset", "-q")
    write_lf(repo / PLAN, CITED)
    assert world.git(repo, "status", "--porcelain") == ""
    green(world, repo)


def test_a_moved_section_s_rewrite_is_refused_too(world):
    # refs: AC-draft-afeeb4-6, AC-draft-afeeb4-2
    repo = put_back(world, "See DEC-1.2.\n", MOVED)
    assert read(repo) == "See LAW-1.3.\n"
    said = at(world, repo, PLAN)
    assert (said.verdict, said.expected) == (WAITS[0], "DEC-1.3")


def test_each_token_of_a_line_two_registries_rewrote_is_refused(world):
    # refs: AC-draft-afeeb4-6
    repo = put_back(world, "See DEC-1 and NOTE-1.\n", note=True)
    assert read(repo) == "See LAW-1 and MEMO-1.\n"
    found = [each for each in judged(world, repo) if each.location.startswith(PLAN)]
    assert [(*each.verdict, each.expected) for each in found] == [
        (STALE, PLACE, (), "DEC-1"), (STALE, f"{PLAN}:1:15", (), "NOTE-1")]


def test_only_what_is_shown_is_refused(world):
    # refs: AC-draft-afeeb4-6
    """Beside a line of `HEAD`'s, a new `LAW-7` cites nothing; once a commit of the branch shows the prefix, each token
    in it counts, but in code."""
    repo = put_back(world, CITED)
    write_lf(repo / PLAN, "See LAW-1.\n\nAnd LAW-7.\n")
    assert verdicts(world, repo) == WAITS
    world.git(repo, "checkout", "-q", "--", ".")
    world.git(repo, "switch", "-q", "-c", "work")
    prefix(repo, "dec", "LAW")
    ran(world.tessr(repo, "fix"))
    commit(world, repo)
    prefix(repo, "dec", "RULE")
    write_lf(repo / PLAN, "See LAW-1.\n\nAnd LAW-7, not `LAW-8`.\n")
    assert verdicts(world, repo) == [*WAITS, (STALE, f"{PLAN}:3:5", ())]


def test_every_kind_of_token_is_refused(world):
    # refs: AC-draft-afeeb4-6
    """An Entry's own id, a Provisional id in its document and cited, and a padded one."""
    repo = prefixed(world, "See DEC-001.\n", registries=RELAXED, base={TWO: "# DEC-2 — Second\n\nOf no section.\n"})
    world.git(repo, "switch", "-q", "-c", "work")
    draft = drafted(world, repo, "dec", "Third")
    write_lf(repo / "draft.md", f"See {draft}.\n")
    commit(world, repo)
    prefix(repo, "dec", "LAW")
    ran(world.tessr(repo, "fix"))
    commit(world, repo)
    prefix(repo, "dec", "RULE")
    assert (read(repo), read(repo, "draft.md")) == ("See LAW-001.\n", f"See {draft.replace('DEC', 'LAW')}.\n")
    found = [each for each in judged(world, repo) if each.code.startswith("E-CITE")]
    assert sorted(each.verdict for each in found) == sorted(
        (STALE, place, ()) for place in (PLACE, "draft.md:1:5", f"{TWO}:1:3", f"docs/dec/{draft}.md:1:3")), found


@pytest.mark.parametrize("now, code, expected", [pytest.param(REPLACED, "E-CITE-IDENTITY", '"Two"', id="replaced"),
                                                 pytest.param(MOVED, STALE, "RULE-1.3", id="moved")])
def test_the_section_is_judged_first(world, now, code, expected):
    # refs: AC-draft-afeeb4-6, AC-draft-afeeb4-2
    repo, _ = law(world, "See DEC-1.2 here.\n")
    write_lf(repo / ONE, now)
    commit(world, repo, "Restructure")
    prefix(repo, "dec", "RULE")
    said = at(world, repo, PLAN)
    assert (said.verdict, said.expected) == ((code, PLACE, ()), expected)
    if code == "E-CITE-IDENTITY":
        assert said.next == choice("RULE-1.2")


def test_renumber_rewrites_a_token_in_it(world):
    # refs: AC-draft-afeeb4-6, ADR-1.2
    repo, _ = law(world, "See DEC-1.2 here.\n")
    write_lf(repo / ONE, EDITED)
    commit(world, repo, "Restructure")
    prefix(repo, "dec", "RULE")
    ran(world.tessr(repo, "fix", "renumber", "RULE-1.2=RULE-1.3"))
    assert read(repo) == "See RULE-1.3 here.\n"
    green(world, repo)


CITATIONS = '\n[citations]\nhistory = ["log.md"]\n'
KEPT = REGISTRIES.replace("\n[registries.dec]", CITATIONS + "\n[registries.dec]", 1)


def test_a_text_read_whole_and_a_history_file(world):
    # refs: AC-draft-afeeb4-6, ADR-7.2
    repo, _ = law(world, files={"settings.yaml": "why: DEC-1\n"}, registries=KEPT)
    write_lf(repo / "log.md", "It was LAW-1.\n")
    commit(world, repo)
    prefix(repo, "dec", "RULE")
    assert at(world, repo, "settings.yaml").next == means("RULE-1", FIXTURE)
    answer = world.tessr(repo, "check", "--json").json()
    assert "log.md" not in {each["location"].split(":")[0] for each in answer["errors"]}
    assert [(each["path"], each["address"], each["code"]) for each in answer["history"]] == [("log.md", "LAW-1", STALE)]


@pytest.mark.parametrize("purged", [False, True], ids=["a ledger", "a floor"])
def test_a_prefix_a_ledger_or_a_floor_holds_is_no_middle_prefix(world, purged):
    # refs: AC-draft-afeeb4-6, AC-draft-afeeb4-1
    """`dec` was given `NOTE`, which it may not take, and then another prefix: what `NOTE-1` cites is not `dec`'s."""
    repo = prefixed(world, "Of nothing.\n")
    withdrawn(world, repo, purged=purged)
    world.git(repo, "switch", "-q", "-c", "work")
    prefix(repo, "dec", "NOTE")
    write_lf(repo / PLAN, "See NOTE-1.\n")
    commit(world, repo)
    prefix(repo, "dec", "DEC")
    green(world, repo)


GLOBAL = """
[global]
files = ["docs/names.md"]
prefix = "{prefix}"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""


def test_a_key_no_longer_declared_and_the_global_registry_show_none(world):
    # refs: AC-draft-afeeb4-6
    repo = prefixed(world, "See TMP-1 and WORD-1.\n", {"docs/names.md": "# Names\n\n| Name | Aliases |\n|---|---|\n"})
    world.git(repo, "switch", "-q", "-c", "work")
    declared = read(repo, ".tessera/registries.toml")
    write_lf(config(repo), declared + GLOBAL.format(prefix="WORD") + '\n[registries.tmp]\nprefix = "TMP"\n'
             'title = "Tried"\ncounter_start = 1\n\n[registries.tmp.storage]\nkind = "directory"\npath = "docs/tmp"\n')
    commit(world, repo, "Declare two")
    write_lf(config(repo), declared + GLOBAL.format(prefix="TERM"))
    assert verdicts(world, repo) == []


def test_an_upgrade_refuses_nothing_old(world):
    # refs: AC-draft-afeeb4-6, ADR-1.2
    """The control: `dec` was `ADR` once, landed before any Ledger, then `DEC`; another project's `ADR-12` is cited in
    prose. Green on the default branch, and on a branch forked where `ADR` stood that has since taken `DEC` in."""
    repo = landed_repo(world, REGISTRIES.replace('"DEC"', '"ADR"'), FILES, converged=False)
    old = world.git(repo, "rev-parse", "HEAD")
    prefix(repo, "dec", "DEC")
    land(world, repo, {PLAN: "As their ADR-12 says.\n"}, "Choose DEC")
    ran(world.tessr(repo, "setup", "converge"))
    green(world, repo)
    for fork in ("main", old):
        world.git(repo, "switch", "-q", "-c", f"from-{fork[:6]}", fork)
        write_lf(repo / "beside.md", "Their ADR-13 too.\n")
        commit(world, repo, "Work beside")
        world.git(repo, "merge", "-q", "--no-verify", "-m", "Take main in", "main")
        green(world, repo)
        green(world, repo, "--tree", "HEAD")


def listings(log, landed: str) -> tuple[list[list[str]], int]:
    """The `git log` runs that list the commits of the configuration file which the commit `landed` does not hold, and
    how many git processes ran in all."""
    ran_ = recorded(log)
    log.write_bytes(b"")
    return [argv for argv in ran_ if "log" in argv and ".tessera/registries.toml" in argv
            and any(re.fullmatch(rf"\^{landed}|{landed}\.\.\.?[0-9a-fA-FHEAD]*", word) for word in argv)], len(ran_)


def test_the_listing_runs_once_per_commit(world):
    # refs: AC-draft-afeeb4-6
    """Six versions on the branch, none a middle prefix: one listing at the first `check` at a commit, none at the
    second."""
    repo = prefixed(world, CITED)
    landed = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "switch", "-q", "-c", "work")
    for number in range(6):
        write_lf(config(repo), read(repo, ".tessera/registries.toml").replace(
            'title = "Decisions', f'title = "Decisions {number}', 1))
        commit(world, repo, f"Version {number}")
    env, log = recording(world)
    first = world.tessr(repo, "check", "--json", env=env)
    assert (first.code, first.json()["errors"]) == (0, [])
    listed, _ = listings(log, landed)
    assert len(listed) == 1, listed
    assert world.tessr(repo, "check", "--json", env=env).code == 0
    listed, _ = listings(log, landed)
    assert listed == []
