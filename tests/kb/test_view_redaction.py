"""AC-330 and the redaction's non-interference (ADR-30.2.5): under `redact`, no byte of a Knowledge base file names an
Address, a name or a title its view withholds, beyond the author's own prose; the marker is the same bytes wherever it
stands, so a withheld Entry of another number, title and length changes no byte of the file; and a token of the
Citation grammar naming a withheld node that no cut reaches, in a code span or a code block, refuses the export,
`E-KB-RESIDUE`, rather than be served.

On the view fixture's canned graphs and `public.toml` (`ADR-2` and `Vault` withheld): `view-hidden` adds to `ADR-2` a
section `ADR-2.1` "Hidden detail" cited from `ADR-1`, and to `ADR-1` the words "Secret plan" in a sentence."""

from __future__ import annotations

import base64
import hashlib

from support.kb import graph, public, rewritten
from support.planned import planned

WITHHELD = (b"ADR-2", b"ADR-2.1", b"WORD-2", b"secret-plan", b"Hidden detail", b"Vault", b"Not for the public")
"""What the view withholds and AC-330 names: the Entry, its section, the Global entry's Address and name, the slug of
the Entry's file, the section's title and the Entry's text."""


SAID = rewritten(graph("view-hidden"), {"It is no Secret plan": "It is no secret plan"})
"""`view-hidden` with the withheld title's words in lower case, a common phrase, which stays (AC-330)."""


def test_ac330_no_member_names_what_the_view_withholds_but_the_author_s_own_words(exporter):
    # refs: AC-330
    refused = exporter.run(public("redact"), "public", answer="view-hidden")
    line = next(node for node in graph("view-hidden")["nodes"] if node["address"] == "ADR-1")["text"].split("\n").index(
        "It is no Secret plan.") + 1
    assert refused.code == 1 and "error[E-KB-RESIDUE]" in refused.err, refused.err
    assert f":{line}  Secret plan\n" in refused.err and not refused.file.exists(), refused.err
    run = exporter.run(public("redact"), "public", answer=SAID)
    assert run.code == 0, run.err
    members = run.members()
    found = {(name, word) for name, data in members.items() for word in WITHHELD if word in data}
    assert found == set(), found
    said = {name: data.count(b"secret plan") for name, data in members.items()}
    assert said == {"manifest.json": 0, "README.md": 0, "nodes.jsonl": 0, "citations.jsonl": 0, "text.md": 1}, said
    assert b"It is no secret plan." in run.served("ADR-1"), run.served("ADR-1")
    assert b"The inner part cites [withheld] again, and [withheld].\n" in run.served("ADR-1"), run.served("ADR-1")


def test_ac330_no_member_holds_the_policy_s_digest_or_a_string_the_view_withholds(exporter):
    policy = public("redact")
    run = exporter.run(policy, "public", answer=SAID)
    assert run.code == 0, run.err
    digest = hashlib.sha256(policy.encode("utf-8")).digest()
    forms = (digest.hex().encode(), base64.b64encode(digest), base64.urlsafe_b64encode(digest))
    assert not [(name, form) for name, data in run.members().items() for form in forms if form in data]
    adr_1 = next(node for node in run.nodes() if node["address"] == "ADR-1")
    assert [item["address"] for item in adr_1.get("equal_titles") or []] == [], adr_1
    assert not [node for node in run.nodes() if "case_variants" in node]


def renumbered(name: str) -> dict:
    """The canned graph `name` with its withheld Entry `ADR-2` "Secret plan" written `ADR-17` "A much longer secret
    scheme", in its own file, and its text longer: a withheld Entry of another number, title and length, every other
    byte of the tree the same."""
    return rewritten(graph(name), {
        "ADR-2": "ADR-17", "Secret plan": "A much longer secret scheme",
        "ADR-002-secret-plan.md": "ADR-017-a-much-longer-secret-scheme.md",
        "docs/adr/ADR-002-secret-plan.md": "docs/adr/ADR-017-a-much-longer-secret-scheme.md"})


