"""AC-512 and AC-513 (RUL-199, ADR-5.2, ADR-26.2.19): a history read reports at once every number history gave to two
documents, with the Horizon that clears them all, and `tessr setup declare` refuses with them before it writes; a
number declared reused, `--reused` and `[registries.<key>.reused]`, is read from the deletion of its earlier document
on, and an entry that waives nothing is refused `E-HISTORY-REUSED`."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from support.question import at_a_console
from support.world import TESSR_SHIM, command_shim, git_shell, path_first, run_bounded, utc_day, write_lf

CONFIG = ".tessera/registries.toml"
DECLARE = ("setup", "declare", "docs/notes", "--prefix", "NOTE")
A2, B2 = "# NOTE-2 — First\n\nThe first document of two.\n", "# NOTE-2 — Second\n\nAnother document of two.\n"
C2 = "# NOTE-2 — Third\n\nA third document of two.\n"
A5, B5 = "# NOTE-5 — First\n\nThe first document of five.\n", "# NOTE-5 — Second\n\nAnother document of five.\n"
N7 = "# NOTE-7 — Seven\n\nOne document, restored.\n"
N3 = "# NOTE-3 — Three\n\nA document deleted for good.\n"
BASE = [("add 2", {"docs/notes/NOTE-2.md": A2}, ()), ("add 5", {"docs/notes/NOTE-5.md": A5}, ()),
        ("add 7", {"docs/notes/NOTE-7.md": N7}, ()), ("delete 2", {}, ("docs/notes/NOTE-2.md",)),
        ("add 2 again", {"docs/notes/NOTE-2.md": B2}, ()), ("delete 7", {}, ("docs/notes/NOTE-7.md",)),
        ("restore 7", {"docs/notes/NOTE-7.md": N7}, ()), ("delete 5", {}, ("docs/notes/NOTE-5.md",)),
        ("add 5 again", {"docs/notes/NOTE-5.md": B5}, ())]
"""AC-512's history, oldest first: NOTE-2 and NOTE-5 each given to two documents, the deletion of NOTE-5's first the
newest deletion (D5), and NOTE-7 restored with the bytes it had."""


class Fixture:
    def __init__(self, remote: Path, seed: Path, commits: dict[str, str]):
        self.remote, self.seed, self.commits = remote, seed, commits


def history(world, steps=BASE, name: str = "notes") -> Fixture:
    """A remote whose default branch holds no configuration and one first-parent commit per step, `(message,
    written, deleted)`, each committed on a day of its own, so that a finding's two days differ; the commits by
    message."""
    seed = world.repo(f"{name}-seed")
    write_lf(seed / "README.md", "# Notes\n")
    world.commit_all(seed, "readme")
    commits: dict[str, str] = {}
    for message, written, deleted in steps:
        for rel, text in written.items():
            (seed / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(seed / rel, text)
        for rel in deleted:
            world.git(seed, "rm", "-q", rel)
        world.git(seed, "add", "-A")
        day = f"2026-01-{len(commits) + 1:02d}T12:00:00Z"
        committed = run_bounded(["git", "commit", "-q", "-m", message], cwd=seed, capture_output=True, encoding="utf-8",
                                env={**world.env, "GIT_COMMITTER_DATE": day, "GIT_AUTHOR_DATE": day})
        assert committed.returncode == 0, committed.stderr
        commits[message] = world.git(seed, "rev-parse", "HEAD")
    remote = world.bare(f"{name}.git")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return Fixture(remote, seed, commits)


def first_parent_count(world, repo: Path, revisions: str) -> int:
    return int(world.git(repo, "rev-list", "--first-parent", "--count", revisions))


def finding(world, repo: Path, number: int, ended: str, began: str) -> str:
    return (f"tessr: error[E-HISTORY-NUMBER]: NOTE-{number}: docs/notes/NOTE-{number}.md stated {number} until commit "
            f"{ended[:12]} of {utc_day(world, repo, ended)} deleted it, and docs/notes/NOTE-{number}.md, another "
            f"document, states it from commit {began[:12]} of {utc_day(world, repo, began)}; expected one document per "
            f"number in the history from the root, found two.")


def history_line(world, repo: Path, d5: str) -> str:
    read, total = first_parent_count(world, repo, f"{d5}..origin/main"), first_parent_count(world, repo, "origin/main")
    return (f"history: 2 numbers of notes were given to two documents; the horizon that clears them all is {d5[:12]}, "
            f"which leaves {read} of {total} commits read: tessr setup horizon {d5}")


def printed(world, repo: Path, line: str, code: int = 0):
    """A printed command run as a reader pastes it, through a POSIX shell, `tessr` on its PATH as this build."""
    shim = world.root / "printed-bin"
    if not shim.exists():
        command_shim(shim, "tessr", TESSR_SHIM)
    env = {**world.env, "PATH": path_first(shim, world.env["PATH"])}
    ran = run_bounded([git_shell("sh"), "-c", line], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == code, f"{line}: exit {ran.returncode}, expected {code}\n{ran.stdout}\n{ran.stderr}"
    return ran


def last_next(text: str) -> str:
    return [line for line in text.splitlines() if line.startswith("next: ")][-1][len("next: "):]


def landed_and_initialised(world, repo: Path, declared: str) -> None:
    """The declaration's `next:` run as printed up to its first step past the landing, then `tessr init`, which creates
    the Ledger (AC-513)."""
    printed(world, repo, last_next(declared).split("; then")[0])
    printed(world, repo, "tessr init")


def configuration_by_hand(world, repo: Path, extra: str = "") -> None:
    """The declaration of `notes` written by hand, as `setup declare` writes it, `extra` after it, and the hooks."""
    planned = world.tessr(repo, *DECLARE, "--reused", "NOTE-2", "--reused", "NOTE-5", "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    text = "".join(line[1:] + "\n" for line in planned.json()["diff"].splitlines()
                   if line.startswith("+") and not line.startswith("+++"))
    text = text.split("\n[registries.notes.reused]\n")[0] + "\n"
    (repo / ".tessera").mkdir(exist_ok=True)
    write_lf(repo / CONFIG, text + extra)
    hooked = world.tessr(repo, "setup", "hooks")
    assert hooked.code == 0, hooked.out + hooked.err


def asks_nothing(result) -> None:
    """Neither the refusal that asks for a word nor the question, in any form, is in what `result` printed."""
    said = result.out + result.err
    assert not any(words in said for words in ("E-ALLOC-ABSENT", "would ask: ", "[y/N]")), said


def landed_past_the_hook(world, repo: Path, message: str = "declare notes") -> None:
    """The working tree's configuration committed as a clone without the hook commits it, and pushed."""
    hook = repo / ".git/hooks/pre-commit"
    if hook.exists():
        hook.unlink()
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "main")


