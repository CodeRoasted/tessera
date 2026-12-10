"""AC-543 (ADR-26.2.26.5): the label rule `on = "paragraph"` makes a document's own paragraph opening with a code
label and `. ` a node of the section it falls under, moves no other Address, refuses a repeated label and
`required = true`, and `tessr setup detect` proposes it on enough slots of one run of letters."""

from __future__ import annotations

import json

import pytest

from support.world import local_repo_with, write_lf
from tessr.documents.forms import DocumentForm, FormError, LabelRule, node_table

HEAD = 'schema = 14\n\n[project]\nname = "slots"\n'
STORAGE = ('\n[registries.dn]\nprefix = "DN"\ntitle = "Design notes"\ncounter_start = 1\n\n[registries.dn.storage]\n'
           'kind = "directory"\npath = "docs/dn"\n')
HEADING = '\n[[registries.dn.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label} "\nrequired = true\n'
PARAGRAPH = '\n[[registries.dn.document.labels]]\non = "paragraph"\nshape = "code"\nsyntax = "{label}. "\n'
FORM = '\n[registries.dn.document]\nkind = "markdown"\n' + HEADING
HEADING_RULE = LabelRule("heading", "number", "{label} ", required=True)
PARAGRAPH_RULE = LabelRule("paragraph", "code", "{label}. ")
DN1 = ("# DN-1 — Batching\n\n## 1 Context\n\nWhy.\n\n## 2 Interfaces\n\nD2. State batch reads.\n\n"
       "D3. Change release order.\n\n- D9. not a paragraph\n\n> D4. not a paragraph either\n")
DN2 = "# DN-2 — Plain\n\n## 1 Context\n\nNo slot.\n"


def registries(paragraph: bool, required: bool = False) -> str:
    rule = PARAGRAPH + ("required = true\n" if required else "") if paragraph else ""
    return HEAD + STORAGE + FORM + rule


def repo_of(world, files: dict[str, str], paragraph: bool = True, name: str = "slots"):
    return local_repo_with(world, files, registries=registries(paragraph), name=name, adopt=("docs/dn",))


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def test_ac543_a_paragraph_slot_is_a_node_of_its_section_and_a_list_item_is_none(world):
    repo = repo_of(world, {"docs/dn/DN-1.md": DN1, "docs/dn/DN-2.md": DN2})
    resolved = world.tessr(repo, "resolve", "DN-1.D3", "--json")
    assert resolved.code == 0, shown(resolved)
    answer = json.loads(resolved.out)
    assert (answer["kind"], answer["lines"]) == ("paragraph", [11, 11]), resolved.out
    section = json.loads(world.tessr(repo, "resolve", "DN-1.2", "--json").out)
    assert section["bytes"][0] < answer["bytes"][0] and answer["bytes"][1] <= section["bytes"][1], \
        f"DN-1.D3 lies outside section 2:\n{resolved.out}\n{section}"
    nodes = {node.address for node in node_table(DN1.encode(), "DN-1",
                                                 DocumentForm((HEADING_RULE, PARAGRAPH_RULE))).nodes}
    assert "DN-1.D9" not in nodes and "DN-1.D4" not in nodes, nodes
    for refused in ("DN-1.D9", "DN-1.D4"):
        assert world.tessr(repo, "resolve", refused, "--json").code != 0, refused
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)


def test_ac543_no_other_address_moves_under_the_paragraph_rule():
    for entry, text in (("DN-1", DN1), ("DN-2", DN2)):
        without = node_table(text.encode(), entry, DocumentForm((HEADING_RULE,)))
        widened = node_table(text.encode(), entry, DocumentForm((HEADING_RULE, PARAGRAPH_RULE)))
        assert not widened.errors, widened.errors
        def facts(nodes):
            return [(node.address, node.kind, node.line, node.last_line, node.start, node.end) for node in nodes]
        assert facts(node for node in widened.nodes if node.kind != "paragraph") == facts(without.nodes), entry
        assert facts([widened.root]) == facts([without.root]), entry


