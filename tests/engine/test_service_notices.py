"""What an answer says beside a grant is read once the number is given: where it cannot be read, the grant is answered."""

from __future__ import annotations

from support.linked import outcome, stranger
from support.world import path_first, write_sitecustomize

SHIM = '''
from tessr.foundation.errors import fail
from tessr.registries.allocator import Allocator
_granted = []
def _after(act):
    def run(self, *args, **named):
        done = act(self, *args, **named)
        _granted.append(1)
        return done
    return run
Allocator.mint, Allocator.mint_first = _after(Allocator.mint), _after(Allocator.mint_first)
_floors = Allocator.floor_refs
def _refused(self, refs=None):
    if _granted:
        raise fail("E-GIT", "git for-each-ref", "git failed", "exit 0", "exit 128", "read what git says")
    return _floors(self, refs)
Allocator.floor_refs = _refused
'''


def test_a_mint_answers_its_number_though_the_notices_beside_it_cannot_be_read(world):
    # refs: AC-2
    clone = stranger(world)
    shim = world.root / "shim"
    shim.mkdir()
    write_sitecustomize(shim, SHIM)
    env = {"PYTHONPATH": path_first(shim, world.env["PYTHONPATH"])}
    world.tessr(clone.path, "system", "engine", "stop")
    result = world.tessr(clone.path, "mint", "dec", "A second", env=env)
    assert result.code == 0 and result.out.startswith("DEC-"), outcome(result)
