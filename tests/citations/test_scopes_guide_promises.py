"""What the User guide promises of a declared Scope (UG-17.3): it is fetched from its own repository, to which nothing
is pushed. No criterion states the second half."""

from __future__ import annotations

from support.world import FORMS_REGISTRIES


def test_no_command_that_writes_pushes_to_the_repository_of_a_declared_scope(world):
    """The Scope's repository declares the same Registry, key and prefix, so a write that took it for the remote would
    land there."""
    pub = world.bare("pub.git")
    remote = world.seeded_remote(FORMS_REGISTRIES + f'\n[scopes.pub]\nurl = "{pub.as_posix()}"\n')
    clone = world.clone(remote, "clone")
    world.git(clone, "push", "-q", str(pub), "main")
    before, own = world.remote_refs(pub, "refs/"), world.remote_refs(remote)
    runs = {argv: world.tessr(clone, *argv) for argv in (
        ("setup", "converge"), ("mint", "dec", "One"), ("system", "identity"), ("system", "fetch"), ("sync",))}
    assert world.remote_refs(pub, "refs/") == before, "a command pushed to the Scope's repository"
    assert [(argv, run.code) for argv, run in runs.items() if run.code != 0] == []
    assert set(world.remote_refs(remote)) - set(own) >= {"refs/tessera/alloc/dec", "refs/tessera/identity"}
