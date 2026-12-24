"""AC-265: `tessr status` prints its head, a padded registries table with titles, and short notices.

The layout is the CLI's: the engine answers `GET /v1/status` with JSON and `cli.py` renders it, so the text is proved
here, through the CLI a reader runs, on a real remote and clone (`support.status`). The one fact the layout needs from
the engine, each row's `title`, is proved here too, beside the text that prints it, from the same fixture: a second
fixture in `tests/engine/` would prove the same row twice.

Every expected output is written out literally, as AC-265 prints it, never computed by the rule it tests:
a rendering and its oracle computed by one rule agree when both are wrong. `<C12>` is the one value read at run time,
the default branch's commit, which no fixture can fix in advance."""

from __future__ import annotations

import re

import pytest

from support.status import configuration, land, ok, status_fixture
from support.view import grant, refreshed_clone, seeded
from support.world import FETCH_LEDGERS, run_bounded, write_lf


def text(world, clone) -> str:
    """`tessr status --color=never`, its standard output, after asserting exit 0 and nothing on standard error."""
    result = ok(world.tessr(clone, "status", "--color=never"), "status --color=never")
    assert result.err == "", f"status wrote on standard error:\n{result.err}"
    return result.out


def head(world, clone) -> str:
    """C's first 12 hex digits, C the default branch's commit as the clone last fetched it."""
    return world.git(clone, "rev-parse", "refs/remotes/origin/main")[:12]


def nine_lines(c12: str) -> str:
    return (
        "mode: remote (origin)\n"
        f"configuration: default branch at {c12}\n"
        "drafting: off\n"
        "registries:\n"
        "  KEY      PREFIX  COUNTER  PATH             TITLE\n"
        "  adr      ADR           2  docs/adr         Architecture decision records\n"
        "  tasks    TASK         12  docs/tasks.md    Tasks\n"
        "global registry:\n"
        "  lexicon  TERM          3  docs/lexicon.md  Names\n")


# -- the fixture's nine lines -----------------------------------------------------------------------------------

def test_ac265_status_prints_exactly_nine_lines_on_the_fixture(world):
    """The whole output, byte for byte: the mode, the configuration line second, the labelled table padded to its
    widest cells with two spaces between columns, `COUNTER` right-aligned, `TITLE` last and unpadded, the Global
    registry's row in its own block aligned with the others, its title the default "Names"."""
    _, clone = status_fixture(world)
    printed = text(world, clone)
    assert printed == nine_lines(head(world, clone)), f"status printed:\n{printed}"
    assert "\t" not in printed and not any(line.endswith(" ") for line in printed.split("\n")), repr(printed)


def test_ac265_the_configuration_line_is_checks_byte_for_byte(world):
    """The second line is the line every verb prints (UGD-7.1): one string, never two renderings that agree today."""
    _, clone = status_fixture(world)
    checked = ok(world.tessr(clone, "check", "--tree", "staged", "--color=never", "--verbose"), "check --tree staged")
    configured = [line for line in checked.out.split("\n") if line.startswith("configuration: ")]
    assert len(configured) == 1, f"check printed {len(configured)} configuration lines:\n{checked.out}"
    assert text(world, clone).split("\n")[1] == configured[0], (text(world, clone), checked.out)


def test_ac265_json_gives_each_row_its_title(world):
    """`--json` carries the title the text prints: the declared one for each Registry, the default for the Global
    registry declared with no `title` key."""
    _, clone = status_fixture(world)
    rows = ok(world.tessr(clone, "status", "--json"), "status --json").json()["registries"]
    assert [(row["registry"], row["title"], row.get("global", False)) for row in rows] == [
        ("adr", "Architecture decision records", False), ("tasks", "Tasks", False), ("lexicon", "Names", True)], rows


def test_ac265_two_clones_at_one_commit_print_byte_identical_status(world):
    """A second clone of the same remote, at another absolute path, its Ledger heads fetched by git alone: the same
    C and the same heads give the same bytes, the clone's path, id and high-water mark reaching none of them."""
    remote, clone = status_fixture(world)
    other = world.root / "elsewhere" / "second"
    other.parent.mkdir()
    world.git(world.root, "clone", "-q", str(remote), str(other))
    world.git(other, "fetch", "-q", "origin", *FETCH_LEDGERS)
    assert text(world, other) == text(world, clone) == nine_lines(head(world, clone))


