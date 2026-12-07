"""AC-441 to AC-443 (ADR-25.2.12 to ADR-25.2.14), and AC-85's `detail`: the editor's completion of declared names and
Registry prefixes from a word's first letters, the marks that say every item is Tessera's, the hover card a resolve
adds, and the places where no Citation is read and completion answers nothing. Scripted LSP sessions over stdio on
AC-441's words fixture (`support.words`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.lsp import Session
from support.words import NOTES, words_fixture
from support.world import local_repo_with, write_lf

BODY = "# Notes\n\nPlain notes.\n"
"""`docs/notes.md` as committed; the line under test is written as its last line, line 3."""


@pytest.fixture
def words(world):
    return words_fixture(world)


def answered(session: Session, line: str, path: str = NOTES, body: str = BODY, cursor: int | None = None) -> dict:
    """The completion with `line` as the buffer's last line, the cursor at its end or at `cursor`."""
    session.open(path, body + line + "\n")
    row = (body + line).count("\n")
    return session.request("textDocument/completion", session.at(path, row, len(line) if cursor is None else cursor))


def labels(answer: dict) -> list[str]:
    return [item["label"] for item in answer["items"]]


def replaces(answer: dict) -> list[tuple[str, int, int, str]]:
    """Each item's label, the characters its `textEdit` covers, and its `newText`."""
    return [(item["label"], item["textEdit"]["range"]["start"]["character"],
             item["textEdit"]["range"]["end"]["character"], item["textEdit"]["newText"]) for item in answer["items"]]


# -- AC-441 ---------------------------------------------------------------------------------------------------------

def test_ac441_names_and_prefixes_from_a_words_first_letters(world, words):
    session = Session(world, words)
    assert session.capabilities["completionProvider"]["triggerCharacters"] == ["-", "."], session.capabilities
    first = answered(session, "The l")
    assert (labels(first), first["isIncomplete"]) == (["Ledger", "Ledger head", "Lexicon"], False), first
    assert replaces(first) == [(name, 4, 5, name) for name in ("Ledger", "Ledger head", "Lexicon")], first
    assert all(item["filterText"] == item["textEdit"]["newText"] and "commitCharacters" not in item
               for item in first["items"]), first
    for typed, expected in (("The L", ["Ledger", "Ledger head", "Lexicon"]), ("The led", ["Ledger", "Ledger head"]),
                            ("The LED", ["Ledger", "Ledger head"]), ("The Led", ["Ledger", "Ledger head"])):
        assert labels(answered(session, typed)) == expected, typed
    assert replaces(answered(session, "The led")) == [("Ledger", 4, 7, "Ledger"), ("Ledger head", 4, 7, "Ledger head")]
    assert replaces(answered(session, "an UB")) == [("ubCode", 3, 5, "ubCode")]
    assert replaces(answered(session, "a w")) == [("Word list", 2, 3, "Word list")]
    assert replaces(answered(session, "the Ledger h")) == [("Ledger head", 4, 12, "Ledger head"), ("Head", 11, 12, "Head")]
    assert labels(answered(session, "the ledger H")) == ["Ledger head", "Head"]
    assert labels(answered(session, "the Ledger  h")) == ["Head"]
    assert replaces(answered(session, "see de")) == [("DEC-", 4, 6, "DEC-"), ("Delta", 4, 6, "Delta")]
    assert labels(answered(session, "see DEC")) == ["DEC-"]
    for typed in ("see n", "see NAME", "xLed", "an e", "a sp", "The "):
        assert labels(answered(session, typed)) == [], typed
    assert labels(answered(session, "my-de")) == ["Delta"]
    session.open(NOTES, BODY)
    empty = session.request("textDocument/completion", session.at(NOTES, 3, 0))
    assert empty["items"] == [], empty
    assert {(start, end) for _, start, end, _ in replaces(answered(session, "The l is", cursor=5))} == {(4, 5)}
    ordered = answered(session, "see de")
    assert [item["sortText"] for item in ordered["items"]] == sorted(item["sortText"] for item in ordered["items"])
    session.close()


