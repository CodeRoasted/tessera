"""The Ledger heads a Knowledge base file records are the repository's (ADR-30.2.3): each Registry's head, the digest of
the heads it reads, and each scope's `ledgers`, read on live answers of the fixture repositories (support/kbrepos.py).
The canned graphs hold no head, since a Ledger commit's nonce and grant day differ in every build (`kbrepos.stored`):
this file proves what the exporter writes of real ones, against the refs the remotes hold."""

from __future__ import annotations

import json
import re
from pathlib import Path

from support.kbrepos import LIB, Sandbox
from tessr.foundation.wire import ledger_digest
from tessr.registries import ledger

COMMIT = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{12}")
ALL = 'schema = 1\n\n[views.all]\ninclude = ["*"]\nhistory = true\n'
PUBLIC = 'schema = 1\n\n[views.public]\ninclude = ["adr", "lexicon"]\nexclude = ["ADR-2", "Vault"]\ndangling = "remove"\n'
OPEN = 'schema = 1\n\n[views.v]\ninclude = ["adr", "tasks", "lexicon"]\nopen = ["lib"]\n'


def remote_heads(box: Sandbox, remote: Path) -> dict[str, str]:
    """The Ledger heads the bare repository `remote` holds, by full ref name."""
    listed = box.git(remote, "for-each-ref", "--format=%(refname) %(objectname)", ledger.REF_PREFIX)
    return dict(line.split(" ") for line in listed.splitlines())


def test_each_registry_s_head_and_the_digest_are_the_remote_s_and_the_file_records_them(built, exporter):
    """The view fixture's last graph, read after its last mint: every head the remote holds, and the digest of
    them; the file of a view that withholds nothing records both, and one that withholds records the digest of the
    heads of the Registries it shows."""
    answer = json.loads(built.graphs["view-notes"])
    held = remote_heads(built.view, built.view.root / "view.git")
    heads = {kind["registry"]: kind["ledger"] for kind in answer["kinds"]}
    assert all(head is not None and COMMIT.fullmatch(head) for head in heads.values()), heads
    assert heads == {registry: held.get(ledger.ledger_ref(registry)) for registry in heads}, (heads, held)
    assert DIGEST.fullmatch(answer["ledger_digest"]) and answer["ledger_digest"] == ledger_digest(heads), (
        answer["ledger_digest"], heads)

    whole = exporter.run(ALL, "all", answer=answer, out="all.kb.zip")
    assert whole.code == 0, whole.err
    manifest = whole.manifest()
    assert manifest["stamp"]["ledger_digest"] == answer["ledger_digest"], manifest["stamp"]
    assert {item["registry"]: item["ledger"] for item in manifest["registries"]} == \
        {item["registry"]: heads[item["registry"]] for item in manifest["registries"]}, manifest["registries"]

    cut = exporter.run(PUBLIC, "public", answer=answer, out="public.kb.zip")
    assert cut.code == 0, cut.err
    shown = {item["registry"] for item in cut.manifest()["registries"]}
    assert shown and shown < set(heads), shown
    assert cut.manifest()["stamp"]["ledger_digest"] == ledger_digest({key: heads[key] for key in shown}), (
        cut.manifest()["stamp"], shown)


def test_a_fetched_scope_s_ledgers_are_the_digest_of_its_remote_s_heads_and_the_file_records_it(built, exporter):
    """The scoped fixture's graph once `lib` is fetched: the scope's `ledgers` is the digest of the heads `lib`'s
    remote holds; before the fetch it is null. The file of a view that opens `lib` records it."""
    answer = json.loads(built.graphs["scoped-dec1"])
    held = remote_heads(built.scoped, built.scoped.root / f"{LIB}.git")
    assert held, f"{LIB}.git holds no Ledger"
    assert DIGEST.fullmatch(answer["scopes"][LIB]["ledgers"]) and \
        answer["scopes"][LIB]["ledgers"] == ledger_digest(held), (answer["scopes"][LIB], held)
    assert json.loads(built.graphs["scoped-unfetched"])["scopes"][LIB]["ledgers"] is None

    run = exporter.run(OPEN, "v", answer=answer)
    assert run.code == 0, run.err
    assert run.manifest()["stamp"]["scopes"][LIB]["ledgers"] == answer["scopes"][LIB]["ledgers"], (
        run.manifest()["stamp"]["scopes"])