def test_ac512_setup_declare_refuses_every_number_given_to_two_documents_at_once_and_writes_nothing(world):
    fixture = history(world)
    clone = world.clone(fixture.remote, "declaring")
    c = fixture.commits
    expected = [finding(world, clone, 2, c["delete 2"], c["add 2 again"]),
                "  next: tessr setup declare docs/notes --prefix NOTE --reused NOTE-2 --reused NOTE-5",
                finding(world, clone, 5, c["delete 5"], c["add 5 again"]),
                "  next: tessr setup declare docs/notes --prefix NOTE --reused NOTE-2 --reused NOTE-5",
                history_line(world, clone, c["delete 5"])]
    runs = []
    for plan in ((), ("--plan",), (), ("--plan",)):
        refused = world.tessr(clone, *DECLARE, *plan)
        assert refused.code == 1, (f"setup declare {' '.join(plan)} over two numbers given to two documents must "
                                   f"refuse with exit 1\n{refused.out}{refused.err}")
        assert refused.err.splitlines() == expected, (
            f"setup declare {' '.join(plan)} must print every number at once, NOTE-2 then NOTE-5 and none for NOTE-7, "
            f"then the history line\nexpected:\n" + "\n".join(expected) + f"\nfound:\n{refused.err}")
        assert not (clone / ".tessera").exists(), f"setup declare {' '.join(plan)} refused and wrote a file"
        runs.append((refused.out, refused.err))
    assert runs[0] == runs[2] and runs[1] == runs[3], runs
    answered = world.tessr(clone, *DECLARE, "--json")
    assert answered.code == 1, answered.out + answered.err
    data = answered.json()
    assert [error["code"] for error in data["error"]] == ["E-HISTORY-NUMBER", "E-HISTORY-NUMBER"], data
    day = {commit: utc_day(world, clone, commit) for commit in c.values()}
    assert data["history"] == {
        "numbers": [{"id": "NOTE-2", "paths": ["docs/notes/NOTE-2.md", "docs/notes/NOTE-2.md"],
                     "commits": [c["delete 2"], c["add 2 again"]], "days": [day[c["delete 2"]], day[c["add 2 again"]]]},
                    {"id": "NOTE-5", "paths": ["docs/notes/NOTE-5.md", "docs/notes/NOTE-5.md"],
                     "commits": [c["delete 5"], c["add 5 again"]], "days": [day[c["delete 5"]], day[c["add 5 again"]]]}],
        "horizon": c["delete 5"], "read": first_parent_count(world, clone, f"{c['delete 5']}..origin/main"),
        "commits": first_parent_count(world, clone, "origin/main")}, data["history"]
    assert data["history"]["read"] == 1 and data["history"]["commits"] == 10, data["history"]


