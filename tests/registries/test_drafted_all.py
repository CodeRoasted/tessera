"""AC-455: `policy.draft` set to `all`, or the line `drafting` in a branch's Moves file, drafts every act: no number is
spent, no name bound and no Ledger written until the validation, `tessr draft stop` (ADR-34.2.9, ADR-34.2.11.4); and
AC-456's first clause, a
drafted name another clone bound meanwhile.

Every clause runs the CLI on AC-453's repository (`support.drafted.drafted_fixture`), on a branch whose working tree
drafts every act: by `tessr draft start` (`line`), or by `policy.draft = "all"` landed on `main` (`policy`). What a
draft leaves untouched is read from every ref of the remote."""

from __future__ import annotations

import random

import pytest

from support.asked import question
from support.drafted import LEXICON_REF, drafted_fixture, findings, moves_lines, second
from support.restore import land, names
from support.view import ok
from support.world import write_lf

MODES = ("line", "policy")


def drafting(world, mode: str):
    """AC-453's repository, clone A on the branch `work`, drafting every act by `mode`."""
    remote, a = drafted_fixture(world)
    if mode == "policy":
        config = a / ".tessera/registries.toml"
        write_lf(config, config.read_text(encoding="utf-8") + '\n[policy]\ndraft = "all"\n')
        land(world, a, "draft every act")
    world.git(a, "checkout", "-q", "-b", "work")
    if mode == "line":
        ok(world.tessr(a, "draft", "start"), "draft start")
        assert moves_lines(a)[0] == "drafting"
    return remote, a


@pytest.mark.parametrize("mode", MODES)
def test_ac455_each_grant_and_ending_is_drafted_and_fifty_acts_leave_the_remote_byte_identical(world, mode):
    remote, a = drafting(world, mode)
    before = world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)")
    minted = ok(world.tessr(a, "mint", "decisions", "Six", "--json"), "mint").json()
    assert minted["provisional"] is True and minted["number"] is None, minted
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt")
    named = ok(world.tessr(a, "mint", "lexicon", "Portal", "--json"), "mint lexicon").json()
    assert named["provisional"] is True and "| Portal |" in (a / "docs/lexicon.md").read_text(encoding="utf-8")
    assert any(line.startswith("draft\tDEC-draft-") and line.endswith("\tdocs/decisions/notes.md")
               for line in moves_lines(a)), moves_lines(a)
    assert f"draft\t{named['id']}\tdocs/lexicon.md#portal" in moves_lines(a), moves_lines(a)
    draw = random.Random(455)
    for n in range(46):
        act = draw.choice(("mint", "name", "retire", "restore"))
        if act == "mint":
            ok(world.tessr(a, "mint", "decisions", f"Draft {n}"), f"mint {n}")
        elif act == "name":
            ok(world.tessr(a, "mint", "lexicon", f"Term{n}"), f"name {n}")
        elif act == "retire":
            world.tessr(a, "retire", f"DEC-{draw.randint(1, 5)}", "--force")
        else:
            world.tessr(a, "ledger", "restore", f"DEC-{draw.randint(1, 5)}")
    assert world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)") == before


@pytest.mark.parametrize("mode", MODES)
def test_ac455_the_staged_tree_reads_each_as_made_in_one_notice_and_the_hook_adopts_nothing(world, mode):
    remote, a = drafting(world, mode)
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint lexicon")
    ok(world.tessr(a, "retire", "DEC-3", "--force"), "retire")
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    world.git(a, "add", "-A")
    checked = world.tessr(a, "check", "--tree", "staged")
    assert checked.code == 0, checked.out + checked.err
    notices = [line for line in (checked.out + checked.err).splitlines() if "notice[draft]" in line]
    assert notices == ["tessr: notice[draft]: branch work drafts every act and holds 3 drafts and 1 drafted act"], \
        checked.out + checked.err