def test_ac330_a_withheld_entry_of_another_number_title_and_length_changes_no_byte_of_the_file(exporter):
    first = exporter.run(public("redact"), "public", out="first.kb.zip")
    second = exporter.run(public("redact").replace('"ADR-2"', '"ADR-17"'), "public", answer=renumbered("view"),
                          out="second.kb.zip")
    assert first.code == second.code == 0, (first.err, second.err)
    assert first.file.read_bytes() == second.file.read_bytes(), [
        name for name, data in first.members().items() if second.members()[name] != data]


def test_remove_by_contrast_keeps_the_withheld_number_as_written_so_the_two_files_differ(exporter):
    """The proof above is no vacuity: the two graphs differ in the shown text where `remove` serves the Address as
    plain words."""
    first = exporter.run(public("remove"), "public", out="first.kb.zip")
    second = exporter.run(public("remove").replace('"ADR-2"', '"ADR-17"'), "public", answer=renumbered("view"),
                          out="second.kb.zip")
    assert first.code == second.code == 0, (first.err, second.err)
    assert b"ADR-17" in second.served("ADR-1") and first.members()["text.md"] != second.members()["text.md"]


def test_ac569_a_withheld_address_or_name_in_a_code_span_refuses_the_redact_export_naming_its_place(exporter):
    """A code span and a code block cite nothing, so no cut reaches what they hold: the residue gate refuses it under
    `redact`, the one policy that promises the reader learns nothing of a target; `remove` serves Addresses as plain
    words by design, and exports the same tree."""
    planted = rewritten(graph("view"), {}, {"ADR-1": "\nSee `ADR-2` and:\n\n```\nVault\n```\n"})
    run = exporter.run(public("redact"), "public", answer=planted)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    path = next(node for node in graph("view")["nodes"] if node["address"] == "ADR-1")["path"]
    assert f"  ADR-1  {path}:14  ADR-2\n" in run.err and f"  ADR-1  {path}:17  Vault\n" in run.err, run.err
    assert not run.file.exists()
    plan = exporter.run(public("redact"), "public", "--plan", answer=planted)
    assert plan.code == 0 and "residue: 2 places" in plan.out, plan.out
    assert exporter.run(public("remove"), "public", answer=planted).code == 0


def test_a_padded_number_is_a_token_of_the_withheld_entry_too(exporter):
    planted = rewritten(graph("view"), {}, {"ADR-1": "\nIn `ADR-002` too.\n"})
    run = exporter.run(public("redact"), "public", answer=planted)
    assert run.code == 1 and "  ADR-2\n" in run.err, run.err


def test_a_token_in_a_field_refuses_the_export_naming_the_entry_and_no_line(exporter):
    """The gate reads every member: a refused `resolve` of a shown node keeps its message, which the graph wrote and
    which may name a withheld node."""
    planted = graph("view")
    job = next(node for node in planted["nodes"] if node["address"] == "ADR-1")
    job["resolve"] = {"error": {"code": "E-RESOLVE-UNKNOWN", "message": "see ADR-2", "location": "ADR-1",
                                "expected": "", "found": "", "next": ""}}
    run = exporter.run(public("redact"), "public", answer=planted)
    assert run.code == 1 and "error[E-KB-RESIDUE]" in run.err, run.err
    [place] = planned(exporter, public("redact"), planted).places
    assert (place.root, place.line, place.literal) == ("ADR-1", None, "ADR-2") and place.field, place
    assert not run.file.exists()


def test_the_residue_gate_reads_a_withheld_section_s_address_and_leaves_a_shown_one_and_a_longer_number(exporter):
    planted = rewritten(graph("view"), {}, {"ADR-1": "\n`ADR-1.2`, `ADR-21`, `XADR-2`, `ADR-1` and `Vaults` stay.\n"})
    assert exporter.run(public("redact"), "public", answer=planted).code == 0
    hidden = exporter.run(public("redact", exclude='["ADR-2", "Vault", "ADR-1.2"]').replace(
        'exclude = ["ADR-2", "Vault"]\n', ""), "public", answer=planted)
    assert hidden.code == 1 and "error[E-KB-RESIDUE]" in hidden.err and "  ADR-1.2\n" in hidden.err, hidden.err