# -- each change made alone --------------------------------------------------------------------------------------

def test_ac265_a_pending_provisional_id_adds_a_right_aligned_pending_column(world):
    """The remote made unreachable, the mint `--provisional`. `status` reads no remote."""
    _, clone = status_fixture(world)
    world.git(clone, "remote", "set-url", "origin", str(world.root / "unreachable.git"))
    ok(world.tessr(clone, "mint", "tasks", "Waiting", "--provisional"), "mint tasks --provisional")
    payload = ok(world.tessr(clone, "status", "--json"), "status --json").json()
    assert [row["provisional_pending"] for row in payload["registries"]] == [0, 1, 0], payload["registries"]
    assert text(world, clone) == (
        "mode: remote (origin)\n"
        f"configuration: default branch at {head(world, clone)}\n"
        "drafting: off\n"
        "registries:\n"
        "  KEY      PREFIX  COUNTER  PENDING  PATH             TITLE\n"
        "  adr      ADR           2        0  docs/adr         Architecture decision records\n"
        "  tasks    TASK         12        1  docs/tasks.md    Tasks\n"
        "global registry:\n"
        "  lexicon  TERM          3        0  docs/lexicon.md  Names\n")


def test_ac265_a_registry_with_no_ledger_in_the_view_reads_its_initialisations_counter(world):
    """AC-265 as amended on 2026-12-08 (ADR-26.2.4): the tasks Ledger shows the ledgers were fetched, so `adr`'s
    absent Ledger is read as its projection, its counter the one its first convergence would write. ADR-2 landed after
    `adr` was declared, so the notice of AC-460 says once that this answer reads the files alone."""
    _, clone = status_fixture(world)
    world.unseen(clone, "adr")
    assert text(world, clone) == nine_lines(head(world, clone)).replace(
        "Tasks\n", "Tasks\n  adr absent, judged as its initialisation\n") + (
        "tessr: notice[ledger]: adr: origin holds no ledger of adr, though ADR-2 landed after its declaration: this "
        "answer reads the files alone, where a retired entry reads as bound\n  next: tessr explain E-ALLOC-ABSENT\n")


def test_ac265_a_registry_whose_initialisation_does_not_decide_reads_a_dash(world):
    """ADR-2 landed after `adr` was declared, so the last line is the route to the ledgers, not a convergence
    (ADR-2.2: where the initialisation does not decide the tree, `E-ALLOC-ABSENT`'s `next:`)."""
    _, clone = status_fixture(world)
    write_lf(clone / "docs/adr/draft.md", "# A draft\n\nNo number.\n")
    land(world, clone, "a draft")
    world.unseen(clone, "adr")
    shown = text(world, clone)
    expected = nine_lines(head(world, clone)).replace(
        "  adr      ADR           2  docs/adr", "  adr      ADR           -  docs/adr")
    assert shown.startswith(expected), f"actual:\n{shown}expected to start with:\n{expected}"
    assert shown.splitlines()[-1] == (
        "next: git remote rename origin fork && git remote add origin <the URL of the repository you forked> && git fetch "
        "origin && git remote set-head origin --auto && tessr system fetch"), shown


def test_ac265_with_no_global_registry_its_block_is_absent_and_the_columns_narrow(world):
    """`KEY` and `PATH` narrow to their widest remaining cells, `tasks` and `docs/tasks.md`: the Global registry's
    row sized them, and a row no longer printed sizes nothing. What follows the table, the line naming the ledger the
    Global registry left, is not this criterion's."""
    _, clone = status_fixture(world)
    write_lf(clone / ".tessera/registries.toml", configuration(with_global=False))
    c12 = land(world, clone, "no [global]")[:12]
    lines = text(world, clone).split("\n")
    assert lines[:7] == [
        "mode: remote (origin)",
        f"configuration: default branch at {c12}",
        "drafting: off",
        "registries:",
        "  KEY    PREFIX  COUNTER  PATH           TITLE",
        "  adr    ADR           2  docs/adr       Architecture decision records",
        "  tasks  TASK         12  docs/tasks.md  Tasks"], lines
    assert "global registry:" not in lines and not any(line.startswith("  lexicon") for line in lines), lines


