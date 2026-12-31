"""What a contract needs at run time, copied from our fork of deal (design by contract). Each file beside this one is the
fork's, byte for byte (`tools/deal_copy.py`); this one is ours, and `LICENSE` is deal's."""

import sys
from collections.abc import Iterator
from contextlib import contextmanager

_ours = sys.excepthook
_optional = {name: sys.modules.get(name) for name in ("pygments", "vaa")}
sys.modules.update(dict.fromkeys(_optional))  # deal imports these two where it finds them: a contract hangs on no other package
try:
    from ._exceptions import ContractError, PostContractError, PreContractError
    from ._runtime import ensure, post, pre
    from ._state import state as _state
finally:
    for _name, _module in _optional.items():
        if _module is None:
            del sys.modules[_name]
        else:
            sys.modules[_name] = _module
    sys.excepthook = _ours  # `_exceptions` puts its own

_state.debug, _state.color = True, False  # whatever `python -O` or `NO_COLOR` says

__all__ = ["ContractError", "PostContractError", "PreContractError", "ensure", "post", "pre", "unjudged"]


@contextmanager
def unjudged() -> Iterator[None]:
    """No contract is judged on this thread: how a violation is told, by functions that may be the broken one."""
    here = _state.thread.override
    before, here.debug = here.debug, False
    try:
        yield
    finally:
        here.debug = before
