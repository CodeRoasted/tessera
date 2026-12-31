from __future__ import annotations

import inspect
import socket
import sys
from contextvars import ContextVar, Token
from types import CodeType, FrameType, coroutine
from typing import Any, Awaitable, Iterable, Iterator, NoReturn

from .._exceptions import MarkerError, OfflineContractError
from .._types import ExceptionType


# The call of a function with `deal.has` that runs the current code. Tasks inherit it.
_current_call: ContextVar[HasCall | None] = ContextVar('deal_has_call', default=None)
_hook_added = False
COROUTINE_FLAGS = inspect.CO_COROUTINE | inspect.CO_ITERABLE_COROUTINE
COROUTINE_FLAGS |= inspect.CO_GENERATOR | inspect.CO_ASYNC_GENERATOR
EXEC_MODULE = ('<frozen importlib._bootstrap_external>', 'exec_module')

KNOWN_MARKERS = frozenset({
    # io markers
    'io',
    'network',
    'read',
    'stderr',
    'stdin',
    'stdout',
    'syscall',
    'thread',
    'write',

    # non-io markers
    'global',
    'import',
    'random',
    'time',

    # aliases
    'input',     # stdin
    'nonlocal',  # global
    'print',     # stdout
    'socket',    # network
})
NON_IO_MARKERS = frozenset({
    'global',
    'nonlocal',
    'import',
    'random',
    'time',
})


class HasCall:
    """One call of a function (or one step of a generator) with `deal.has`.
    """
    __slots__ = ('patcher', 'driver', '_parent', '_active', '_token')
    _token: Token[HasCall | None]

    def __init__(self, patcher: HasPatcher) -> None:
        self.patcher = patcher
        self.driver: CodeType | None = None
        self._parent = _current_call.get()
        self._active = True
        self._enter()

    def _enter(self) -> None:
        self._token = _current_call.set(self)

    def _exit(self) -> None:
        _current_call.reset(self._token)
        # the token refers to the context, and so to the previous calls
        del self._token

    def finish(self) -> None:
        self._exit()
        self._active = False
        # a task that outlives the call must not keep all finished calls in memory
        self._parent = _skip_finished(self._parent)

    def refuse(self, default: type[Exception]) -> NoReturn:
        # what the exception does when it's created isn't a side-effect of the function
        token = _current_call.set(None)
        try:
            raise self.patcher._get_exception(default)
        finally:
            _current_call.reset(token)

    @coroutine
    def run(self, awaitable: Awaitable):
        """Await, leaving the call every time when the coroutine is suspended.

        What runs in the meantime is not a part of the call. Also, the next step
        (or closing) of the coroutine can be done from another thread.
        """
        steps: Any = awaitable.__await__()
        step = steps.send
        value: Any = None
        try:
            while True:
                try:
                    future = step(value)
                except StopIteration as exc:
                    return exc.value
                if self.driver is None:
                    self.driver = _get_driver(sys._getframe())
                self._exit()
                try:
                    value = yield future
                    step = steps.send
                except BaseException as exc:
                    value = exc
                    step = steps.throw
                self._enter()
        finally:
            # break the reference cycle between the exception and this frame
            value = None


def _get_driver(frame: FrameType) -> CodeType:
    """Get the code that runs the coroutine. Usually, it is the event loop.
    """
    while frame.f_code.co_flags & COROUTINE_FLAGS and frame.f_back is not None:
        frame = frame.f_back
    return frame.f_code


def _skip_finished(call: HasCall | None) -> HasCall | None:
    while call is not None and not call._active:
        call = call._parent
    return call


def _get_active_calls() -> Iterator[HasCall]:
    """All calls that the current code is a part of, the innermost first.
    """
    call = _skip_finished(_current_call.get())
    while call is not None:
        yield call
        call = _skip_finished(call._parent)


def _audit_hook(event: str, args: tuple) -> None:
    if event == 'open':
        _check_file(args[0], args[1])
    elif event == 'socket.__new__':
        _check_socket(args[0])
    elif event == '_thread.start_joinable_thread':  # pragma: no cover
        _start_thread(args[0])


# trace the hook, like any other code, in debuggers and coverage
_audit_hook.__cantrace__ = True  # type: ignore[attr-defined]