def in_local_mode(world) -> tuple:
    """The fixture's clone switched to Local mode, and the head it saw of each Ledger: it holds their marks and no
    Ledger of its own (AC-draft-ac9003-2)."""
    remote, clone = status_fixture(world)
    write_lf(clone / ".tessera/registries.toml", configuration(remote=""))
    world.commit_all(clone, "Local mode")
    return clone, {ref.rpartition("/")[2]: seen for ref, seen in world.remote_refs(remote, "refs/tessera/alloc/").items()}


def test_ac265_local_mode_reads_mode_local(world):
    clone, seen = in_local_mode(world)
    lines = text(world, clone).split("\n")
    assert lines[0] == "mode: local", lines
    assert lines[2:5] == ["drafting: off", "registries:", "  KEY      PREFIX  COUNTER  PATH             TITLE"], lines
    assert [line.split()[:3] for line in (*lines[5:7], lines[8])] == [
        ["adr", "ADR", "-"], ["tasks", "TASK", "-"], ["lexicon", "TERM", "-"]], lines
    assert "absent" not in "\n".join(lines)
    assert lines[-2:] == ["next: git fetch origin refs/tessera/alloc/adr:refs/tessera/alloc/adr", ""], lines


def test_ac265_floor_resets_add_epoch_and_resets_columns(world):
    """In Local mode, once each Ledger is restored by the command `status` names, `adr` reset with its floor raised, so
    that the reset is not empty: `EPOCH`, right-aligned, then `RESETS`, left-aligned, stand between `COUNTER` and `PATH`,
    and no `PENDING`; a second reset lists both epochs, every other cell as before."""
    clone, seen = in_local_mode(world)
    for key in sorted(seen):
        said = text(world, clone).splitlines()[-1]
        assert said == f"next: git fetch origin refs/tessera/alloc/{key}:refs/tessera/alloc/{key}", said
        world.git(clone, *said.removeprefix("next: git ").split())
    c12 = world.git(clone, "rev-parse", "main")[:12]
    head_lines = f"mode: local\nconfiguration: default branch at {c12}\ndrafting: off\nregistries:\n"
    assert text(world, clone) == head_lines + (
        "  KEY      PREFIX  COUNTER  PATH             TITLE\n"
        "  adr      ADR           2  docs/adr         Architecture decision records\n"
        "  tasks    TASK         12  docs/tasks.md    Tasks\n"
        "global registry:\n"
        "  lexicon  TERM          3  docs/lexicon.md  Names\n")
    for floor, epoch, resets in ((10, 1, "1   "), (20, 2, "1, 2")):
        plan = ok(world.tessr(clone, "ledger", "reset", "adr", "--floor", str(floor), "--plan", "--json"), "reset --plan").json()
        ok(world.tessr(clone, "ledger", "reset", "adr", "--floor", str(floor), "--confirm", "adr", "--digest", plan["digest"]),
           f"reset adr --floor {floor}")
        assert text(world, clone) == head_lines + (
            "  KEY      PREFIX  COUNTER  EPOCH  RESETS  PATH             TITLE\n"
            f"  adr      ADR          {floor}      {epoch}  {resets}    docs/adr         Architecture decision records\n"
            "  tasks    TASK         12      0  -       docs/tasks.md    Tasks\n"
            "global registry:\n"
            "  lexicon  TERM          3      0  -       docs/lexicon.md  Names\n")


def _owned(tasks: str, lacking: set[int]) -> str:
    """`docs/tasks.md` with an `Owner` field under every row but those of `lacking`."""
    return re.sub(r"^(## TASK-(\d+) — [^\n]*\n)",
                  lambda match: match[1] if int(match[2]) in lacking else match[1] + "\n**Owner:** Ana\n",
                  tasks, flags=re.M)