def test_ac441_a_replayed_session_answers_the_same_bytes(world, words):
    def run() -> list[bytes]:
        session = Session(world, words)
        for typed in ("The l", "the Ledger h", "see de", "a w", "See DEC-"):
            answered(session, typed)
        session.close()
        return [body for body in session.transcript if b'"isIncomplete"' in body]

    assert run() == run()


DIRECTORY_REGISTRY = ("[registries.{key}]\nprefix = \"{prefix}\"\ntitle = \"{title}\"\ncounter_start = 1\n\n"
                      "[registries.{key}.storage]\nkind = \"directory\"\npath = \"docs/{key}\"\n\n")


def names_repo(world, name: str, rows: list[list[str]], registries: list[tuple[str, str, str]]) -> Path:
    """A clone of its own whose Global registry `names` binds the names of `rows`, each row a primary name then its
    aliases, meaning `A <primary>.`, beside the directory registries `registries`, each `(key, prefix, title)`;
    `docs/notes.md` holds `BODY`. Its adoption writes one Ledger commit per row (ADR-23.2.2), each of several git
    processes, so a fixture that needs many names binds them in few rows."""
    config = (f"schema = 14\n\n[project]\nname = \"{name}\"\n\n"
              + "".join(DIRECTORY_REGISTRY.format(key=key, prefix=prefix, title=title)
                        for key, prefix, title in registries)
              + "[global]\nkey = \"names\"\nfiles = [\"docs/names.md\"]\nprefix = \"NAME\"\ntitle = \"Names\"\n\n"
                "[global.rows]\non = \"table\"\ncolumn = \"Name\"\naliases = \"Aliases\"\n")
    header = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"
    repo = local_repo_with(world, {"docs/names.md": header, NOTES: BODY}, config, name)
    write_lf(repo / "docs/names.md", header + "".join(f"| {primary} | {', '.join(aliases)} | A {primary}. |\n"
                                                      for primary, *aliases in rows))
    world.commit_all(repo, "the names")
    adopted = world.tessr(repo, "adopt", "docs/names.md", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    return repo


def test_ac441_the_cap_of_200_then_incomplete(world):
    repo = names_repo(world, "terms", [[f"Term{number}" for number in range(1, 251)]],
                      [("decisions", "DEC", "Decisions")])
    session = Session(world, repo)
    capped = answered(session, "a t")
    assert (len(capped["items"]), capped["isIncomplete"]) == (200, True), (len(capped["items"]), capped["isIncomplete"])
    assert labels(capped)[:3] == ["Term1", "Term10", "Term100"], labels(capped)[:3]
    narrowed = answered(session, "a term25")
    assert (labels(narrowed), narrowed["isIncomplete"]) == (["Term25", "Term250"], False), narrowed
    session.close()



def test_ac441_stems_by_their_bytes_and_a_name_answered_once(world):
    """The order within a typed text puts the prefix stems by their UTF-8 bytes; a name that two word starts of the line
    begin, the longer typed text and the shorter, is answered once, at the longer."""
    repo = names_repo(world, "stems", [["Tip to tip"], ["Dock"]],
                      [("documents", "DOC", "Documents"), ("decisions", "DEC", "Decisions"), ("drafts", "D2", "Drafts")])
    session = Session(world, repo)
    assert labels(answered(session, "see d")) == ["D2-", "DEC-", "DOC-", "Dock"]
    assert replaces(answered(session, "a tip to t")) == [("Tip to tip", 2, 10, "Tip to tip")]
    session.close()

# -- AC-442 ---------------------------------------------------------------------------------------------------------

MARKS = [
    ("See DEC-", "DEC-1", " Use Postgres", "Tessera · DEC-1 · Use Postgres", False),
    ("See DEC-", "DEC-2", " Cache reads", "Tessera · DEC-2 · Cache reads (retired)", True),
    ("See DEC-", "DEC-3", None, "Tessera · DEC-3 · retired", True),
    ("See DEC-1.", "DEC-1.decision", " Decision", "Tessera · DEC-1.decision · Decision", False),
    ("The l", "Ledger", None, "Tessera name · The record of every number granted.", False),
    ("a w", "Word list", " alias of Lexicon", "Tessera name · alias of Lexicon", False),
    ("see de", "DEC-", " Decisions", "Tessera registry · Decisions", False),
]
KINDS = {"DEC-1": 20, "DEC-2": 20, "DEC-3": 20, "DEC-1.decision": 20, "Ledger": 20, "Word list": 20, "DEC-": 13}


def item_of(answer: dict, label: str) -> dict:
    return next(item for item in answer["items"] if item["label"] == label)


def test_ac442_every_item_is_marked_tesseras(world, words):
    session = Session(world, words)
    assert session.capabilities["completionProvider"]["resolveProvider"] is True, session.capabilities
    for typed, label, shown, detail, deprecated in MARKS:
        item = item_of(answered(session, typed), label)
        assert (item["kind"], item["labelDetails"].get("detail"), item["labelDetails"]["description"], item["detail"],
                item.get("tags")) == (KINDS[label], shown, "Tessera", detail, [1] if deprecated else None), item
    for typed in ("The l", "see de", "See DEC-", "a w", "See DEC-1."):
        for item in answered(session, typed)["items"]:
            assert item["kind"] not in (1, 18) and item["detail"].startswith("Tessera"), item
            assert item["detail"].count("retired") <= 1, item
    session.close()


def test_ac442_one_answer_for_every_client(world, words):
    def run(text_document: dict | None) -> list[bytes]:
        session = Session(world, words, text_document=text_document)
        for typed in ("The l", "See DEC-", "a w"):
            answered(session, typed)
        session.close()
        return [body for body in session.transcript if b'"isIncomplete"' in body]

    assert run(None) == run({"completion": {"completionItem": {"labelDetailsSupport": True}}})


def hover_value(session: Session, label: str) -> dict | None:
    """The hover on `label` written as a Citation in the buffer of `docs/notes.md`."""
    session.open(NOTES, BODY + f"See {label} here.\n")
    return session.request("textDocument/hover", session.at(NOTES, 3, 5))


def test_ac442_resolve_adds_the_hover_card(world, words):
    session = Session(world, words)
    for typed, label in (("See DEC-", "DEC-1"), ("See DEC-1.", "DEC-1.decision"), ("The l", "Ledger"),
                         ("a w", "Word list")):
        item = item_of(answered(session, typed), label)
        resolved = session.request("completionItem/resolve", item)
        hover = hover_value(session, label)
        assert hover is not None, label
        assert resolved == {**item, "documentation": {"kind": "markdown", "value": hover["contents"]["value"]}}, \
            (label, resolved, hover)
    for typed, label in (("See DEC-", "DEC-3"), ("see de", "DEC-")):
        item = item_of(answered(session, typed), label)
        answer = session.call("completionItem/resolve", item)
        assert answer.get("result") == item and "error" not in answer, (label, answer)
    assert hover_value(session, "DEC-3") is None
    session.close()


def test_ac442_a_replayed_session_answers_the_same_bytes(world, words):
    def run() -> list[bytes]:
        session = Session(world, words)
        for typed, label in (("See DEC-", "DEC-1"), ("The l", "Ledger")):
            session.request("completionItem/resolve", item_of(answered(session, typed), label))
        session.close()
        return [body for body in session.transcript if b'"result"' in body][1:]

    assert run() == run()


# -- AC-443 ---------------------------------------------------------------------------------------------------------

def nothing(answer: dict) -> bool:
    return answer["items"] == [] and answer["isIncomplete"] is False


def test_ac443_completion_answers_nothing_where_no_citation_is_read(world, words):
    session = Session(world, words)
    for typed in ("led", "DE", "DEC-", "DEC-1."):
        for written, line, cursor in ((f"`{typed}` x", 3, 1 + len(typed)), (f"```\n{typed}\n```", 4, len(typed)),
                                      (f"\n    {typed}", 4, 4 + len(typed)), (f"<div>\n{typed}\n</div>", 4, len(typed))):
            session.open(NOTES, BODY + written + "\n")
            assert nothing(session.request("textDocument/completion", session.at(NOTES, line, cursor))), written
    assert labels(answered(session, "a `led")) == ["Ledger", "Ledger head"]
    for written, cursor in (("[x](DEC-)", 8), ("[x](led)", 7)):
        assert nothing(answered(session, written, cursor=cursor)), written
    assert labels(answered(session, "[led")) == ["Ledger", "Ledger head"]
    front = "---\nsee: led DEC- DE\n---\n# Notes\n"
    session.open(NOTES, front)
    asked = [session.request("textDocument/completion", session.at(NOTES, 1, cursor)) for cursor in (8, 13, 16)]
    assert (nothing(asked[0]), labels(asked[1]), labels(asked[2])) == (True, ["DEC-1", "DEC-2", "DEC-3"], ["DEC-"])
    assert nothing(answered(session, "> led"))
    assert (labels(answered(session, "> DEC-")), labels(answered(session, "> DE"))) == (["DEC-1", "DEC-2", "DEC-3"],
                                                                                          ["DEC-"])
    for written in ("docs/led", "docs\\led", "other::led", "other::DE", "other::DEC-"):
        assert nothing(answered(session, written)), written
    assert nothing(answered(session, "# led", "src/x.py", ""))
    assert labels(answered(session, "# DE", "src/x.py", "")) == ["DEC-"]
    assert labels(answered(session, "# DEC-", "src/x.py", "")) == ["DEC-1", "DEC-2", "DEC-3"]
    write_lf(words / "scratch.md", "scratch\n")
    for path in ("docs/old/notes.md", "scratch.md"):
        for typed in ("led", "DE", "DEC-", "DEC-1."):
            assert nothing(answered(session, typed, path, "")), (path, typed)
    for typed in ("led", "DE", "DEC-", "DEC-1."):
        assert labels(answered(session, typed, "CHANGELOG.md", "")) == labels(answered(session, typed)) != [], typed
    session.close()
    responses = [json.loads(body) for body in session.transcript]
    assert not [body for body in responses if "error" in body], "a completion answered an error"


# -- AC-444: a buffer edit is read --------------------------------------------------------------------------------

def test_ac444_a_buffer_edit_is_read_by_the_next_completion_and_resolve(world, words):
    """An unsaved `didChange` of DEC-1's file changing its title: the next completion after `See DEC-` details DEC-1
    with the new title and its resolve answers the new card; one of `docs/names.md` changing `Ledger`'s meaning: the
    next `The l` details `Ledger` with the new meaning's first sentence."""
    session = Session(world, words)
    before = item_of(answered(session, "See DEC-"), "DEC-1")
    uri = session.open("docs/decisions/DEC-1.md")
    session.change(uri, "# DEC-1 — Use SQLite\n\n## Decision\n\nWe use SQLite.\n", 2)
    after = item_of(answered(session, "See DEC-"), "DEC-1")
    assert (before["detail"], after["detail"]) == ("Tessera · DEC-1 · Use Postgres", "Tessera · DEC-1 · Use SQLite")
    card = session.request("completionItem/resolve", after)["documentation"]["value"]
    assert "Use SQLite" in card and "Use Postgres" not in card, card
    names = session.open("docs/names.md")
    text = (words / "docs/names.md").read_text("utf-8")
    session.change(names, text.replace("The record of every number granted.", "The book of every grant."), 2)
    assert item_of(answered(session, "The l"), "Ledger")["detail"] == "Tessera name · The book of every grant."
    session.close()
