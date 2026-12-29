"""Every file the product replaces or creates goes through the writers of `foundation/runtime.py`, which leave it whole
(ADR-3): a module that opens one for writing itself can cut a user's document on a full disk, and no test of a command
would meet it before a user does. The functions named here write no such file: a log, a pipe, or a scratch file."""

from __future__ import annotations

import ast

from support.world import SRC

OUTSIDE_THE_RULE = {
    "citations/uncommitted.py:_write": "a scratch directory",
    "doors/cli.py:_reader_left": "the null device",
    "doors/client.py:_appending": "the engine's log, appended to",
    "doors/completion.py:run_callback": "the null device",
    "doors/hint.py:hook": "the null device",
    "doors/doorlog.py:Interrupt.serve.run": "a pipe",
    "doors/doorlog.py:Answers.line.read": "a pipe",
    "doors/mcp.py:open_call_log": "the call log, appended to",
    "engine/engine.py:_tell_ready": "a pipe",
    "foundation/gitio.py:Git.write_object.stored": "the last step of `write_atomic`, for an object git keeps read-only",
    "foundation/gitio.py:ignored_paths": "a scratch directory",
    "foundation/gitio.py:_Reader._start": "a scratch file",
    "foundation/ownercheck.py:_clones": "two clones in a scratch folder of root's, for the trial of its git",
}
WRITING_FLAGS = {"O_WRONLY", "O_RDWR", "O_TRUNC"}
WRITING_METHODS = {"write_text", "write_bytes", "touch", "rename", "replace", "truncate", "ftruncate", "copy",
                   "copy2", "copyfile", "move", "mkstemp", "NamedTemporaryFile", "fdopen"}
OWNERS = {"os", "shutil", "tempfile"}


def writes(call: ast.Call) -> bool:
    """Whether `call` opens, fills or replaces a file by itself."""
    called = call.func
    name = called.attr if isinstance(called, ast.Attribute) else called.id if isinstance(called, ast.Name) else ""
    owner = called.value.id if isinstance(called, ast.Attribute) and isinstance(called.value, ast.Name) else ""
    if owner == "self":
        return False
    if isinstance(called, ast.Name) and name == "touch":  # the runtime's own: a path's is a method
        return False
    if name in ("write_text", "write_bytes", "touch"):
        return True
    if name in WRITING_METHODS | {"write"}:
        return owner in OWNERS
    if name != "open":
        return False
    if owner == "os":
        return any(isinstance(part, ast.Attribute) and part.attr in WRITING_FLAGS for part in ast.walk(call))
    mode = next((given.value for given in call.keywords if given.arg == "mode"),
                call.args[0 if owner else 1] if len(call.args) > (0 if owner else 1) else None)
    if not isinstance(mode, ast.Constant):
        return mode is not None and isinstance(called, ast.Name)
    return isinstance(mode.value, str) and bool(set(mode.value) & set("wax+"))


def writers(source: str) -> list[tuple[str, int]]:
    """Each writing call of `source`: the function it stands in, dotted, and its line."""
    found = []

    def walk(node: ast.AST, inside: tuple[str, ...]) -> None:
        if isinstance(node, ast.Call) and writes(node):
            found.append((".".join(inside), node.lineno))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inside = (*inside, node.name)
        for child in ast.iter_child_nodes(node):
            walk(child, inside)

    walk(ast.parse(source), ())
    return found


def test_no_module_but_the_runtime_opens_a_file_to_write_it():
    package = SRC / "tessr"
    found = {f"{path.relative_to(package).as_posix()}:{where}": line
             for path in sorted(package.rglob("*.py")) if path != package / "foundation/runtime.py"
             for where, line in writers(path.read_text("utf-8"))}
    strangers = {where: line for where, line in found.items() if where not in OUTSIDE_THE_RULE}
    assert strangers == {}, "write them with write_atomic or write_new"
    assert sorted(OUTSIDE_THE_RULE) == sorted(found), "a function named here writes nothing any more"


def test_each_way_to_open_a_file_for_writing_is_seen():
    seen = ["path.write_bytes(b'')", "path.write_text('')", "open(path, 'w')", "open(path, mode='wb')",
            "path.open('x')", "path.open('r+b')", "open(path, chosen)", "os.open(path, os.O_WRONLY | os.O_CREAT)",
            "os.write(fd, data)", "os.replace(a, b)", "shutil.copyfile(a, b)", "tempfile.mkstemp()"]
    unseen = ["open(path)", "open(path, 'rb')", "self.open(paragraph, 'x')", "path.open('rb')",
              "os.open(path, os.O_RDONLY)", "name.replace('a', 'b')", "stream.write(data)", "built.write(git)"]
    assert [source for source in seen if not writers(source)] == []
    assert [source for source in unseen if writers(source)] == []