@pytest.mark.parametrize("lacking, finding", [
    pytest.param({3, 7}, "2 grandfathered entries would be refused", id="plural"),
    pytest.param({7}, "1 grandfathered entry would be refused", id="singular"),
])
def test_ac265_a_shape_notice_is_two_more_lines_last(world, lacking, finding):
    """Entries landed before `enforce = "new"` lack its required field: the nine lines stand unchanged, then the
    notice's head, naming the Registry by its key alone, and its `next:`; a count of 0 citations is left out, and a
    count of 1 is singular."""
    _, clone = status_fixture(world)
    tasks = clone / "docs/tasks.md"
    write_lf(tasks, _owned(tasks.read_text("utf-8"), lacking))
    land(world, clone, "every task owned but the grandfathered few")
    write_lf(clone / ".tessera/registries.toml", configuration(shape=True))
    c12 = land(world, clone, "B: tasks' shape on new entries")[:12]
    assert text(world, clone) == nine_lines(c12) + (
        f"notice[shape]: tasks: {finding}\n"
        '  next: list them: tessr status --json; fix each, then set enforce = "all" in [registries.tasks.shape]\n')


# -- every kind of notice in one run -----------------------------------------------------------------------------

EVERY_KIND = """\
schema = 15

[project]
name = "viewed"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1
check_links = false

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1
lifetime = "temporary"
max_age = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
enforce = "new"
"""
"""`support.view`'s registries `chores` and `notes`, `chores` temporary with `max_age = 1` (an age notice), `notes`
shaped on new entries (a shape notice), beside `adr` with `check_links = false` (a links notice)."""

LONG_AFTER_ANY_GRANT = "2099-01-01T12:00:00+0000"
"""C's committer date: a grant day is the wall clock's (the mint's), and C dated here puts CHORE-1 past `max_age` on
any plausible clock. The test reads no value the clock reaches: only which lines hold what."""

HEX12 = re.compile(r"[0-9a-f]{12}")


def test_ac265_with_every_kind_of_notice_the_notices_are_last_and_name_no_commit_and_no_path(world):
    """An age, a links, a shape and a view notice in one run: the notices are the output's last lines, each a head and
    its `next:`; no head holds C's hex digits, any 12 hex digits at all, or a Registry's storage path; and `--json`
    carries what the heads dropped: every notice its `commit`, C, and the links, shape and view notices, each naming a
    Registry, its storage as `path`; the age notice names an Entry, by `address` and `title`, and carries no `path`."""
    remote, minter = seeded(world, EVERY_KIND)
    reader = refreshed_clone(world, remote, "reader")
    grant(world, minter, "notes", "Second", land=False)
    world.git(minter, "add", "-A")
    env = {**world.env, "GIT_COMMITTER_DATE": LONG_AFTER_ANY_GRANT, "GIT_AUTHOR_DATE": LONG_AFTER_ANY_GRANT}
    run_bounded(["git", "commit", "-q", "-m", "landed long after"], cwd=minter, env=env, check=True)
    world.git(minter, "push", "-q", "origin", "main")
    world.git(reader, "fetch", "-q", "origin")

    payload = ok(world.tessr(reader, "status", "--json"), "status --json").json()
    assert [notice["kind"] for notice in payload["notices"]] == ["age", "links", "shape", "view"], payload["notices"]
    lines = text(world, reader).rstrip("\n").split("\n")
    first = next(index for index, line in enumerate(lines) if line.startswith("notice["))
    tail = lines[first:]
    assert len(tail) == 8 and all(line.startswith("notice[") for line in tail[0::2]) and \
        all(line.startswith("  next: ") for line in tail[1::2]), lines
    c = world.git(reader, "rev-parse", "refs/remotes/origin/main")
    paths = [row["path"] for row in payload["registries"]]
    for line in tail[0::2]:
        assert not HEX12.search(line), f"a notice head holds 12 hex digits: {line!r}"
        assert not [path for path in paths if path in line], f"a notice head holds a storage path: {line!r}"
    for notice in payload["notices"]:
        assert notice["commit"] == c, notice
        if notice["kind"] == "age":
            assert "path" not in notice and (notice["address"], notice["title"]) == ("CHORE-1", "First"), notice
        else:
            assert notice["path"] == {"adr": "docs/adr", "notes": "docs/notes"}[notice["registry"]], notice