def test_ac512_a_configuration_committed_by_hand_is_refused_once_by_the_hook_then_by_adopt_and_converge(world):
    fixture = history(world)
    world.owned.discard(fixture.remote)  # no word is given: a Ledger that could not start is refused for that first
    clone = world.clone(fixture.remote, "by-hand")
    c = fixture.commits
    configuration_by_hand(world, clone)
    assert "reused" not in (clone / CONFIG).read_text("utf-8")
    world.git(clone, "add", "-A")
    hooked = printed(world, clone, 'git commit -q -m "declare notes"', code=1)
    said = hooked.stdout + hooked.stderr
    assert said.count("E-CHECK-LEDGER") == 1, f"the commit hook must refuse once\n{said}"
    for number, ended, began in ((2, "delete 2", "add 2 again"), (5, "delete 5", "add 5 again")):
        assert (f"E-HISTORY-NUMBER at NOTE-{number}: docs/notes/NOTE-{number}.md stated {number} until commit "
                f"{c[ended][:12]} of {utc_day(world, clone, c[ended])} deleted it") in said, said
        assert f"states it from commit {c[began][:12]}" in said, said
    assert history_line(world, clone, c["delete 5"]) in said.splitlines(), said
    landed_past_the_hook(world, clone)
    expected = [finding(world, clone, 2, c["delete 2"], c["add 2 again"]),
                f"  next: move the horizon past the deletion: tessr setup horizon {c['delete 2']}",
                finding(world, clone, 5, c["delete 5"], c["add 5 again"]),
                f"  next: move the horizon past the deletion: tessr setup horizon {c['delete 5']}",
                history_line(world, clone, c["delete 5"])]
    for command in (("adopt", "docs/notes", "--plan"), ("setup", "converge", "--plan"), ("adopt", "docs/notes", "--plan")):
        refused = world.tessr(clone, *command)
        assert refused.code == 1, refused.out + refused.err
        asks_nothing(refused)
        lines = [line for line in refused.err.splitlines() if not line.startswith("tessr: error[E-") or
                 "E-HISTORY-NUMBER" in line]
        assert [line.replace("while converging registry notes (not among your arguments): ", "") for line in lines] \
            == expected, f"tessr {' '.join(command)}\n{refused.err}"
    assert "refs/tessera/alloc/notes" not in world.remote_refs(fixture.remote), world.remote_refs(fixture.remote)
    assert not world.git(clone, "for-each-ref", "refs/tessera/alloc/notes"), "a Ledger was written"


