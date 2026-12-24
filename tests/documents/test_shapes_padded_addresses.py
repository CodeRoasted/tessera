"""AC-162 (ADR-21.2, ADR-7.2): a field of addresses holds the addresses its registries' cite policies read, padded or not
under the default one; a padded id of a `strict` Registry is no Address, whatever the policy of the document that holds
the field."""

from __future__ import annotations

import pytest

from support.landed import HEAD, landed_repo, write


def directory(key: str, prefix: str, more: str = "") -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key}"\ncounter_start = 1\n{more}'
            f'\n[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


STRICT = 'cite_policy = "strict"\n'
FIELD = '\n[[registries.notes.shape.fields]]\nname = "After"\nvalue = "addresses"\nrequired = false\n'
CITES = FIELD + 'cites = ["jobs"]\n'
FILES = {"docs/jobs/JOB-1.md": "# One\n", "docs/jobs/JOB-2.md": "# Two\n", "docs/notes/NOTE-1.md": "# Note\n"}


def judged(world, value: str, notes: str = "", jobs: str = "", field: str = CITES) -> list[dict]:
    """The findings of a staged `NOTE-1` whose field `After` holds `value`."""
    repo = landed_repo(world, HEAD + directory("jobs", "JOB", jobs) + directory("notes", "NOTE", notes) + field, FILES)
    write(repo, {"docs/notes/NOTE-1.md": f"# Note\n\n**After:** {value}\n"})
    world.git(repo, "add", "-A")
    return world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"]


@pytest.mark.parametrize("field", [FIELD, CITES], ids=["any", "cites"])
@pytest.mark.parametrize("value", ["JOB-1", "JOB-01", "JOB-001, JOB-2", "JOB-1, JOB-02"])
def test_a_field_of_addresses_takes_an_id_with_leading_zeros(world, value, field):
    # refs: AC-162, ADR-21.2, ADR-7.2
    assert judged(world, value, field=field) == []


def test_the_policy_read_is_the_cited_registrys_not_the_holders(world):
    # refs: AC-162, ADR-21.2, ADR-7.2
    assert judged(world, "JOB-01", notes=STRICT) == []


@pytest.mark.parametrize("value", ["JOB-01", "JOB-001, JOB-2"])
def test_a_padded_id_of_a_strict_registry_is_refused_in_the_field(world, value):
    # refs: AC-162, ADR-21.2, ADR-7.2
    refused = [error for error in judged(world, value, jobs=STRICT) if error["code"] == "E-SHAPE-FIELD"]
    assert [error["location"] for error in refused] == ["docs/notes/NOTE-1.md:3:1"], refused
    assert value in refused[0]["found"], refused


def test_a_padded_id_of_another_registry_is_refused_by_cites(world):
    # refs: AC-162, ADR-21.2
    found = judged(world, "NOTE-01")
    assert [(error["code"], error["location"]) for error in found] == [("E-SHAPE-FIELD", "docs/notes/NOTE-1.md:3:1")]
