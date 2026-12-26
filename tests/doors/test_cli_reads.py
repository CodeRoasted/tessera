"""AC-169's engine half (UGD-21, ADR-12.2) and AC-286: `GET /v1/kinds` and `POST /v1/list`, which the MCP door's
`kinds` and `list` serve (its half is in test_mcp.py), and `tessr status <registry>`, which prints one Registry's row as
`kinds` lists it and its numbers as `list` lists them, from one request, `POST /v1/registry`, under one stamp
(ADR-26.2.4). Each reads and never writes."""

from __future__ import annotations

import json
from pathlib import Path

from support.brief import keyed_repo
from support.mcp import engine_post
from support.world import write_lf

DEFAULT_FORMS = [{"form": "id"}, {"form": "default"}]


def files_and_refs(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def retired_repo(world) -> Path:
    """The brief fixture's files under a text-keyed file registry `lexicon` (`keyed_repo`), with DEC-2 retired, its file
    kept (retire leaves the file)."""
    repo = keyed_repo(world)
    retired = world.tessr(repo, "retire", "--now", "DEC-2", "--force", "--reason", "superseded")
    assert retired.code == 0, retired.err
    return repo


DECLARED_DIRECTORY = {"file_name": "{PREFIX}-{n}.md", "rows": None, "headings": "open", "sections": [], "fields": [],
                      "cite_policy": "relaxed", "former": []}
"""What a Registry of one file per Entry declares, with no shape and the default citation policy (ADR-30.2.1)."""


def test_ac169_kinds_lists_every_registry_and_its_forms(world):
    repo = retired_repo(world)
    before = files_and_refs(world, repo)
    status, direct = engine_post(world, repo, "GET", "/v1/kinds", None, door=False)
    assert status == 200, direct
    payload = json.loads(direct)
    expected = [
        {"registry": "dec", "prefix": "DEC", "title": "Decisions", "lifetime": "durable", "storage": "directory",
         "path": "docs/dec", "counter": 2, "counts": {"active": 1, "retired": 1, "released": 0, "removed": 0},
         "highest": "DEC-2", "forms": DEFAULT_FORMS, "declared": DECLARED_DIRECTORY},
        {"registry": "design-notes", "prefix": "NOTE", "title": "Design notes", "lifetime": "durable",
         "storage": "directory", "path": "docs/design-notes", "counter": 1,
         "counts": {"active": 1, "retired": 0, "released": 0, "removed": 0}, "highest": "NOTE-1",
         "forms": DEFAULT_FORMS, "declared": DECLARED_DIRECTORY},
        {"registry": "lexicon", "prefix": "LEX", "title": "Lexicon", "lifetime": "durable", "storage": "file",
         "path": "docs/lexicon.md", "counter": 3, "counts": {"active": 3, "retired": 0, "released": 0, "removed": 0},
         "highest": "LEX-3", "forms": [{"form": "id"}],
         "declared": {"file_name": None, "rows": {"on": "table", "level": 0, "syntax": "{id} — {title}",
                                                  "column": "Term", "key": "text", "title_column": None},
                      "headings": "open", "sections": [], "fields": [], "cite_policy": "relaxed", "former": []}},
    ]
    assert payload["registries"] == expected, \
        f"expected\n{json.dumps(expected, indent=1)}\nfound\n{json.dumps(payload['registries'], indent=1)}"
    for row, line in zip(expected, (
            'dec DEC "Decisions" · durable · directory docs/dec · counter 2 · 1 active, 1 retired, 0 released, '
            "0 removed · forms: id, default",
            'design-notes NOTE "Design notes" · durable · directory docs/design-notes · counter 1 · 1 active, '
            "0 retired, 0 released, 0 removed · forms: id, default",
            'lexicon LEX "Lexicon" · durable · file docs/lexicon.md · counter 3 · 3 active, 0 retired, 0 released, '
            "0 removed · forms: id")):
        shown = world.tessr(repo, "status", row["registry"])
        assert (shown.code, shown.out.splitlines()[0]) == (0, line), shown.out
        assert world.tessr(repo, "status", row["registry"], "--json").json()["kind"] == row
    assert files_and_refs(world, repo) == before, "kinds wrote"


def test_ac169_kinds_names_declared_label_rules(world):
    repo = keyed_repo(world)
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8") + '\n[registries.dec.document]\nkind = "markdown"\n\n'
                          '[[registries.dec.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n')
    world.commit_all(repo, "a declared document form")
    dec = world.tessr(repo, "status", "dec", "--json").json()["kind"]
    assert dec["forms"] == [{"form": "id"}, {"form": "label", "on": "heading", "shape": "number", "syntax": "{label}. ",
                                             "at": "start", "scope": "entry", "required": False}], dec["forms"]
    assert world.tessr(repo, "status", "dec").out.splitlines()[0].endswith(' · forms: id, heading number "{label}. "'), \
        world.tessr(repo, "status", "dec").out