def declared_with_reused(world, fixture: Fixture, name: str, *given: str) -> Path:
    clone = world.clone(fixture.remote, name)
    declared = world.tessr(clone, *DECLARE, *given)
    assert declared.code == 0, declared.out + declared.err
    return clone


def reused_table(repo: Path) -> dict[str, str]:
    return tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["notes"].get("reused", {})


def ledger_rows(world, fixture: Fixture) -> list[list[str]]:
    text = world.git(fixture.remote, "cat-file", "-p", "refs/tessera/alloc/notes:entries")
    return [line.split("\t") for line in text.splitlines() if line]


def test_ac513_reused_writes_the_table_and_its_next_lands_and_init_adopts_every_number(world):
    fixture = history(world)
    c = fixture.commits
    clone = declared_with_reused(world, fixture, "reused", "--reused", "NOTE-2", "--reused", "NOTE-5")
    assert reused_table(clone) == {"2": c["delete 2"], "5": c["delete 5"]}, (clone / CONFIG).read_text("utf-8")
    declared = world.tessr(clone, *DECLARE, "--reused", "NOTE-2", "--reused", "NOTE-5")
    assert declared.code == 1, "a second declaration of notes is refused as known"
    partly = world.clone(fixture.remote, "partly")
    refused = world.tessr(partly, *DECLARE, "--reused", "NOTE-2")
    assert refused.code == 1 and not (partly / ".tessera").exists(), refused.out + refused.err
    assert refused.err.splitlines() == [
        finding(world, partly, 5, c["delete 5"], c["add 5 again"]),
        "  next: tessr setup declare docs/notes --prefix NOTE --reused NOTE-2 --reused NOTE-5",
        f"history: 1 number of notes was given to two documents; the horizon that clears it is {c['delete 5'][:12]}, "
        f"which leaves 1 of 10 commits read: tessr setup horizon {c['delete 5']}"], (
        f"a number named by a finding and by no --reused keeps the refusal, its next: naming every --reused\n"
        f"{refused.err}")
    padded = world.tessr(world.clone(fixture.remote, "padded"), *DECLARE, "--reused", "NOTE-02", "--reused", "NOTE-05",
                         "--plan", "--json")
    assert padded.code == 0, padded.out + padded.err
    assert (f'+2 = "{c["delete 2"]}"' in padded.json()["diff"].splitlines()
            and f'+5 = "{c["delete 5"]}"' in padded.json()["diff"].splitlines()), padded.json()["diff"]
    first = world.clone(fixture.remote, "landing")
    said = world.tessr(first, *DECLARE, "--reused", "NOTE-2", "--reused", "NOTE-5")
    assert said.code == 0, said.out + said.err
    landed_and_initialised(world, first, said.out)
    tree = {number: world.git(first, "rev-parse", f"origin/main:docs/notes/NOTE-{number}.md") for number in (2, 5, 7)}
    rows = ledger_rows(world, fixture)
    assert [(row[0], row[1], row[2], row[3]) for row in rows] == [
        ("2", "active", "NOTE-2.md", tree[2]), ("5", "active", "NOTE-5.md", tree[5]),
        ("7", "active", "NOTE-7.md", tree[7])], rows
    op = world.git(fixture.remote, "cat-file", "-p", "refs/tessera/alloc/notes:op")
    assert "remove" not in op, op
    checked = world.tessr(first, "check")
    assert checked.code == 0, checked.out + checked.err


