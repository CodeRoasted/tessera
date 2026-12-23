"""`registries.<key>.cite_roles`: the values it takes, and one role to one Registry."""

from __future__ import annotations

import pytest

from support.formats import GLOBAL, HEAD, MD, NAMES, NAMES_HEADER, jep, peps
from support.view import ok


@pytest.fixture
def clone(world):
    remote = world.seeded_remote(HEAD + peps(MD), {"peps/pep-0001.md": "# One\n", NAMES: NAMES_HEADER})
    return world.clone(remote, "clone")


def validated(world, clone, registries: str):
    world.write_config(clone, HEAD + registries)
    return world.tessr(clone, "setup", "validate", "--worktree")


@pytest.mark.parametrize("names", ['["pep"]', '["pep", "PEP-ref", "std:pep", "a_b.c+d", "p1"]'])
def test_a_list_of_role_names_is_valid(world, clone, names):
    # refs: AC-draft-198223-7
    ok(validated(world, clone, peps(MD, keys=f"cite_roles = {names}\n")), "validate")


@pytest.mark.parametrize("value", ['"pep"', "true", "[1]", '[""]', '["1pep"]', '["-pep"]', '[":pep:"]', '["a pep"]',
                                   '["pep`"]'])
def test_any_other_value_is_a_schema_defect(world, clone, value):
    # refs: AC-draft-198223-7
    refused = validated(world, clone, peps(MD, keys=f"cite_roles = {value}\n"))
    assert refused.code == 1 and "error[E-CONFIG-SCHEMA]" in refused.err, refused.out + refused.err
    assert "registries.peps.cite_roles" in refused.err and "unknown key" not in refused.err, refused.err


@pytest.mark.parametrize("other", ["pep", "PEP"])
def test_one_role_in_two_registries_is_refused(world, clone, other):
    # refs: AC-draft-198223-7
    both = peps(MD, keys='cite_roles = ["pep"]\n') + jep("{n}/README.md", keys=f'cite_roles = ["jep", "{other}"]\n')
    refused = validated(world, clone, both)
    assert refused.code == 1 and "error[E-CONFIG-SEMANTIC]" in refused.err and "cite_roles" in refused.err, refused.err


def test_the_global_registry_takes_no_role(world, clone):
    # refs: AC-draft-198223-7
    """The key is known (the first assertion), so the refusal is the Global registry's own."""
    ok(validated(world, clone, peps(MD, keys='cite_roles = ["pep"]\n') + GLOBAL), "validate")
    refused = validated(world, clone, peps(MD) + GLOBAL.replace('title = "Names"\n', 'title = "Names"\ncite_roles = ["w"]\n'))
    assert refused.code == 1 and "global.cite_roles" in refused.err, refused.err