def _check_file(path: object, mode: str | None) -> None:
    # `os.open` has no mode, and an int is the descriptor of an already opened file.
    if mode is None or isinstance(path, int):
        return
    update = '+' in mode
    for call in _get_active_calls():
        can_read = call.patcher.has_read or not (update or 'r' in mode)
        can_write = call.patcher.has_write or not (update or 'r' not in mode)
        if not (can_read and can_write) and not _is_source_reader(call):
            call.refuse(MarkerError)


def _is_source_reader(call: HasCall) -> bool:
    """Check if the file is opened by `import` or to show the source in a traceback.
    """
    # skip this function, `_check_file`, and `_audit_hook`
    frame: FrameType | None = sys._getframe(3)
    # Above the frame of `Contracts` that holds the call is the code that has called
    # the function, and above `call.driver` is the code that runs the event loop.
    # They can be a part of an import that began before the call.
    while frame is not None and frame.f_code is not call.driver:
        if frame.f_globals.get('__package__') == __package__:
            if frame.f_locals.get('call') is call:
                return False
        if frame.f_globals.get('__name__') == 'linecache':
            return True
        code = frame.f_code
        if code.co_filename == '<frozen importlib._bootstrap>':
            return True
        # `spec.loader.exec_module(module)` called directly
        if (code.co_filename, code.co_name) == EXEC_MODULE:
            return True
        frame = frame.f_back
    return False


def _check_socket(sock: object) -> None:
    for call in _get_active_calls():
        # Subclasses, like `ssl.SSLSocket`, are allowed. `socket.socket` can be replaced
        # by anything, not only by a class, so `isinstance` can't be used.
        is_subclass = socket.socket in type(sock).__mro__[1:]
        if not call.patcher.has_network and not is_subclass:
            call.refuse(OfflineContractError)


# The event is raised by `threading` since Python 3.13.
def _start_thread(target: Any) -> None:  # pragma: no cover
    # Since 3.14, Python can be configured to start threads with a copy of the context.
    # Side-effects of a thread aren't checked, so such a thread must leave the call.
    # If a new Python doesn't have `_context`, the thread is checked as the function.
    if _current_call.get() is None or not getattr(sys.flags, 'thread_inherit_context', 0):
        return
    context = getattr(getattr(target, '__self__', None), '_context', None)
    if context is not None:
        context.run(_current_call.set, None)


class HasPatcher:
    __slots__ = (
        'markers',
        'message',
        'exception',
    )
    markers: frozenset[str]

    def __init__(
        self,
        markers: Iterable[str],
        message: str | None = None,
        exception: ExceptionType | None = None,
    ) -> None:
        self.markers = frozenset(markers)
        self.message = message
        self.exception = exception or MarkerError
        if message and isinstance(self.exception, type):
            self.exception = self.exception(message)

    @property
    def exception_type(self) -> type[Exception]:
        if isinstance(self.exception, Exception):
            return type(self.exception)
        return self.exception

    @property
    def has_network(self) -> bool:
        if 'io' in self.markers:
            return True
        if 'network' in self.markers:
            return True
        if 'socket' in self.markers:
            return True
        return False

    @property
    def has_io(self) -> bool:
        return bool(self.markers - NON_IO_MARKERS)

    @property
    def has_stdout(self) -> bool:
        if 'io' in self.markers:
            return True
        if 'print' in self.markers:
            return True
        if 'stdout' in self.markers:
            return True
        return False

    @property
    def has_stderr(self) -> bool:
        if 'io' in self.markers:
            return True
        return 'stderr' in self.markers

    @property
    def has_global(self) -> bool:
        if 'global' in self.markers:
            return True
        if 'nonlocal' in self.markers:
            return True
        return False

    @property
    def has_read(self) -> bool:
        if 'io' in self.markers:
            return True
        return 'read' in self.markers

    @property
    def has_stdin(self) -> bool:
        if 'io' in self.markers:
            return True
        if 'input' in self.markers:
            return True
        if 'stdin' in self.markers:
            return True
        return False

    @property
    def has_write(self) -> bool:
        if 'io' in self.markers:
            return True
        return 'write' in self.markers

    # patching

    def patch(self) -> HasCall | None:
        if 'io' in self.markers:
            return None
        # Python can't remove the hook, so it's added only when it's needed.
        # If two threads add it at once, the second hook only repeats the check.
        global _hook_added
        if not _hook_added:  # pragma: no cover
            sys.addaudithook(_audit_hook)
            _hook_added = True
        return HasCall(self)

    def _get_exception(self, default: type[Exception]) -> ExceptionType:
        if self.exception_type is MarkerError:
            if self.message is None:
                return default
            return default(self.message)
        return self.exception
