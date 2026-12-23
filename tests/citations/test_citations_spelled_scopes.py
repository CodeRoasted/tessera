"""AC-528 and AC-545 (ADR-33.2.2, ADR-33.2.4; RUL-203.6, RUL-210.8): a foreign Address written without a separator or with a space is
a token only after a declared Scope, and that Scope's configuration judges it.

Placement: `tessr check` and `tessr brief` in two clones of scratch remotes, `lib` and `app`. A Scope declared with
`judged = false` is AC-525's, decided and not built: what needs it is in tests of its own, so the rest does not wait for
it. Every foreign token is spelled from its parts (`N`, `P`), since this repository declares no Scope `lib`.
Determinism: every file and number is fixed."""

from __future__ import annotations

import json
from pathlib import Path

from support.ids import NOTES, P, citers, config, findings, landed_scope, registry, tokens_in
from support.view import ok
from support.world import write_lf

N = "NOTE"
BARE = registry("errors", "E", "{PREFIX}{n:04}.md", 'id_separator = ""', "id_width = 4", label=("token", "[{label}] "))
SPACED = registry("adr", P, "{n:04}-{title}.md", 'cite_separator = "space"', path="docs/adr", label=("number", "{label}. "))
DASHED = registry("notes", N, "{PREFIX}-{n}.md")
OWN = registry("tasks", "TASK", "{PREFIX}-{n}.md")
UNJUDGED = "\n[scopes.{}]\njudged = false\n"

BARE_FILES = {"errors/E0277.md": "# Trait bound\n\n## [examples] Examples\n\nText.\n", "notes/NOTE-12.md": "# Twelve\n",
              NOTES: "lib::E0277\n\nE0277\n"}
SPACED_FILES = {"docs/adr/0029-use-queues.md": "# Use queues\n\n## 2. Details\n\nText.\n", "notes/NOTE-12.md": "# Twelve\n",
                NOTES: f"lib::{P} 29\n\n{P} 29\n"}
JUDGED_BARE = ("lib::E0277", "lib::E0277.examples", "lib::E277", "lib::E0999", f"lib::{N}12", f"lib::{N}-12")
JUDGED_SPACED = (f"lib::{P} 29", f"lib::{P} 29.2", f"lib::{P} 99", f"lib::{N} 12")


def pair(world, table: str, folder: str, files: dict[str, str], tokens: tuple[str, ...], code: str,
         unjudged: str = "") -> tuple[Path, Path]:
    """`lib`, whose Registry of `table` and `notes` hold `files`, and `app`, which declares it with its url and writes
    each of `tokens` on a line of its own of `NOTES` and `code` in a text file; each a clone of its remote."""
    remote = landed_scope(world, "lib", config(table, DASHED, project='scope = "lib"\n'), files, (folder, "notes"))
    tables = f'[scopes.lib]\nurl = "{remote.as_posix()}"\n' + (UNJUDGED.format(unjudged) if unjudged else "") + "\n"
    landed_scope(world, "app", config(OWN, tables, project='scope = "app"\n'),
                 {"tasks/TASK-1.md": "# One\n", NOTES: "\n\n".join(tokens) + "\n", "src/main.rs": f"{code};\n"}, ("tasks",))
    return world.root / "lib", world.root / "app"


def line_of(tokens: tuple[str, ...], token: str) -> str:
    return f"{NOTES}:{2 * tokens.index(token) + 1}:1"


def verdicts(answer: dict) -> dict[str, str]:
    return {cited["token"]: cited["verdict"] for cited in answer["scopes"]["lib"]["citations"]}


def before(world, app: Path) -> dict:
    """The judgement of the staged tree, which fetches no Scope."""
    return world.tessr(app, "check", "--tree", "staged", "--json").json()


def fetched(world, app: Path) -> dict:
    ok(world.tessr(app, "system", "fetch"), "fetch")
    return world.tessr(app, "check", "--json").json()


def named(answer: dict, *tokens: str) -> list[str]:
    """Which of `tokens` the whole answer names."""
    said = json.dumps(answer, ensure_ascii=False)
    return [token for token in tokens if token in said]


def test_ac528_before_a_fetch_every_address_of_the_scope_is_unverified_and_an_undeclared_scope_reads_the_dash_alone(world):
    tokens = (*JUDGED_BARE, "other::E0277", f"other::{N}-12")
    _, app = pair(world, BARE, "errors", BARE_FILES, tokens, "crate::E0277")
    answer = before(world, app)
    assert [item["token"] for item in answer["unverified"]] == list(JUDGED_BARE), answer["unverified"]
    assert [(error["code"], error["location"]) for error in answer["errors"]] == [
        ("E-CITE-SCOPE", line_of(tokens, f"other::{N}-12"))], answer["errors"]
    assert named(answer, "other::E0277", "crate::E0277") == []


def test_ac528_once_fetched_the_scope_s_own_form_is_verified_and_the_other_refused_naming_it(world):
    tokens = (*JUDGED_BARE, "other::E0277")
    _, app = pair(world, BARE, "errors", BARE_FILES, tokens, "crate::E0277")
    answer = fetched(world, app)
    refused = ("lib::E277", "lib::E0999", f"lib::{N}12")
    assert verdicts(answer) == {token: "refused" if token in refused else "verified" for token in JUDGED_BARE}
    found = {error["location"]: error for error in answer["errors"]}
    assert {place: error["code"] for place, error in found.items()} == {
        line_of(tokens, token): "E-CITE-UNKNOWN" for token in refused}, answer["errors"]
    assert "lib::E0277" in found[line_of(tokens, "lib::E277")]["next"], found
    assert f"lib::{N}-12" in found[line_of(tokens, f"lib::{N}12")]["next"], found
    assert all("lib" in error["message"] for error in found.values()), found
    assert named(answer, "other::E0277", "crate::E0277") == []