def test_ac455_with_adopt_on_commit_the_hook_adopts_nothing_passes_a_drafted_adoption_and_refuses_a_bare_file(world):
    remote, a = drafted_fixture(world)
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text(encoding="utf-8") + "\n[policy]\nadopt_on_commit = true\n")
    land(world, a, "adopt on commit")
    world.git(a, "checkout", "-q", "-b", "work")
    ok(world.tessr(a, "draft", "start"), "draft start")
    head = world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions")
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
    world.git(a, "add", "-A")
    refused = world.tessr(a, "check", "--tree", "staged", "--json")
    assert refused.code == 1 and [(error["code"], error["location"], error["next"])
                                  for error in refused.json()["errors"]] == [
        ("E-ENTRY-UNREGISTERED", "docs/decisions/notes.md",
         question("decisions", "docs/decisions/notes.md", "notes.md"))], refused.out
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    world.git(a, "add", "-A")
    hooked = world.tessr(a, "system", "pre-commit")
    assert hooked.code == 0, hooked.out + hooked.err
    assert world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions") == head, "the hook adopted"


@pytest.mark.parametrize("mode", MODES)
def test_ac455_an_act_with_now_is_refused_and_mint_and_adopt_take_no_now(world, mode):
    """`--now` is refused `E-DRAFT-SHARED` where the line `drafting` stands and under `policy.draft = "all"` alike, and
    writes nothing; `tessr mint` and `tessr adopt` take no `--now` (AC-479)."""
    remote, a = drafting(world, mode)
    head = world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions")
    retired = world.tessr(a, "retire", "DEC-4", "--force", "--now", "--json")
    assert (retired.code, retired.error()["code"]) == (1, "E-DRAFT-SHARED"), retired.out
    for argv in (("mint", "decisions", "Six", "--now"), ("adopt", "docs/decisions/DEC-5.md", "--now")):
        refused = world.tessr(a, *argv)
        assert refused.code == 1 and refused.err.startswith(
            f"tessr: error[E-CLI-USAGE]: tessr {argv[0]}: --now is no option of tessr {argv[0]}; "), (argv, refused.err)
    assert world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions") == head


@pytest.mark.parametrize("mode", MODES)
def test_ac455_the_validation_on_the_branch_grants_each_draft_and_binds_each_drafted_name(world, mode):
    remote, a = drafting(world, mode)
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint")
    named = ok(world.tessr(a, "mint", "lexicon", "Portal", "--json"), "mint lexicon").json()
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    (line,) = [line for line in moves_lines(a) if line.endswith("\tdocs/decisions/notes.md")]
    planned = ok(world.tessr(a, "sync", "--json"), "sync prints the validation's plan").json()
    assert planned["drafting"] is not None and "mappings" not in planned, planned
    synced = ok(world.tessr(a, "draft", "stop", "--json"), "draft stop").json()["sync"]
    assert [(mapping["adopt"], mapping["id"]) for mapping in synced["mappings"]] == [
        ("docs/decisions/notes.md", "DEC-6"), (None, "DEC-7")], synced
    assert f"draft\t{line.split(chr(9))[1]}\tDEC-6\n" in world.ledger_file(a, "refs/tessera/fetched/origin/decisions",
                                                                         "map")
    assert names(world, a)["Portal"][1] == "active"
    assert f"draft\t{named['id']}\tLEX-3\n" in world.ledger_file(a, LEXICON_REF, "map"), "the grant is in the map"
    assert not any(line.startswith("draft\t") for line in moves_lines(a)), moves_lines(a)


@pytest.mark.parametrize("mode", MODES)
def test_ac455_the_default_branch_refuses_a_drafted_number_or_name(world, mode):
    remote, a = drafting(world, mode)
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint lexicon")
    world.commit_all(a, "drafts")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--no-edit", "work")
    codes = sorted(code for code, _ in findings(world, a, "--tree", "HEAD"))
    assert codes == ["E-CITE-PROVISIONAL", *(["E-MOVES-DRAFTING"] if mode == "line" else []),
                     "E-NAME-UNREGISTERED"], codes


