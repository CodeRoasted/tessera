"""AC-295: a change of one byte in a module, its length kept, is another build: the engine of the changed package reads
no record the other wrote."""

from __future__ import annotations

from support.world import index_root, local_repo_with, package_copy


def test_one_byte_changed_in_a_module_of_the_same_length_is_another_build_with_its_own_records(world):
    # refs: AC-295
    repo = local_repo_with(world, {"docs/a.md": "Text.\n"})
    assert world.tessr(repo, "check").code == 0
    ours = index_root(repo).name
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    source = package_copy(world.root / "builds" / "same-length")
    module = source / "tessr/citations/links.py"
    data = module.read_bytes()
    at = data.index(b'"""') + 3
    module.write_bytes(data[:at] + bytes([data[at] ^ 0x20]) + data[at + 1:])
    assert len(module.read_bytes()) == len(data) and module.read_bytes() != data
    env = {"PYTHONPATH": str(source)}
    assert world.tessr(repo, "check", env=env).code == 0
    theirs = world.tessr(repo, "system", "engine", "status", "--json", env=env).json()["build"]
    assert theirs != ours, "the changed package has the build digest of the one it was copied from"
    assert sorted((repo / ".git/tessera/index" / theirs).glob("*/*.json")), "its check wrote no record of its own"
    world.tessr(repo, "system", "engine", "stop", env=env)