def test_ac528_brief_names_the_foreign_entry_in_its_scope_s_form_with_its_citers(world):
    _, app = pair(world, BARE, "errors", BARE_FILES, JUDGED_BARE[:2], "crate::E0277")
    ok(world.tessr(app, "system", "fetch"), "fetch")
    said = ok(world.tessr(app, "brief", "lib::E0277", "--json"), "brief").json()
    assert said["node"]["address"] == "lib::E0277", said["node"]
    assert citers(world, app, "lib::E0277") == {"lib::E0277": [(NOTES, 1)], "lib::E0277.examples": [(NOTES, 3)]}


def test_ac528_in_its_own_repository_the_scoped_token_cites_the_entry_itself(world):
    lib, _ = pair(world, BARE, "errors", BARE_FILES, JUDGED_BARE[:1], "crate::E0277")
    assert findings(world, lib) == []
    assert citers(world, lib, "E0277") == {"E0277": [(NOTES, 1), (NOTES, 3)]}


def unjudged_alone(world, app: Path, scope: str, token: str) -> None:
    """`token` is listed under `unjudged` and nowhere else, before a fetch and after it, and no store is made of it."""
    for answer in (before(world, app), fetched(world, app)):
        assert [(item["scope"], item["token"]) for item in answer["unjudged"]] == [(scope, token)], answer
        rest = {key: value for key, value in answer.items() if key != "unjudged"}
        assert named(rest, token) == [], rest
    told = world.tessr(app, "check").out
    assert not [line for line in told.splitlines() if line.startswith("tessr: notice[scope]: ") and scope in line], told
    store = Path(world.git(app, "rev-parse", "--absolute-git-dir")) / f"tessera/scopes/{scope}.git"
    assert not store.exists()


def test_ac528_after_a_scope_not_judged_the_token_is_that_scope_s_alone(world):
    _, app = pair(world, BARE, "errors", BARE_FILES, ("lib::E0277", "adrs::E0277"), "crate::E0277", unjudged="adrs")
    unjudged_alone(world, app, "adrs", "adrs::E0277")


def test_ac545_before_a_fetch_every_address_of_the_scope_is_unverified_and_nothing_is_refused(world):
    tokens = (*JUDGED_SPACED, f"other::{P} 29")
    _, app = pair(world, SPACED, "docs/adr", SPACED_FILES, tokens, f"crate::{P} 29")
    answer = before(world, app)
    assert [item["token"] for item in answer["unverified"]] == list(JUDGED_SPACED), answer["unverified"]
    assert (answer["exit"], answer["errors"]) == (0, []), answer["errors"]
    assert named(answer, "other::", "crate::") == []


def test_ac545_once_fetched_the_scope_that_reads_the_space_verifies_it_and_the_other_registry_refuses_it(world):
    tokens = (*JUDGED_SPACED, f"other::{P} 29")
    _, app = pair(world, SPACED, "docs/adr", SPACED_FILES, tokens, f"crate::{P} 29")
    answer = fetched(world, app)
    refused = JUDGED_SPACED[2:]
    assert verdicts(answer) == {token: "refused" if token in refused else "verified" for token in JUDGED_SPACED}
    found = {error["location"]: error for error in answer["errors"]}
    assert {place: error["code"] for place, error in found.items()} == {
        line_of(tokens, token): "E-CITE-UNKNOWN" for token in refused}, answer["errors"]
    assert f"lib::{N}-12" in found[line_of(tokens, f"lib::{N} 12")]["next"], found
    assert all("lib" in error["message"] for error in found.values()), found
    assert named(answer, "other::", "crate::") == []


def test_ac545_brief_names_the_foreign_entry_with_a_dash_and_lists_its_citers(world):
    _, app = pair(world, SPACED, "docs/adr", SPACED_FILES, JUDGED_SPACED[:2], f"crate::{P} 29")
    ok(world.tessr(app, "system", "fetch"), "fetch")
    said = ok(world.tessr(app, "brief", f"lib::{P} 29", "--json"), "brief").json()
    assert said["node"]["address"] == f"lib::{P}-29", said["node"]
    assert citers(world, app, f"lib::{P} 29") == {f"lib::{P}-29": [(NOTES, 1)], f"lib::{P}-29.2": [(NOTES, 3)]}


def test_ac545_in_its_own_repository_the_scoped_token_cites_the_entry_itself(world):
    lib, _ = pair(world, SPACED, "docs/adr", SPACED_FILES, JUDGED_SPACED[:1], f"crate::{P} 29")
    assert findings(world, lib) == []
    assert citers(world, lib, f"{P}-29") == {f"{P}-29": [(NOTES, 1), (NOTES, 3)]}


def test_ac545_a_number_of_the_ietf_s_after_a_scope_not_judged_is_kept_as_written(world):
    token = "ietf::RFC 2119"
    _, app = pair(world, SPACED, "docs/adr", SPACED_FILES, (JUDGED_SPACED[0], token), f"crate::{P} 29", unjudged="ietf")
    unjudged_alone(world, app, "ietf", token)
    held = (app / NOTES).read_bytes()
    write_lf(app / "docs/more.md", f"See {token}.\n")
    world.commit_all(app, "one more")
    world.tessr(app, "fix")
    assert (app / NOTES).read_bytes() == held and (app / "docs/more.md").read_text("utf-8") == f"See {token}.\n"
    assert tokens_in(world, app, "docs/more.md") != [[token]], "it cites nothing"