@pytest.mark.parametrize("mode", MODES)
def test_ac455_a_branch_deleted_before_any_sync_leaves_the_remote_as_it_was(world, mode):
    remote, a = drafting(world, mode)
    before = world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)")
    for argv in (("mint", "decisions", "Six"), ("mint", "lexicon", "Portal"), ("retire", "DEC-3", "--force")):
        ok(world.tessr(a, *argv), " ".join(argv))
    world.commit_all(a, "drafts")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "branch", "-q", "-D", "work")
    assert world.git(remote, "for-each-ref", "--format=%(refname) %(objectname)") == before


def test_ac455_a_policy_draft_of_another_value_is_refused_and_absent_it_drafts_the_endings(world):
    remote, a = drafted_fixture(world)
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text(encoding="utf-8") + '\n[policy]\ndraft = "some"\n')
    result = world.tessr(a, "setup", "validate", "--worktree", "--json")
    errors = result.error() if isinstance(result.error(), list) else [result.error()]
    assert result.code == 1 and [(error["code"], error["location"]) for error in errors] == [
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#policy.draft")], errors
    head = world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions")
    world.git(a, "checkout", "-q", "--", ".tessera/registries.toml")
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint with no policy.draft")
    assert world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions") != head, "a grant stays immediate"


def test_ac456_a_drafted_name_another_clone_bound_is_a_conflict_at_its_row_and_none_once_granted(world):
    remote, a = drafting(world, "line")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint lexicon, drafted")
    b = second(world, remote)
    ok(world.tessr(b, "mint", "lexicon", "Portal"), "mint Portal in B")
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    found = findings(world, a)
    assert [code for code, _ in found] == ["E-DRAFT-CONFLICT"] and found[0][1].startswith("docs/lexicon.md:"), found
    c = second(world, remote, "c")
    world.git(c, "checkout", "-q", "-b", "work")
    ok(world.tessr(c, "draft", "start"), "draft start in C")
    ok(world.tessr(c, "mint", "lexicon", "Gateway"), "mint Gateway, drafted")
    held = (c / ".tessera/moves").read_bytes()
    ok(world.tessr(c, "draft", "stop"), "the validation in C grants it")
    (c / ".tessera/moves").write_bytes(held)
    assert findings(world, c) == [], "a granted line: the row is that Entry's, in every tree that holds the line"


def test_ac455_another_clones_adoption_at_a_drafted_path_is_a_conflict_and_the_validation_grants_the_line(world):
    remote, a = drafting(world, "line")
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nMine.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    b = second(world, remote)
    write_lf(b / "docs/decisions/notes.md", "# Notes\n\nTheirs.\n")
    ok(world.tessr(b, "adopt", "docs/decisions/notes.md"), "adopt in B")
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    assert findings(world, a) == [("E-DRAFT-CONFLICT", "docs/decisions/notes.md")], findings(world, a)
    c = second(world, remote, "c")
    world.git(c, "checkout", "-q", "-b", "work")
    ok(world.tessr(c, "draft", "start"), "draft start in C")
    write_lf(c / "docs/decisions/plan.md", "# Plan\n\nBody.\n")
    ok(world.tessr(c, "adopt", "docs/decisions/plan.md"), "adopt, drafted")
    held = (c / ".tessera/moves").read_bytes()
    synced = ok(world.tessr(c, "draft", "stop", "--json"), "the validation").json()["sync"]
    (c / ".tessera/moves").write_bytes(held)
    assert findings(world, c) == [], "the line's id is granted: inert, not in conflict"
    (entry,) = [mapping["id"] for mapping in synced["mappings"] if mapping.get("adopt") == "docs/decisions/plan.md"]
    resolved = ok(world.tessr(c, "resolve", entry, "--json"), f"resolve {entry}").json()
    assert (resolved["state"], resolved["path"]) == ("bound", "docs/decisions/plan.md"), resolved


def test_ac455_a_drafted_adoption_in_conflict_is_never_read_as_the_other_entrys_and_its_id_cites_it(world):
    remote, a = drafting(world, "line")
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nMine.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    (line,) = [line for line in moves_lines(a) if line.endswith("\tdocs/decisions/notes.md")]
    provisional = line.split("\t")[1]
    resolved = ok(world.tessr(a, "resolve", provisional, "--json"), "resolve the Provisional id").json()
    assert (resolved["state"], resolved["path"]) == ("draft", "docs/decisions/notes.md"), resolved
    write_lf(a / "docs/cites.md", f"# Cites\n\nSee {provisional}.\n")
    assert findings(world, a) == [], "a Citation of the drafted adoption's id resolves in the drafter's tree"
    b = second(world, remote)
    write_lf(b / "docs/decisions/notes.md", "# Notes\n\nTheirs.\n")
    adopted = ok(world.tessr(b, "adopt", "docs/decisions/notes.md", "--json"), "adopt in B").json()
    entry = adopted["registries"][0]["adopted"][0]["id"]
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    assert findings(world, a) == [("E-DRAFT-CONFLICT", "docs/decisions/notes.md")], findings(world, a)
    world.git(a, "add", "-A")
    assert findings(world, a, "--tree", "staged") == [("E-DRAFT-CONFLICT", "docs/decisions/notes.md")], \
        "the conflict is the one finding at the file, never an Unregistered file"
    theirs = world.tessr(a, "resolve", entry, "--json")
    assert theirs.code == 1 and theirs.error()["code"] == "E-RESOLVE-PENDING", theirs.out
    listed = ok(world.tessr(a, "status", "decisions", "--json"), "status").json()
    (row,) = [item for item in listed["entries"] if item["address"] == entry]
    assert row["state"] == "pending", row


def test_ac456_a_drafted_name_in_conflict_is_never_read_as_the_other_entrys_row(world):
    remote, a = drafting(world, "line")
    named = ok(world.tessr(a, "mint", "lexicon", "Portal", "--json"), "mint lexicon, drafted").json()
    b = second(world, remote)
    entry = ok(world.tessr(b, "mint", "lexicon", "Portal", "--json"), "mint Portal in B").json()["id"]
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    theirs = world.tessr(a, "resolve", entry, "--json")
    assert theirs.code == 1 and theirs.error()["code"] == "E-ENTRY-UNBOUND", theirs.out
    assert [code for code, _ in findings(world, a)] == ["E-DRAFT-CONFLICT"], (named, findings(world, a))


def test_ac455_a_document_at_a_path_named_like_no_other_reads_as_its_own_beside_a_drafted_adoption_in_conflict(world):
    """An Entry recorded at `docs/decisions/.tessera-drafted/notes.md` is bound to its own file, while the drafter's
    `notes.md`, which B adopted meanwhile, is in conflict: B's Entry is pending in A's tree and never read as the
    other file."""
    remote, a = drafted_fixture(world)
    world.git(a, "checkout", "-q", "-b", "work")
    (a / "docs/decisions/.tessera-drafted").mkdir()
    write_lf(a / "docs/decisions/.tessera-drafted/notes.md", "# Kept\n\nA document of its own.\n")
    own = ok(world.tessr(a, "adopt", "docs/decisions/.tessera-drafted/notes.md", "--json"),
             "adopt the document before the draft starts").json()["registries"][0]["adopted"][0]["id"]
    ok(world.tessr(a, "draft", "start"), "draft start")
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nMine.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    b = second(world, remote)
    write_lf(b / "docs/decisions/notes.md", "# Notes\n\nTheirs.\n")
    entry = ok(world.tessr(b, "adopt", "docs/decisions/notes.md", "--json"),
               "adopt in B").json()["registries"][0]["adopted"][0]["id"]
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    assert findings(world, a) == [("E-DRAFT-CONFLICT", "docs/decisions/notes.md")], findings(world, a)
    resolved = ok(world.tessr(a, "resolve", own, "--json"), f"resolve {own}").json()
    assert (resolved["state"], resolved["path"]) == ("bound", "docs/decisions/.tessera-drafted/notes.md"), resolved
    theirs = world.tessr(a, "resolve", entry, "--json")
    assert theirs.code == 1 and theirs.error()["code"] == "E-RESOLVE-PENDING", theirs.out
    listed = ok(world.tessr(a, "status", "decisions", "--json"), "status").json()
    states = {item["address"]: (item["state"], item.get("path")) for item in listed["entries"]}
    assert states[own][0] == "bound" and states[entry][0] == "pending", states
