"""Who declares no `numbers_from` (AC-draft-a47165-14): the bytes each command prints, the Ledger it leaves and the git
commands it runs, against what the build before the key gave, frozen in `tests/fixtures/given/`; and what a Registry
that declares the key costs the one beside it. The frozen files hold no id of a clone, a commit or a day: `plain` takes
them out. They change only with a change that means to change these answers, written again by `frozen`."""

from __future__ import annotations

import json
import re

from support.given import COUNTS, DOCUMENTS, KEY, PLAIN, SECOND, SECOND_DOCUMENT, config, given, ran, told
from support.recording_git import recorded, recording, subcommand_at
from support.world import FIXTURES, write_lf

TRANSCRIPT = FIXTURES / "given/transcript.txt"
TRACE = FIXTURES / "given/trace.json"
CLIENT_ASKS = "rev-parse --absolute-git-dir"


def plain(world, text: str) -> str:
    """`text` without what differs between two runs: the sandbox's paths, object ids, days and process ids."""
    text = text.replace(world.root.as_posix(), "<sandbox>")
    text = re.sub(r"\b[0-9a-f]{12,64}\b", "<id>", text)
    return re.sub(r"\b20\d\d-\d\d-\d\d\b", "<day>", text)


def frozen(world) -> str:
    """The transcript: each command in turn in one clone, its exit and all it printed, then the Ledger's files."""
    fixture = given(world, text=config(COUNTS))
    clone = fixture.on_main(fixture.a)
    out = []

    def run(*argv: str) -> None:
        answer = fixture.tessr(clone, *argv)
        out.append(f"$ tessr {' '.join(argv)}\n{answer.out}--\n{answer.err}[exit {answer.code}]\n")

    run("status")
    for tree in ("worktree", "staged", "HEAD", "default"):
        run("check", "--tree", tree)
    run("init", "--plan")
    run("mint", "rfcs", "My awesome feature", "--plan")
    run("mint", "rfcs", "My awesome feature")
    fixture.commit(clone, {"text/4040-given.md": PLAIN, "text/0000-waits.md": "# Waits\n\nFor its number.\n",
                           "text/0001-one.md": DOCUMENTS["text/0001-one.md"] + "\nSee RFC-4050 and RFC-4031.\n"})
    world.git(clone, "push", "-q", "origin", "main")
    for tree in ("worktree", "staged", "HEAD", "default"):
        run("check", "--tree", tree)
    run("sync", "--plan")
    run("sync")
    run("adopt", "text/4040-given.md", "--plan")
    run("adopt", "text/4040-given.md")
    run("setup", "converge", "--plan")
    run("setup", "converge")
    fixture.commit(clone, {"text/0002-two.md": None, "text/0002-new.md": PLAIN + "\nNot it.\n"})
    run("check", "--tree", "HEAD")
    run("status")
    files = world.git(fixture.remote, "ls-tree", "--name-only", "refs/tessera/alloc/rfcs").splitlines()
    for name in files:
        if name != "minter":
            out.append(f"= {name}\n{world.ledger_file(fixture.remote, 'refs/tessera/alloc/rfcs', name)}")
    return plain(world, "".join(out))


def commands(world, fixture, name: str, *argv: str) -> list[str]:
    """The git commands of `tessr <argv>` run cold in a fresh clone, each without what differs between two runs, in
    order of text: the engine runs several at once. The client's `CLIENT_ASKS` counts once: a client that waits for its
    engine asks it again."""
    clone = fixture.fresh(name)
    env, log = recording(world, f"recording-{name}")
    ran(world.tessr(clone, *argv, env=env), " ".join(argv))
    found = sorted(plain(world, " ".join(argv)).replace(clone.name, "<clone>") for argv in recorded(log))
    return [line for at, line in enumerate(found) if not (line.endswith(CLIENT_ASKS) and line in found[:at])]


def traces(world) -> dict[str, list[str]]:
    fixture = given(world, text=config(COUNTS))
    return {"check": commands(world, fixture, "check", "check"),
            "mint": commands(world, fixture, "mint", "mint", "rfcs", "Next")}


def test_ac_draft_a47165_14_a_registry_that_counts_prints_what_it_printed(world):
    write_lf(world.root / "found.txt", frozen(world))
    assert (world.root / "found.txt").read_text("utf-8") == TRANSCRIPT.read_text("utf-8")


def test_ac_draft_a47165_14_a_registry_that_counts_runs_the_git_commands_it_ran(world):
    assert traces(world) == json.loads(TRACE.read_text("utf-8"))


def test_ac_draft_a47165_14_a_counting_registry_pays_nothing_for_the_one_beside_it(world):
    """The same mint in `dec`, beside a Registry that counts, then beside one whose numbers are given."""
    found = []
    for name, key in (("counts-", COUNTS), ("given-", KEY)):
        fixture = given(world, text=config(key, more=SECOND), documents=SECOND_DOCUMENT, name=name)
        found.append([line.replace(name, "") for line in commands(world, fixture, f"{name}mint", "mint", "dec", "Next")])
    assert found[0] == found[1]


def test_ac_draft_a47165_14_a_check_of_given_numbers_runs_no_git_log_of_its_own(world):
    counts = []
    for name, key in (("counts-", COUNTS), ("given-", KEY)):
        fixture = given(world, text=config(key), name=name)
        clone = fixture.fresh("check")
        env, log = recording(world, f"recording-{name}")
        answer = world.tessr(clone, "check", env=env)
        assert answer.code == 0, told(answer)
        counts.append(sum(1 for argv in recorded(log)
                          if (at := subcommand_at(argv)) is not None and argv[at] == "log"))
    assert counts[1] <= counts[0], counts