def test_ac543_a_repeated_paragraph_label_is_refused_at_the_second():
    text = DN1.replace("- D9. not a paragraph", "D3. Again.")
    table = node_table(text.encode(), "DN-1", DocumentForm((HEADING_RULE, PARAGRAPH_RULE)))
    assert [(error.code, error.line) for error in table.errors if isinstance(error, FormError)] == \
        [("E-FORM-LABEL", 13)], table.errors


def test_ac543_a_required_paragraph_rule_is_refused_semantic_and_a_document_without_slots_reads_clean(world):
    repo = local_repo_with(world, {"docs/dn/DN-2.md": DN2}, registries=registries(True), name="plain",
                           adopt=("docs/dn",))
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    write_lf(repo / ".tessera/registries.toml", registries(True, required=True) + '\n[allocator]\nremote = ""\n')
    refused = world.tessr(repo, "setup", "validate", "--worktree")
    assert refused.code != 0 and "E-CONFIG-SEMANTIC" in refused.err, shown(refused)


@pytest.mark.parametrize(("written", "key"), [
    ('shape = "number"', "shape"), ('syntax = "{label} "', "syntax"), ('at = "end"', "at"), ("required = true", "required"),
], ids=["shape", "syntax", "at", "required"])
def test_ac543_a_paragraph_rule_carrying_another_value_is_refused_semantic_at_that_key(world, written, key):
    repo = local_repo_with(world, {"docs/dn/DN-2.md": DN2}, registries=registries(True), name="plain")
    name = written.split(" = ", 1)[0]
    rule_text = PARAGRAPH.replace(next((line for line in PARAGRAPH.splitlines() if line.startswith(name + " = ")),
                                       "\n"), written) if name in ("shape", "syntax") else PARAGRAPH + written + "\n"
    world.write_config(repo, HEAD + STORAGE + FORM + rule_text, remote="")
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert refused.code == 1, shown(refused)
    found = [(error["code"], error["location"]) for error in refused.json()["error"]]
    assert found == [("E-CONFIG-SEMANTIC", f".tessera/registries.toml#registries.dn.document.labels[1].{key}")], \
        shown(refused)


def slots(count: int, documents: int, opening: str = "D{n}. Decide {n}.") -> dict[str, str]:
    """`count` slot paragraphs spread across `documents` documents of the form's headings."""
    out = {}
    numbers = iter(range(1, count + 1))
    for index in range(1, documents + 1):
        share = count // documents + (1 if index <= count % documents else 0)
        body = "\n\n".join(opening.format(n=next(numbers)) for _ in range(share))
        out[f"docs/dn/DN-{index}.md"] = f"# DN-{index} — Note {index}\n\n## 1 Context\n\n{body}\n"
    return out


def proposed_rules(world, files: dict[str, str], name: str) -> list[str]:
    repo = repo_of(world, files, paragraph=False, name=name)
    run = world.tessr(repo, "setup", "detect", "dn", "--plan")
    assert run.code == 0, shown(run)
    return [line.removeprefix("+") for line in run.out.splitlines() if line.removeprefix("+").startswith("on = ")]


def test_ac543_detect_proposes_the_rule_on_77_slots_and_none_on_one_slot_or_on_labels_without_the_dot(world):
    assert 'on = "paragraph"' in proposed_rules(world, slots(77, 15), "many")
    one = {**slots(0, 1), "docs/dn/DN-1.md": "# DN-1 — Report\n\n## 1 Context\n\nQ1. Is it fast?\n"}
    assert 'on = "paragraph"' not in proposed_rules(world, one, "one")
    undotted = {"docs/dn/DN-1.md": "# DN-1 — Store\n\n## 1 Context\n\nS3 stores the blobs.\n\nH2 headings stay.\n"}
    assert 'on = "paragraph"' not in proposed_rules(world, undotted, "undotted")
