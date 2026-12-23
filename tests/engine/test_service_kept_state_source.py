"""One module reads for the three reads (AC-601, *The source*): a call that reads the disk or starts a process outside
it is a read that no record holds, so the answer it makes is kept past its change.

The module has no name here: whatever its name, the calls that `APART` does not list lie in one module. What `APART`
says of the commands is tried too: none of those functions runs while the three reads are answered. That a git started
by the module is recorded is not the source's to show, but the trace's (`test_service_kept_state_trace`)."""

from __future__ import annotations

import ast
import threading
from collections.abc import Iterator
from pathlib import Path

from support.kept import DEC_1, DEC_3, DOORS, QUESTIONS, UNTRACKED_DEC_3, engines, kept_clone
from support.world import SRC

__all__ = ["engines"]

PACKAGE = SRC / "tessr"
OTHER_PARTS = ("doors", "kb", "manual", "migrations", "recovery")
"""The packages that the three reads of a clone do not run: the client's side of each door, the knowledge folders, the
manual, and the commands that migrate a configuration or recover a Ledger."""

STARTS = {"subprocess": {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"},
          "os": {"popen", "system", "posix_spawn", "posix_spawnp", "fork", "forkpty"}
                | {f"{kind}{how}" for kind in ("exec", "spawn") for how in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")}}
READS = {"os": {"stat", "lstat", "listdir", "scandir", "readlink", "access", "walk", "fwalk", "statvfs", "getxattr"},
         "os.path": {"exists", "isfile", "isdir", "islink", "ismount", "lexists", "getsize", "getmtime", "getctime",
                     "realpath", "samefile"},
         "shutil": {"copy", "copy2", "copyfile", "copytree", "which"}, "io": {"open", "FileIO", "open_code"},
         "glob": {"glob", "iglob"}, "mmap": {"mmap"}}
BY_MODULE = {name: READS.get(name, set()) | STARTS.get(name, set()) for name in READS.keys() | STARTS.keys()}
OF_A_PATH = {"read_bytes", "read_text", "exists", "is_file", "is_dir", "is_symlink", "is_mount", "is_junction", "stat",
             "lstat", "iterdir", "glob", "rglob", "readlink", "resolve", "samefile", "open"}
"""The methods of a `Path` that read the disk."""
WITH_ARGUMENT = {"glob", "rglob", "samefile", "open", "read_text"}
"""Those that a `Path` gives an argument by its place. Another method called so is another object's of that name."""
OPTIONS = {"follow_symlinks", "encoding", "errors", "strict", "mode", "buffering", "newline"}


def _writes(call: ast.Call, place: int) -> bool:
    """Whether an `open` only writes: its mode, at `place` among its arguments, says so."""
    mode = next((item.value for item in call.keywords if item.arg == "mode"),
                call.args[place] if len(call.args) > place else None)
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and bool(set(mode.value) & set("wax"))


A_COMMAND = {
    "citations/check.py": "_link_blob tracked_names moved_whole _differing_files",
    "citations/citations.py": "untracked_citations",
    "citations/scopes.py": "Watch.__call__ _size _fetch _unlocked last_failure undeclared_stores unlanded definition",
    "config/config.py": "first_landing",
    "engine/engine.py": "_reads",
    "engine/service.py": "_Readings.corpus _Readings.titles _draft_source _lstat_mode _stores _disk_item "
        "_followed_item Service.fix Service._fix_plan Service.hooks_install Service._hooked Service.renumber "
        "Service.readdress Service.converge Service._attributes_next Service._rebuilt_marks Service._worktree_bytes "
        "Service._write_declaring_row Service._existing_refusals Service._file_bytes Service._write_file_row "
        "Service._mint_provisional Service._unheld_moves Service._append_moves Service._delete_inert "
        "Service._stop_drafting Service._drafting_status Service._recorded_relinks Service._delete_recorded_relinks "
        "Service._sync_drafts Service._sync_drafts.landed Service._final_path_refusal Service._write_grants "
        "Service._write_rewrites Service._refuse_config_in_flight Service.draft_start Service._migrate Service._move "
        "Service._holds_markdown Service._holds_no_file Service._remove_empty Service._prune Service._moved_only "
        "Service._migrate_rows Service._decide Service._single_documents Service._draft_header Service._validate_landed "
        "Service._markdown_files Service._propose Service._reserved_documents Service._redirects "
        "Service._declares_something Service._renames.occupied Service._renames Service.detect Service._debt_left_empty "
        "Service._undeclared_folder Service._write_configuration Service._declare_registry Service.declare_global "
        "Service._declarable Service._hand_edit Service._drafting_state Service.setup_horizon Service.init_agents "
        "Service._stale_agents Service._mcp_appended",
    "registries/adoption.py": "plan_adoption",
    "registries/agents.py": "open_door _planned _read",
    "registries/converge.py": "plan",
    "registries/moves.py": "worktree_drafting",
}
"""Of a command that writes, a plan, `check`, `status` or the language server: no question reads a file there (ADR-15.2,
*Nothing else reads it*), and `test_no_function_listed_as_a_commands_runs_for_a_question` holds it so."""

APART = {
    "the package's own files, whose build each request checks (AC-522)": {
        "__init__.py": "<module> stated_version installed_version version_witness _stamp",
        "citations/ignore.py": "_schema", "config/config.py": "load_schema", "config/declare.py": "_display_string",
        "foundation/wire.py": "<module> package_files _digest_of package_witness fix_path_refusal",
        "foundation/words.py": "shipped_words"},
    "where the engine itself lives: its folder, its lock, its pid, the clone's id, and whether its clone was replaced": {
        "engine/engine.py": "_place main", "foundation/created.py": "_linux_age",
        "foundation/runtime.py": "remove_tree.remove pid_space Runtime.__init__ Runtime.clone_id "
                                 "_read_or_none"},
    "a write of the engine's own, which looks at the place it writes to": {
        "foundation/runtime.py": "Runtime.set_high_water", "foundation/gitio.py": "Git.write_object"},
    "the Derived index: a cache keyed by the content it came from": {
        "registries/index.py": "DerivedIndex._identity DerivedIndex.put DerivedIndex.sweep_temporaries "
                               "DerivedIndex.prune DerivedIndex._age_pass_due DerivedIndex._pruned DerivedIndex.clear",
        "foundation/runtime.py": "read_bytes"},
    "how git is found and started, for whoever asks it: what it is asked and answers is the trace's to follow": {
        "foundation/gitio.py": "on_path _exec_path.asked _same_file started_by Git.start Git._spawn Git.popen "
                               "_Reader._said"},
    "a command's": A_COMMAND,
}
"""The functions that read outside the module, by module, under the reason why no record need hold what they read."""


class _Reader(ast.NodeVisitor):
    """The reads of one module's source, each with the function that holds it."""

    def __init__(self, tree: ast.Module):
        self.found: list[tuple[str, int, str]] = []
        self._inside: list[str] = []
        self._modules = {item.asname or item.name.partition(".")[0] for node in ast.walk(tree)
                         if isinstance(node, (ast.Import, ast.ImportFrom)) for item in node.names}
        self.visit(tree)

    def _hold(self, node: ast.AST, what: str) -> None:
        self.found.append((".".join(self._inside) or "<module>", node.lineno, what))

    def _scope(self, node: ast.AST) -> None:
        self._inside.append(node.name)
        self.generic_visit(node)
        self._inside.pop()

    visit_ClassDef = visit_FunctionDef = visit_AsyncFunctionDef = _scope

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for item in node.names:
            if not node.level and item.name in BY_MODULE.get(node.module or "", ()):
                self._hold(node, f"from {node.module} import {item.name}")

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in BY_MODULE.get(ast.unparse(node.value), ()):
            self._hold(node, ast.unparse(node))
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            self.visit(node.value)

    def visit_arg(self, node: ast.arg) -> None:
        pass  # an annotation reads nothing

    def visit_Call(self, node: ast.Call) -> None:
        called = node.func
        if isinstance(called, ast.Name) and called.id == "open" and not _writes(node, 1):
            self._hold(node, "open")
        elif isinstance(called, ast.Attribute) and ast.unparse(called) == "os.open":
            if not {"O_CREAT", "O_WRONLY"} & {part.attr for part in ast.walk(node) if isinstance(part, ast.Attribute)}:
                self._hold(node, "os.open")
        elif (isinstance(called, ast.Attribute) and called.attr in OF_A_PATH
              and not (isinstance(called.value, ast.Name) and called.value.id in self._modules)
              and (not node.args or called.attr in WITH_ARGUMENT)
              and {item.arg for item in node.keywords} <= OPTIONS
              and not (called.attr == "open" and _writes(node, 0))):
            self._hold(node, f"<path>.{called.attr}")
        self.generic_visit(node)


def reads_in_the_source() -> Iterator[tuple[str, str, int, str]]:
    """Each call that reads the disk or starts a process, in the modules of the engine: module, function, line, call."""
    for path in sorted(PACKAGE.rglob("*.py")):
        rel = path.relative_to(PACKAGE).as_posix()
        if not rel.startswith(tuple(f"{part}/" for part in OTHER_PARTS)):
            for function, line, what in _Reader(ast.parse(path.read_text("utf-8"))).found:
                yield rel, function, line, what


def listed(functions: dict[str, str]) -> set[tuple[str, str]]:
    return {(module, name) for module, names in functions.items() for name in names.split()}


def test_one_module_makes_every_read_of_the_three_reads():
    # refs: AC-601
    apart = set().union(*(listed(functions) for functions in APART.values()))
    found = [read for read in reads_in_the_source() if (read[0], read[1]) not in apart]
    modules = sorted({module for module, *_ in found})
    assert len(modules) == 1, "reads in more than one module:\n" + "\n".join(
        f"  {module}:{line} {function}: {what}" for module, function, line, what in found)


def test_no_function_listed_as_a_commands_runs_for_a_question(world, engines):
    # refs: AC-601
    """The three reads, asked through every door before and after a change, refused and answered, with a state kept and
    with none: no function that `A_COMMAND` lists is called, nor one of `OTHER_PARTS`."""
    clone = kept_clone(world)
    clone.fetch_ledgers()
    clone.write(DEC_3, UNTRACKED_DEC_3)
    names, called = listed(A_COMMAND), set()
    places = {}

    def follow(frame, event, _):
        if event == "call":
            code = frame.f_code
            if code not in places:
                path = Path(code.co_filename)
                places[code] = path.relative_to(PACKAGE).as_posix() if path.is_relative_to(PACKAGE) else ""
            called.add((places[code], code.co_qualname.replace(".<locals>", "")))

    threading.setprofile(follow)
    try:
        for bound in ("0", "268435456"):
            engine = engines.start(clone.path, TESSR_KEPT_STATE_BYTES=bound)
            engine.answers({**QUESTIONS, **DOORS})
            clone.write(DEC_1, f"# DEC-1 — Beacon {bound}\n")
            engine.answers({**QUESTIONS, **DOORS})
            engine.stop()
    finally:
        threading.setprofile(None)
    assert ("engine/service.py", "Service.find") in called, "the questions' own functions were not followed"
    assert called & names == set(), "listed as a command's, and run for a question"
    outside = {(module, name) for module, name in called if module.startswith(tuple(f"{part}/" for part in OTHER_PARTS))}
    assert outside == set(), "a part that the source's scan leaves out, and run for a question"