def test_ac169_list_every_allocated_number_in_a_tree(world):
    repo = retired_repo(world)
    head = world.git(repo, "rev-parse", "HEAD")
    before = files_and_refs(world, repo)
    result = world.tessr(repo, "status", "dec", "--tree", head, "--json")
    assert (result.code, result.err) == (0, ""), result.err
    payload = result.json()
    expected = [{"address": "DEC-1", "title": "One engine per clone", "state": "bound", "path": "docs/dec/DEC-1.md",
                 "line": 1},
                {"address": "DEC-2", "title": "Ledger per registry", "state": "retired", "path": "docs/dec/DEC-2.md",
                 "line": 1}]
    assert (payload["registry"], payload["entries"]) == ("dec", expected), json.dumps(payload, indent=1)
    assert payload["coordinate"] == {"tree": "commit", "commit": head}, payload["coordinate"]
    status, direct = engine_post(world, repo, "POST", "/v1/list", {"registry": "dec", "tree": head}, door=False)
    assert status == 200 and json.loads(direct) == {key: value for key, value in payload.items()
                                                    if key not in ("kind", "ledger_digest", "fetched")}, \
        f"tessr status dec --json is POST /v1/list's response with the kind row, the ledger digest and how it was fetched: {direct!r}"
    assert payload["fetched"] is None, payload
    human = world.tessr(repo, "status", "dec", "--tree", head)
    lines = human.out.splitlines()
    assert lines[1:3] == ['DEC-1 "One engine per clone" · bound · docs/dec/DEC-1.md:1',
                          'DEC-2 "Ledger per registry" · retired · docs/dec/DEC-2.md:1'], human.out
    assert lines[3:] == [f"stamp: commit {head[:12]} · default branch {head[:12]} · ledgers {payload['ledger_digest']}"], \
        f"the registry's line, its numbers, then the stamp's one line: {human.out}"
    offset = world.tessr(repo, "status", "dec", "--tree", head, "--offset", "1", "--json").json()
    assert offset.get("entries") == expected[1:], offset
    rows = world.tessr(repo, "status", "lexicon", "--json").json()["entries"]
    assert [(row["address"], row["state"], row["path"]) for row in rows] == [
        ("LEX-1", "bound", "docs/lexicon.md"), ("LEX-2", "bound", "docs/lexicon.md"),
        ("LEX-3", "bound", "docs/lexicon.md")], rows
    assert [row["line"] for row in rows] == [9, 10, 11] and rows[0]["title"] == "Engine", rows
    (repo / "docs/dec/DEC-1.md").unlink()
    gone = world.tessr(repo, "status", "dec", "--json").json()["entries"][0]
    assert (gone["state"], gone["title"], gone["path"], gone["line"]) == ("unbound", None, None, None), gone
    assert files_and_refs(world, repo)["refs"] == before["refs"], "list wrote a ref"
    unknown = world.tessr(repo, "status", "nope", "--json")
    assert (unknown.code, unknown.error()["code"]) == (1, "E-MINT-REGISTRY"), unknown.out


MINTED = ("Counter", "Remote", "Mint", "Tree", "Index", "Hook", "Door", "Bound")
"""The terms minted after the fixture's three, so the lexicon holds LEX-1 to LEX-11."""


def test_ac169_list_orders_a_file_registry_past_nine_by_number(world):
    """Ascending order is numeric: LEX-10 and LEX-11 follow LEX-9, where an order by text puts them after LEX-1."""
    repo = keyed_repo(world)
    for term in MINTED:
        minted = world.tessr(repo, "mint", "lexicon", term, "--json")
        assert minted.code == 0, minted.out + minted.err
    expected = [{"address": f"LEX-{number}", "title": title, "state": "bound", "path": "docs/lexicon.md",
                 "line": number + 8} for number, title in enumerate(("Engine", "Allocator", "Ledger", *MINTED), start=1)]
    assert len(expected) == 11, "the lexicon holds eleven entries"
    listed = world.tessr(repo, "status", "lexicon", "--json")
    assert (listed.code, listed.err) == (0, ""), listed.out + listed.err
    assert listed.json()["entries"] == expected, json.dumps(listed.json()["entries"], indent=1)
    shown = world.tessr(repo, "status", "lexicon")
    assert (shown.code, shown.err) == (0, ""), shown.out + shown.err
    lines = shown.out.splitlines()
    assert lines[1:len(expected) + 1] == [f'{row["address"]} "{row["title"]}" · bound · docs/lexicon.md:{row["line"]}'
                                         for row in expected], shown.out
    assert not lines[len(expected) + 1].startswith("LEX-"), shown.out


def test_ac286_status_of_a_registry_is_one_request_one_coordinate_one_configuration(world, monkeypatch, capsys):
    """`tessr status dec` sends the engine exactly one request, `POST /v1/registry`, and its `--json` holds one
    `coordinate` and one `configuration`; `--tree` and `--offset` with no registry are refused before any request, and
    an undeclared registry with the code `list` gives it (ADR-26.2.4)."""
    from tessr.doors import cli
    from tessr.doors.client import Client

    repo = retired_repo(world)
    sent: list[tuple[str, str]] = []
    request = Client.request

    def counted(self, method, path, body=None, **options):
        sent.append((method, path))
        return request(self, method, path, body, **options)

    monkeypatch.setattr(Client, "request", counted)
    monkeypatch.chdir(repo)
    assert cli.main(["status", "dec", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert sent == [("POST", "/v1/registry")], sent
    assert {"configuration", "coordinate", "entries", "kind", "registry"} <= set(payload), sorted(payload)
    assert sorted(key for key in payload if key in ("coordinate", "configuration")) == ["configuration", "coordinate"] \
        and "coordinate" not in payload["kind"] and "configuration" not in payload["kind"], payload
    for argv in (["status", "--tree", "HEAD"], ["status", "--offset", "2"]):
        sent.clear()
        assert cli.main(argv) == 1
        assert sent == [] and "E-CLI-USAGE" in capsys.readouterr().err, argv
    unknown = world.tessr(repo, "status", "nope", "--json")
    assert (unknown.code, unknown.error()["code"]) == (1, "E-MINT-REGISTRY"), unknown.out