def test_ac513_a_number_deleted_before_both_deletions_is_recorded_removed(world):
    steps = [("add 3", {"docs/notes/NOTE-3.md": N3}, ()), ("delete 3", {}, ("docs/notes/NOTE-3.md",)), *BASE]
    fixture = history(world, steps, "three")
    first = world.clone(fixture.remote, "three-landing")
    said = world.tessr(first, *DECLARE, "--reused", "NOTE-2", "--reused", "NOTE-5")
    assert said.code == 0, said.out + said.err
    landed_and_initialised(world, first, said.out)
    rows = ledger_rows(world, fixture)
    assert [(row[0], row[1]) for row in rows] == [("2", "active"), ("3", "removed"), ("5", "active"), ("7", "active")], \
        rows


def test_ac513_reused_naming_a_number_of_one_document_or_of_none_is_refused_and_writes_nothing(world):
    fixture = history(world)
    clone = world.clone(fixture.remote, "one-document")
    for given in ("NOTE-7", "NOTE-9"):
        refused = world.tessr(clone, *DECLARE, "--reused", "NOTE-2", "--reused", "NOTE-5", "--reused", given)
        assert refused.code == 1, refused.out + refused.err
        number = given.split("-")[1]
        assert refused.err.splitlines()[0] == (
            f"tessr: error[E-HISTORY-REUSED]: {given}: the history read gives {number} to one document; expected a "
            f"number E-HISTORY-NUMBER names, found {given}."), refused.err
        assert not (clone / ".tessera").exists(), refused.err


def test_ac513_reused_of_one_document_names_the_command_with_exactly_the_numbers_given_to_two_and_it_runs(world):
    fixture = history(world)
    clone = world.clone(fixture.remote, "one-document-next")
    named = "tessr setup declare docs/notes --prefix NOTE --reused NOTE-2 --reused NOTE-5"
    for given in ("NOTE-7", "NOTE-9"):
        refused = world.tessr(clone, *DECLARE, "--reused", "NOTE-2", "--reused", given, "--reused", "NOTE-5")
        assert refused.code == 1, refused.out + refused.err
        assert refused.err.splitlines()[1] == f"  next: {named}", (
            f"E-HISTORY-REUSED's next: must be the command as typed with --reused for exactly the numbers the read "
            f"gives to two documents, ascending, and for {given} none\n{refused.err}")
    landed = printed(world, clone, named)
    assert reused_table(clone) == {"2": fixture.commits["delete 2"], "5": fixture.commits["delete 5"]}, landed.stdout
    clean = history(world, [("add 7", {"docs/notes/NOTE-7.md": N7}, ())], "single")
    alone = world.clone(clean.remote, "single-next")
    refused = world.tessr(alone, *DECLARE, "--reused", "NOTE-7")
    assert refused.code == 1, refused.out + refused.err
    assert refused.err.splitlines()[1] == "  next: tessr setup declare docs/notes --prefix NOTE", (
        f"with no number given to two documents, the next: is the command as typed with no --reused\n{refused.err}")
    printed(world, alone, "tessr setup declare docs/notes --prefix NOTE")
    assert reused_table(alone) == {}, (alone / CONFIG).read_text("utf-8")


