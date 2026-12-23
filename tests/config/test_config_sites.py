"""`links.sites` as a value (site-links C4, `studies/adoption/designs/site-links-contract.md`, not minted): a list of folders,
none twice and none under another, each refusal located at its item. The key beside `alone = true` is
`tests/doors/test_cli_links_alone_sites.py`'s."""

from __future__ import annotations

import pytest

from support.sites import CONFIG, SITE, clone_of, configuration, nexts, shown
from support.world import write_lf

SCHEMA, SEMANTIC = "E-CONFIG-SCHEMA", "E-CONFIG-SEMANTIC"


def validated(world, value: str):
    """`tessr setup validate --worktree` over a configuration whose `links.sites` is `value`, after one that is valid:
    the refusal is then the value's, never the key's."""
    repo = clone_of(world, {CONFIG: configuration(), "README.md": "# Readme\n"})
    text = configuration([SITE])
    write_lf(repo / CONFIG, text)
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, shown(valid)
    declared = f'sites = ["{SITE}"]'
    assert text.count(declared) == 1, text
    write_lf(repo / CONFIG, text.replace(declared, f"sites = {value}"))
    return world.tessr(repo, "setup", "validate", "--worktree")


@pytest.mark.parametrize(("value", "code", "at"), [
    ('["docs", "/site"]', SCHEMA, "links.sites[1]"),
    ('["site/"]', SCHEMA, "links.sites[0]"),
    ('[""]', SCHEMA, "links.sites[0]"),
    ('["a/../b"]', SCHEMA, "links.sites[0]"),
    ('"site"', SCHEMA, "links.sites"),
    ('["site", "docs", "site"]', SEMANTIC, "links.sites[2]"),
    ('["site", "site/content"]', SEMANTIC, "links.sites[1]"),
    ('["site/content", "site"]', SEMANTIC, "links.sites[1]"),
    ('[".", "site"]', SEMANTIC, "links.sites[1]"),
    ('["site", "."]', SEMANTIC, "links.sites[1]"),
], ids=["absolute", "final-slash", "empty", "dot-dot", "a-string", "twice", "under-another", "over-another",
        "under-the-root", "the-root-over-another"])
def test_a_malformed_value_is_refused_at_its_item(world, value, code, at):
    """site-links C4. The later item is the one refused, though it is the one that holds the other."""
    refused = validated(world, value)
    assert refused.code == 1 and refused.err.startswith(f"tessr: error[{code}]: {CONFIG}#{at}: "), shown(refused)
    assert len(nexts(refused.err)) == 1, shown(refused)
    if code == SEMANTIC:
        assert nexts(refused.err) == [f"remove {at}"], shown(refused)


@pytest.mark.parametrize("value", ['["."]', '["nowhere"]', "[]", '["site", "site-two"]', '["site/a", "site/b"]'],
                         ids=["the-root", "no-such-folder", "no-folder", "a-name-that-starts-alike", "side-by-side"])
def test_a_list_of_folders_apart_is_valid(world, value):
    """site-links C4. The third is section 2.1's "optional list", empty; the two last are no folder under another."""
    valid = validated(world, value)
    assert (valid.code, valid.err) == (0, ""), shown(valid)
