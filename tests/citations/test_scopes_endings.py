"""AC-538 (ADR-33.2.4, RUL-209): a foreign Citation is judged against its Scope's tip as the Scope's own judgement of
its Default branch reads that tip, the drafted retirements and relinks of the Scope's Moves file applied to its Ledger
heads, so an ending that landed with its file removed reads as made before a validation records it.

Tokens are spelled with `@` for the fixture's prefix, which this repository declares (`support.scopes.spelled`)."""

from __future__ import annotations

from pathlib import Path

from support.scopes import ENGINE, NUMBERED, configured, initialised, landed, spelled
from support.view import ok
from support.world import write_lf

NOTES = "docs/notes.md"
CITES = ("pub::@-1", "pub::@-1.2", "pub::@-2")
"""What `cit` cites of `pub`: @-1, its section 2, and @-2, @-1's successor."""
MOVED = "docs/adr/moved/@-2.md"


def endings_fixture(world) -> tuple[Path, Path]:
    """Two bare remotes in remote mode, converged: `pub`, whose `adr` registry holds @-1, with a section 2, and @-2;
    and `cit`, which declares `[scopes.pub]` and holds `docs/notes.md` citing `CITES`, fetched once. Returns the two
    clones."""
    pub_remote, cit_remote = world.bare("pub.git"), world.bare("cit.git")
    pub = initialised(world, pub_remote, "pub-clone")
    configured(world, pub, NUMBERED, "pub numbers its sections")
    minted = [ok(world.tessr(pub, "mint", "adr", title, "--json"), f"mint {title}").json()["id"]
              for title in ("Engine", "Successor")]
    assert minted == [spelled("@-1"), spelled("@-2")], minted
    landed(world, pub, {"docs/adr/@-1.md": ENGINE, "docs/adr/@-2.md": "# @-2 — Successor\n\nIt follows.\n"},
           "pub: two decisions")
    cit = initialised(world, cit_remote, "cit-clone")
    configured(world, cit, f'\n[scopes.pub]\nurl = "{pub_remote.as_posix()}"\n', "cit cites pub")
    landed(world, cit, {NOTES: "# Notes\n\nSee " + ", ".join(CITES) + ".\n"}, "cit: notes")
    ok(world.tessr(cit, "system", "fetch"), "fetch in cit")
    judged = world.tessr(cit, "check", "--json")
    assert (judged.code, judged.json()["errors"]) == (0, []), f"cit passes before any ending:\n{judged.out}"
    return pub, cit


def drafted_line(world, pub: Path, *argv: str) -> str:
    """The line `tessr <argv>` drafts in `pub`'s Moves file, the default policy drafting every ending (ADR-34.2.9)."""
    before = (pub / ".tessera/moves").read_text("utf-8") if (pub / ".tessera/moves").is_file() else ""
    ok(world.tessr(pub, *argv), " ".join(argv))
    after = (pub / ".tessera/moves").read_text("utf-8")
    assert after.startswith(before) and after.count("\n") == before.count("\n") + 1, \
        f"{' '.join(argv)} drafts one line:\n{after}"
    return after[len(before):]


def push(world, clone: Path, message: str) -> None:
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")


def findings(world, cit: Path) -> list[tuple[str, str, str]]:
    """Every finding `tessr check` reports in `cit`, after its fetch: (code, the token found, the `next:`)."""
    ok(world.tessr(cit, "system", "fetch"), "fetch in cit")
    judged = world.tessr(cit, "check", "--json")
    assert judged.code in (0, 1), judged.out + judged.err
    return [(error["code"], error["found"], error["next"]) for error in judged.json()["errors"]]


def resolved(world, cit: Path, token: str) -> dict:
    return ok(world.tessr(cit, "resolve", spelled(token), "--json"), f"resolve {token}").json()


def retired_answers(world, cit: Path) -> tuple[list[tuple[str, str, str]], dict]:
    """What `cit` reads of a retired @-1: every finding, and `tessr resolve pub::@-1`."""
    found = findings(world, cit)
    answer = resolved(world, cit, "pub::@-1")
    return found, {"address": answer["address"], "state": answer["state"], "reason": answer["reason"],
                   "successor": [hop["address"] for hop in answer.get("superseded_by", [])]}


def test_ac538_a_drafted_retirement_with_its_file_removed_reads_retired_before_the_recording(world):
    pub, cit = endings_fixture(world)
    line = drafted_line(world, pub, "retire", spelled("@-1"), "--by", spelled("@-2"), "--reason", "superseded")
    assert line.startswith("retire\t"), line
    (pub / spelled("docs/adr/@-1.md")).unlink()
    push(world, pub, "pub retires @-1 and removes its file, unrecorded")
    drafted = retired_answers(world, cit)
    found, answer = drafted
    assert [(code, token) for code, token, _ in found] == [("E-CITE-SECTION", spelled("pub::@-1.2"))], \
        f"no finding on pub::@-1, the section refused: {found}"
    assert spelled("pub::@-2") in found[0][2], f"the section's next: names the successor: {found[0][2]}"
    assert answer == {"address": spelled("@-1"), "state": "retired", "reason": "superseded",
                      "successor": [spelled("@-2")]}, answer
    ok(world.tessr(pub, "sync"), "sync in pub")
    push(world, pub, "pub's sync deletes the recorded line")
    assert retired_answers(world, cit) == drafted, "the recording changes no answer in cit"


def test_ac538_a_drafted_relink_reads_at_its_new_path_before_the_recording(world):
    pub, cit = endings_fixture(world)
    (pub / spelled(MOVED)).parent.mkdir(parents=True)
    world.git(pub, "mv", spelled("docs/adr/@-2.md"), spelled(MOVED))
    write_lf(pub / spelled(MOVED), spelled("# @-2 — Successor\n\nIt follows, moved and edited.\n"))
    line = drafted_line(world, pub, "relink", spelled("@-2"), spelled(MOVED))
    assert line.startswith("relink\t"), line
    push(world, pub, "pub moves and edits @-2, unrecorded")
    assert findings(world, cit) == [], "pub::@-2 is verified"
    assert resolved(world, cit, "pub::@-2")["path"] == spelled(MOVED)


def test_ac538_a_line_the_scopes_own_judgement_refuses_is_not_applied(world):
    """The line is written by hand and landed from a clone with no commit hook, as a repository whose hook is not
    installed lands it: `pub`'s own hook refuses it `E-DRAFT-CONFLICT`."""
    pub, cit = endings_fixture(world)
    line = drafted_line(world, pub, "retire", spelled("@-1"), "--by", spelled("@-2"), "--reason", "superseded")
    assert line.count(spelled("\t@-2\t")) == 1, line
    unhooked = world.clone(world.root / "pub.git", "pub-unhooked")
    write_lf(unhooked / ".tessera/moves", line.replace(spelled("\t@-2\t"), spelled("\t@-9\t")))
    push(world, unhooked, "pub lands a retirement whose successor was never granted")
    assert findings(world, cit) == [], "pub::@-1 is judged as pub's Ledger records it"
    answer = resolved(world, cit, "pub::@-1")
    assert (answer["state"], answer["path"]) == ("bound", spelled("docs/adr/@-1.md")), answer