def test_ac513_reused_that_is_no_id_of_the_registry_is_a_usage_error_naming_the_command_less_it(world):
    fixture = history(world)
    clone = world.clone(fixture.remote, "foreign")
    kept = "tessr setup declare docs/notes --prefix NOTE --reused NOTE-5"
    for given in ("SE-2", "NOTE2"):
        refused = world.tessr(clone, *DECLARE, "--reused", given, "--reused", "NOTE-5")
        assert refused.code == 1, refused.out + refused.err
        assert refused.err.splitlines() == [
            f'tessr: error[E-CLI-USAGE]: tessr setup declare --reused: --reused takes an id of the registry notes; '
            f'expected NOTE-<n>, found "{given}".', f"  next: {kept}"], (
            f"--reused {given} is refused before the history read, its next: the command as typed less it\n"
            f"{refused.err}")
        assert not (clone / ".tessera").exists(), refused.err
    two = world.tessr(clone, *DECLARE, "--reused", "SE-2", "--reused", "NOTE-5", "--reused", "XX-9")
    assert [line for line in two.err.splitlines() if line.startswith("  next: ")] == [f"  next: {kept}"] * 2, two.err
    other = world.tessr(clone, *DECLARE, "--history", "docs/notes/NOTE-7.md", "--reused", "NOTE2", "--reused", "NOTE-5")
    assert other.err.splitlines()[-1] == (
        "  next: tessr setup declare docs/notes --prefix NOTE --history docs/notes/NOTE-7.md --reused NOTE-5"), (
        f"every other option is kept as typed\n{other.err}")
    ran = printed(world, clone, kept, code=1)
    c = fixture.commits
    assert ran.stderr.splitlines()[:2] == [
        finding(world, clone, 2, c["delete 2"], c["add 2 again"]),
        "  next: tessr setup declare docs/notes --prefix NOTE --reused NOTE-2 --reused NOTE-5"], ran.stderr


def test_a_ledger_that_could_not_start_is_asked_about_by_no_convergence_and_noticed_by_init(world):
    # refs: AC-draft-ac9003-1
    """On AC-512's variant landed past the hook: a word that leads to a refusal is not worth asking for (ADR-2.2)."""
    fixture = history(world)
    world.owned.discard(fixture.remote)
    clone = world.clone(fixture.remote, "by-hand")
    c = fixture.commits
    configuration_by_hand(world, clone)
    landed_past_the_hook(world, clone)
    refused = at_a_console(world, clone, "setup", "converge", typed="y\n")
    asks_nothing(refused)
    first, second = finding(world, clone, 2, c["delete 2"], c["add 2 again"]), finding(world, clone, 5, c["delete 5"],
                                                                                     c["add 5 again"])
    assert refused.code == 1 and {first, second} <= set(refused.err.splitlines()), refused.out + refused.err
    initialised = at_a_console(world, clone, "init", typed="y\n")
    said = initialised.out + initialised.err
    asks_nothing(initialised)
    told = [line for line in said.splitlines() if "notice[ledger]" in line]
    assert initialised.code == 0 and len(told) == 1, said
    assert first.partition("]: ")[2].partition(";")[0] in told[0], said
    assert "refs/tessera/alloc/notes" not in world.remote_refs(fixture.remote), world.remote_refs(fixture.remote)
    assert not world.git(clone, "for-each-ref", "refs/tessera/alloc/notes"), "a Ledger was written"


def hand_table(world, fixture: Fixture, name: str, table: dict[int, str], horizon: str | None = None) -> Path:
    """A clone whose configuration, written by hand and landed past the hook, declares `notes` with `table` as its
    reused table and, given, the horizon."""
    clone = world.clone(fixture.remote, name)
    extra = "".join(f'{number} = "{commit}"\n' for number, commit in table.items())
    configuration_by_hand(world, clone, ("\n[registries.notes.reused]\n" + extra if table else "")
                          + (f'\n[horizon]\nstart = "{horizon}"\n' if horizon is not None else ""))
    return clone


