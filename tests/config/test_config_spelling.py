"""AC-516, AC-526, AC-527 and AC-544 (ADR-4.2, rules S16 to S19 of the rules across keys; RUL-199.7, RUL-203.5, RUL-210.4):
which values of `id_width`, `id_separator` and `cite_separator` a configuration takes, and what it refuses beside them.

Placement: `tessr setup validate` of a working tree's configuration. Each refusal is proved beside a neighbour the
contract accepts, so a build that knows no such key, and refuses both, passes none. Determinism: no document is read."""

from __future__ import annotations

import pytest

from support.ids import NAMES, accepted, config, declared, prefix_changed, refusals, registry, validated

BARE, EITHER, SPACE = 'id_separator = ""', 'cite_separator = "either"', 'cite_separator = "space"'
WIDTH, STRICT = "id_width = 4", 'cite_policy = "strict"'


def errors(*keys: str, prefix: str = "E") -> str:
    return registry("errors", prefix, "{n}.md", *keys)


def judged(world, name: str, text: str):
    """The verdict on `text`, as `<name>`'s configuration."""
    repo = world.repo(name)
    world.write_config(repo, text, remote="")
    return repo, validated(world, repo)


OTHER = registry("others", "E1", "{n}.md")
SEMANTIC = [
    pytest.param(errors(WIDTH), errors(WIDTH, STRICT), id="S16-width-strict"),
    pytest.param(errors(BARE), errors(BARE, prefix="H2"), id="S17-bare-digit"),
    pytest.param(errors(EITHER), errors(EITHER, prefix="H2"), id="S17-either-digit"),
    pytest.param(errors(BARE) + registry("others", "ER1", "{n}.md"), errors(BARE) + OTHER, id="S18-bare"),
    pytest.param(errors(EITHER) + registry("others", "ER1", "{n}.md"), errors(EITHER) + OTHER, id="S18-either"),
    pytest.param(errors(BARE), errors(BARE, STRICT), id="S19-bare-strict"),
    pytest.param(errors(EITHER), errors(EITHER, STRICT), id="S19-either-strict"),
    pytest.param(errors(SPACE), errors(SPACE, STRICT), id="S19-space-strict"),
]


@pytest.mark.parametrize("taken, refused", SEMANTIC)
def test_a_key_is_refused_beside_what_would_give_a_token_two_readings(world, taken, refused):
    accepted(world, judged(world, "taken", config(taken))[0])
    _, result = judged(world, "refused", config(refused))
    assert [code for code, _ in refusals(result)] == ["E-CONFIG-SEMANTIC"], result.out
    error = result.error()
    assert (error[0] if isinstance(error, list) else error)["next"], result.out


SCHEMA = [("id_width = 2", "id_width = 1"), ("id_width = 9", "id_width = 10"), (WIDTH, 'id_width = "4"'),
          ('id_separator = "-"', 'id_separator = "_"'), (BARE, 'id_separator = " "'),
          ('cite_separator = "written"', 'cite_separator = "both"'), (SPACE, 'cite_separator = " "')]


@pytest.mark.parametrize("taken, refused", SCHEMA)
def test_a_value_outside_the_key_s_own_is_refused_at_the_key(world, taken, refused):
    accepted(world, judged(world, "taken", config(errors(taken)))[0])
    _, result = judged(world, "refused", config(errors(refused)))
    assert refusals(result) == [("E-CONFIG-SCHEMA", f"registries.errors.{refused.split(' = ')[0]}")], result.out


@pytest.mark.parametrize("key", [BARE, EITHER, SPACE])
def test_the_global_registry_takes_neither_separator(world, key):
    accepted(world, judged(world, "taken", config(errors(key), NAMES))[0])
    _, result = judged(world, "refused", config(errors(), NAMES.replace("[global]\n", f"[global]\n{key}\n")))
    assert refusals(result) == [("E-CONFIG-SCHEMA", f"global.{key.split(' = ')[0]}")], result.out


def test_ac544_a_space_bounds_a_prefix_so_it_stands_beside_a_digit_and_beside_a_longer_prefix(world):
    accepted(world, judged(world, "digit", config(errors(SPACE, prefix="H2")))[0])
    accepted(world, judged(world, "longer", config(errors(SPACE), OTHER))[0])


def test_ac526_a_former_prefix_that_ends_in_a_digit_is_refused_beside_the_empty_separator(world):
    """S17 over a Former prefix, which only the Ledger states: refused by the command that validates or by the gate."""
    accepted(world, judged(world, "taken", config(errors(BARE)))[0])
    repo = declared(world, {"errors/1.md": "# One\n"}, config(errors(prefix="H2")), ("errors",))
    prefix_changed(world, repo, config(errors()))
    world.write_config(repo, config(errors(BARE)), remote="")
    world.git(repo, "add", "-A")
    said = validated(world, repo).out + world.tessr(repo, "check", "--tree", "staged", "--json").out
    assert "E-CONFIG-SEMANTIC" in said and "H2" in said, said