def test_ac513_a_table_naming_a_commit_that_deletes_no_file_stating_its_number_is_refused_wherever_the_read_runs(
        world):
    fixture = history(world)
    world.owned.discard(fixture.remote)  # no word is given
    c = fixture.commits
    side = fixture.seed
    world.git(side, "checkout", "-q", "-b", "side")
    world.git(side, "rm", "-q", "docs/notes/NOTE-5.md")
    merged = world.commit_all(side, "delete 5 on a branch")
    write_lf(side / "docs/notes/NOTE-5.md", B5 + "\nWritten again on a branch.\n")
    world.commit_all(side, "add 5 on a branch")
    world.git(side, "checkout", "-q", "main")
    world.git(side, "merge", "-q", "--no-ff", "-m", "merge the branch", "side")
    world.git(side, "push", "-q", "origin", "main")
    for name, wrong in (("no-deletion", c["add 2"]), ("merged", merged)):
        clone = hand_table(world, fixture, name, {2: c["delete 2"], 5: wrong})
        where = f"{CONFIG}#registries.notes.reused.5"
        line = (f"tessr: error[E-HISTORY-REUSED]: {where}: NOTE-5: commit {wrong[:12]} deletes no file that states 5; "
                f"expected the commit that deleted the number's earlier document, found {wrong[:12]}.")
        world.git(clone, "add", "-A")
        hooked = printed(world, clone, 'git commit -q -m "declare notes"', code=1)
        assert "E-CHECK-LEDGER" in hooked.stdout + hooked.stderr, hooked.stdout + hooked.stderr
        assert f"E-HISTORY-REUSED at {where}: NOTE-5: commit {wrong[:12]}" in hooked.stdout + hooked.stderr, \
            hooked.stdout + hooked.stderr
        landed_past_the_hook(world, clone)
        for command in (("adopt", "docs/notes", "--plan"), ("setup", "converge")):
            refused = world.tessr(clone, *command)
            assert refused.code == 1, refused.out + refused.err
            asks_nothing(refused)
            lines = refused.err.splitlines()
            assert line in lines, f"tessr {' '.join(command)}\n{refused.err}"
            assert lines[lines.index(line) + 1] == (
                f'  next: set registries.notes.reused.5 = "{c["delete 5"]}", the commit that deleted its earlier '
                "document"), refused.err
        assert not world.git(clone, "for-each-ref", "refs/tessera/alloc/notes"), "a Ledger was written"
        world.git(clone, "reset", "-q", "--hard", "HEAD~1")
        world.git(clone, "push", "-q", "-f", "origin", "main")


def test_ac513_a_number_reused_twice_is_read_from_its_last_deletion(world):
    steps = [*BASE, ("delete 2 again", {}, ("docs/notes/NOTE-2.md",)), ("add 2 a third time", {"docs/notes/NOTE-2.md": C2}, ())]
    fixture = history(world, steps, "twice")
    c = fixture.commits
    planned = world.tessr(world.clone(fixture.remote, "twice-plan"), *DECLARE, "--plan")
    assert finding(world, fixture.seed, 2, c["delete 2 again"], c["add 2 a third time"]) in planned.err.splitlines(), \
        planned.err
    early = hand_table(world, fixture, "twice-early", {2: c["delete 2"], 5: c["delete 5"].upper()})
    landed_past_the_hook(world, early)
    refused = world.tessr(early, "setup", "converge")
    assert refused.code == 1, refused.out + refused.err
    assert finding(world, early, 2, c["delete 2 again"], c["add 2 a third time"]) in refused.err.splitlines(), refused.err
    assert "E-HISTORY-NUMBER]: NOTE-5" not in refused.err and "E-HISTORY-REUSED" not in refused.err, (
        f"a table's commit written in capitals names the same commit\n{refused.err}")
    world.git(early, "reset", "-q", "--hard", "HEAD~1")
    world.git(early, "push", "-q", "-f", "origin", "main")
    late = declared_with_reused(world, fixture, "twice-late", "--reused", "NOTE-2", "--reused", "NOTE-5")
    assert reused_table(late)["2"] == c["delete 2 again"], (late / CONFIG).read_text("utf-8")
    landed_past_the_hook(world, late)
    converged = world.tessr(late, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    rows = ledger_rows(world, fixture)
    assert [(row[0], row[1], row[2]) for row in rows] == [("2", "active", "NOTE-2.md"), ("5", "active", "NOTE-5.md"),
                                                          ("7", "active", "NOTE-7.md")], rows


def test_ac513_an_entry_at_the_horizon_is_read_by_nothing_and_refused_by_nothing(world):
    fixture = history(world)
    c = fixture.commits
    clone = hand_table(world, fixture, "horizon", {5: c["delete 5"]}, c["delete 5"])
    world.git(clone, "add", "-A")
    printed(world, clone, 'git commit -q -m "declare notes"')
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    assert [row[0] for row in ledger_rows(world, fixture)] == ["2", "5", "7"]


def test_ac513_a_reused_table_is_refused_on_a_file_registry_and_its_keys_and_values_by_the_schema(world):
    fixture = history(world)
    clone = world.clone(fixture.remote, "schema")
    configuration_by_hand(world, clone)
    base = (clone / CONFIG).read_text("utf-8")
    cases = [
        ('\n[registries.notes.reused]\n0 = "' + "a" * 40 + '"\n', "E-CONFIG-SCHEMA"),
        ('\n[registries.notes.reused]\nfive = "' + "a" * 40 + '"\n', "E-CONFIG-SCHEMA"),
        ('\n[registries.notes.reused]\n5 = "' + "a" * 39 + '"\n', "E-CONFIG-SCHEMA"),
        ('\n[registries.notes.reused]\n5 = "' + "g" * 40 + '"\n', "E-CONFIG-SCHEMA"),
        ('\n[registries.log]\nprefix = "LOG"\ntitle = "Log"\ncounter_start = 1\n\n[registries.log.storage]\n'
         'kind = "file"\npath = "docs/log.md"\n\n[registries.log.rows]\non = "heading"\nlevel = 2\n\n'
         '[registries.log.reused]\n5 = "' + "a" * 40 + '"\n', "E-CONFIG-SEMANTIC"),
    ]
    for added, code in cases:
        write_lf(clone / CONFIG, base + added)
        validated = world.tessr(clone, "setup", "validate", "--worktree", "--json")
        assert validated.code == 1, added + validated.out + validated.err
        codes = [error["code"] for error in validated.json()["error"]] if isinstance(validated.json()["error"], list) \
            else [validated.json()["error"]["code"]]
        assert codes == [code], f"{added}\n{validated.out}"
        assert any("reused" in (error["location"]) for error in (validated.json()["error"]
                   if isinstance(validated.json()["error"], list) else [validated.json()["error"]])), validated.out
    write_lf(clone / CONFIG, base + '\n[registries.notes.reused]\n5 = "' + "A" * 40 + '"\n')
    assert world.tessr(clone, "setup", "validate", "--worktree").code == 0


def ledger_files(world, fixture: Fixture) -> dict[str, str]:
    """Every file of the remote's `notes` Ledger, each day written `<day>`."""
    names = world.git(fixture.remote, "ls-tree", "-r", "--name-only", "refs/tessera/alloc/notes").splitlines()
    return {name: re.sub(r"\d{4}-\d\d-\d\d", "<day>",
                         world.git(fixture.remote, "cat-file", "-p", f"refs/tessera/alloc/notes:{name}"))
            for name in names}


def test_ac513_the_ledger_is_that_of_a_history_that_never_held_the_earlier_documents(world):
    reused = history(world, name="earlier")
    first = world.clone(reused.remote, "earlier-landing")
    said = world.tessr(first, *DECLARE, "--reused", "NOTE-2", "--reused", "NOTE-5")
    assert said.code == 0, said.out + said.err
    landed_and_initialised(world, first, said.out)
    clean = history(world, [("add 7", {"docs/notes/NOTE-7.md": N7}, ()), ("delete 7", {}, ("docs/notes/NOTE-7.md",)),
                            ("restore 7", {"docs/notes/NOTE-7.md": N7}, ()),
                            ("add 2", {"docs/notes/NOTE-2.md": B2}, ()), ("add 5", {"docs/notes/NOTE-5.md": B5}, ())],
                    "clean")
    other = world.clone(clean.remote, "clean-landing")
    said = world.tessr(other, *DECLARE)
    assert said.code == 0, said.out + said.err
    landed_and_initialised(world, other, said.out)
    assert ledger_files(world, reused) == ledger_files(world, clean), (ledger_files(world, reused),
                                                                       ledger_files(world, clean))
