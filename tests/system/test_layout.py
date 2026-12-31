"""ADR-19's layout, judged from the tree alone: AC-136 (domain packages), AC-137 (domains import downward only),
AC-138 (tests mirror the domains) and AC-139 (one configuration schema); and AC-189's harness rules, read in the
test files' syntax trees."""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from importlib import resources
from pathlib import Path, PurePosixPath

import pytest

from support.builds import built_wheel, installed_from
from support.world import REPO, SRC, package_copy, run_bounded, venv_executable, write_lf

DOMAIN_ORDER = ["engine", "recovery", "migrations", "citations", "registries", "config", "kb", "documents",
                "foundation"]
DOORS = "doors"
DOORS_IMPORT = frozenset({"foundation", "kb"})
"""What `doors` imports (AC-137): `foundation` and `kb` only."""
DOMAINS = frozenset(DOMAIN_ORDER) | {DOORS}
ROOT = "the package root"
ROOT_FILES = frozenset({"__init__.py", "__main__.py"})
MANUAL = "manual"
"""The package's one directory of shipped text (ADR-19.2, AC-136): no domain, and no Python file at any depth."""
TEST_DIRECTORIES = frozenset({"system", "measure", "harness", "support", "fixtures"})
SYSTEM_TESTS = frozenset({"test_action.py", "test_adoption_docs_repo_shape.py", "test_criteria_coverage.py",
                          "test_cut.py", "test_dogfood.py", "test_drafts_use_cases.py", "test_guide_pointers.py",
                          "test_guide_replay.py", "test_guide_replay_tool.py", "test_install.py", "test_kb_templates.py",
                          "test_layout.py", "test_locality.py", "test_mnemosyne.py", "test_next_grammar.py",
                          "test_nightly.py", "test_own_documents.py", "test_readme_cast.py", "test_validator.py",
                          "test_validator_attack.py"})
CONFTEST = "conftest"
"""What a file of `tests/harness/` may be named after besides a module of `tests/support/`: `tests/conftest.py`."""
SCHEMA_NAME = re.compile(r"^tessera-config-\d+\.json$")
SCHEMA_DIRECTORY = "src/tessr/config/schema"
PRESETS = ("decisions", "planning", "full")


def tracked_and_new(root: Path) -> list[str]:
    """Every file git tracks or would add (untracked, not ignored): a misplaced new file reds before its commit."""
    out = run_bounded(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
                      capture_output=True, check=True).stdout.decode("utf-8")
    return sorted({path for path in out.split("\0") if path and (root / path).exists()})


def imports_of(source: str) -> list[tuple[int, int, str | None, list[str]]]:
    """Every import statement, function-local ones included: (line, relative level, module, imported names)."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, 0, alias.name, []) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.append((node.lineno, node.level, node.module, [alias.name for alias in node.names]))
    return found


def target_domains(package: PurePosixPath, level: int, module: str | None, names: list[str]) -> set[str]:
    """The domains (or the package root) an import below `tessr/` reaches; empty for an import outside `tessr`."""
    if level == 0:
        parts = (module or "").split(".")
        if parts[0] != "tessr":
            return set()
    else:
        base = list(package.parts[:len(package.parts) - (level - 1)])
        if len(base) < 1 or base[0] != "tessr":
            raise AssertionError(f"relative import above the package from {package}")
        parts = base + (module.split(".") if module else [])
    below = parts[1:]
    if below:
        return {below[0]}
    return {name if name in DOMAINS else ROOT for name in names}


def allowed(source: str, target: str) -> bool:
    if target in (source, ROOT):
        return True
    if source == DOORS:
        return target in DOORS_IMPORT
    if target not in DOMAIN_ORDER:
        return False
    return DOMAIN_ORDER.index(target) > DOMAIN_ORDER.index(source)


def layout_findings(files: dict[str, str]) -> list[str]:
    """AC-136 over `{path below src/: text}` for every file of the package tree."""
    findings = []
    top = {PurePosixPath(path).parts[1] for path in files}
    for name in sorted(top - ROOT_FILES):
        if name not in DOMAINS and name != MANUAL:
            findings.append(f"src/tessr/{name}: not a declared domain")
    for name in sorted(ROOT_FILES - top):
        findings.append(f"src/tessr/{name}: missing")
    seen: dict[str, str] = {}
    for domain in sorted(top & DOMAINS):
        init = f"tessr/{domain}/__init__.py"
        if init not in files:
            findings.append(f"src/{init}: missing")
        elif files[init] != "":
            findings.append(f"src/{init}: {len(files[init].encode('utf-8'))} bytes, expected an empty file")
        modules = [path for path in files if path.startswith(f"tessr/{domain}/") and path.endswith(".py")
                   and path != init]
        if not modules:
            findings.append(f"src/tessr/{domain}: holds no module")
    for path in sorted(files):
        parts = PurePosixPath(path).parts
        if len(parts) == 2 and parts[1] not in ROOT_FILES:
            findings.append(f"src/{path}: a file at the package root")
        if len(parts) > 2 and parts[1] == MANUAL and path.endswith(".py"):
            findings.append(f"src/{path}: a Python file in src/tessr/{MANUAL}/, which holds shipped text alone")
            continue
        if not path.endswith(".py") or len(parts) < 3 or parts[-1] == "__init__.py":
            continue
        if parts[-1] in seen:
            findings.append(f"src/{path}: the module name {parts[-1]} is also {seen[parts[-1]]}")
        seen.setdefault(parts[-1], f"src/{path}")
    return findings


def import_findings(files: dict[str, str]) -> list[str]:
    """AC-137 over `{path below src/: text}`: each import against the order, named by file, line and both domains."""
    findings = []
    for path, text in sorted(files.items()):
        if not path.endswith(".py"):
            continue
        parts = PurePosixPath(path).parts
        package = PurePosixPath(*parts[:-1])
        source = parts[1] if len(parts) > 2 else ROOT
        for line, level, module, names in imports_of(text):
            for target in sorted(target_domains(package, level, module, names)):
                if source == ROOT:
                    if not (parts[-1] == "__main__.py" and target == DOORS):
                        findings.append(f"src/{path}:{line}: the package root's {parts[-1]} imports {target}")
                elif not allowed(source, target):
                    findings.append(f"src/{path}:{line}: {source} imports {target}")
    return findings


FOLDING_HOME = "foundation"
"""The one domain that defines a slug or a case folding (ADR-19.2, AC-137): `slug` and the tables it reads,
`unicode15`, are its modules."""
TABLES = "unicode15"


def fold_findings(files: dict[str, str]) -> list[str]:
    """AC-137's one slug over `{path below src/: text}`: a module outside `foundation` that imports the pinned Unicode
    tables, so derives a slug or a case mapping from them itself, or folds case with the interpreter's
    `str.casefold`, each named by file and line."""
    findings = []
    for path, text in sorted(files.items()):
        parts = PurePosixPath(path).parts
        if not path.endswith(".py") or len(parts) > 2 and parts[1] == FOLDING_HOME:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                named = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                named = [node.module or "", *(alias.name for alias in node.names)]
            else:
                named = []
            if any(TABLES in name.split(".") for name in named):
                findings.append(f"src/{path}:{node.lineno}: reads the Unicode tables outside {FOLDING_HOME}")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "casefold":
                findings.append(f"src/{path}:{node.lineno}: folds case outside {FOLDING_HOME}")
    return findings


def mirror_findings(paths: list[str], texts: dict[str, str], modules: dict[str, set[str]],
                  scripts: set[str]) -> list[str]:
    """AC-138 over the repository's file list below `tests/`, the text of its Python files, the modules of each
    domain and the scripts of tools/measure. The modules a harness proof may name are read from the same file list:
    those of `tests/support/`, and `conftest`."""
    findings = []
    below = [PurePosixPath(path).relative_to("tests") for path in paths if path.startswith("tests/")]
    harnessed = {path.stem for path in below if len(path.parts) == 2 and path.parts[0] == "support"
                 and path.suffix == ".py" and path.name != "__init__.py"} | {CONFTEST}
    root_files = sorted(str(path) for path in below if len(path.parts) == 1)
    if root_files != ["conftest.py"]:
        findings.append(f"tests/: holds {root_files}, expected exactly ['conftest.py']")
    directories = {path.parts[0] for path in below if len(path.parts) > 1}
    expected = set(modules) | TEST_DIRECTORIES
    for name in sorted(directories ^ expected):
        findings.append(f"tests/{name}: " + ("not a domain of src/tessr nor system, measure, harness, support or fixtures"
                                             if name in directories else "missing"))
    names: dict[str, str] = {}
    counts: dict[str, int] = {}
    for path in below:
        if path.parts[0] == "fixtures" or not path.name.endswith(".py"):
            continue
        shown = f"tests/{path}"
        directory = path.parts[0] if len(path.parts) > 1 else ""
        is_test = path.name.startswith("test_")
        if is_test:
            if path.name in names:
                findings.append(f"{shown}: the file name {path.name} is also {names[path.name]}")
            names.setdefault(path.name, shown)
            counts[directory] = counts.get(directory, 0) + 1
            stem = path.stem[len("test_"):]
            if len(path.parts) != 2:
                findings.append(f"{shown}: a test file below a directory of tests/, not in one")
            elif directory == "support":
                findings.append(f"{shown}: support holds no test file")
            elif directory == "system":
                if path.name not in SYSTEM_TESTS:
                    findings.append(f"{shown}: not in the declared list of system tests {sorted(SYSTEM_TESTS)}")
            elif directory == "harness":
                if not any(stem == module or stem.startswith(module + "_") for module in harnessed):
                    findings.append(f"{shown}: names no module of tests/support nor conftest")
            elif directory == "measure":
                if not any(stem == script or stem.startswith(script + "_") for script in scripts):
                    findings.append(f"{shown}: names no script of tools/measure")
            elif directory in modules:
                if not any(stem == module or stem.startswith(module + "_") for module in modules[directory]):
                    findings.append(f"{shown}: names no module of {directory} ({', '.join(sorted(modules[directory]))})")
        for line, level, module, imported in imports_of(texts[f"tests/{path}"]):
            targets = [module] if level == 0 and not imported else [module or ""] + imported
            for name in targets:
                if name and name.split(".")[-1].startswith("test_"):
                    findings.append(f"{shown}:{line}: imports {name}, a test file")
    for name in sorted(SYSTEM_TESTS - {PurePosixPath(p).name for p in paths if p.startswith("tests/system/")}):
        findings.append(f"tests/system/{name}: declared and missing")
    for domain in sorted(modules):
        if not counts.get(domain):
            findings.append(f"tests/{domain}: holds no test file")
    return findings


def package_tree(root: Path) -> dict[str, str]:
    return {path.relative_to(root.parent).as_posix(): path.read_text("utf-8") if path.suffix == ".py" else ""
            for path in sorted(root.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


def repository_layout(root: Path) -> tuple[list[str], dict[str, str], dict[str, set[str]], set[str]]:
    paths = tracked_and_new(root)
    texts = {path: (root / path).read_text("utf-8") for path in paths
             if path.startswith("tests/") and path.endswith(".py") and not path.startswith("tests/fixtures/")}
    modules: dict[str, set[str]] = {}
    for path in paths:
        parts = PurePosixPath(path).parts
        if len(parts) == 4 and parts[:2] == ("src", "tessr") and parts[3].endswith(".py") and \
                parts[3] != "__init__.py":
            modules.setdefault(parts[2], set()).add(parts[3][:-len(".py")])
        elif len(parts) == 5 and parts[:2] == ("src", "tessr") and parts[4] == "__init__.py":
            modules.setdefault(parts[2], set()).add(parts[3])
    scripts = {PurePosixPath(path).stem for path in paths if path.startswith("tools/measure/")}
    return paths, texts, modules, scripts


@pytest.mark.reads_repository
def test_ac136_the_package_is_its_domain_packages():
    paths = [path for path in tracked_and_new(REPO) if path.startswith("src/tessr/")]
    files = {path[len("src/"):]: (REPO / path).read_text("utf-8") for path in paths}
    findings = layout_findings(files)
    assert findings == [], "AC-136:\n" + "\n".join(findings)
    domains = {PurePosixPath(path).parts[2] for path in paths if len(PurePosixPath(path).parts) > 3} - {MANUAL}
    assert domains == DOMAINS, f"the domains of src/tessr are {sorted(domains)}, ADR-19 declares {sorted(DOMAINS)}"


EXAMPLE = "EX" + "-001"
"""An entry of the examples Registry, built in parts: written whole, it would cite that Registry."""
PLANTED_MANUAL = {"tessr/manual/words.md": "# Words\n", f"tessr/manual/examples/{EXAMPLE}-x.md": f"# {EXAMPLE} — x\n"}
"""A manual of shipped text, at two depths: what AC-136 admits below `src/tessr/manual/`."""


@pytest.mark.reads_repository
def test_ac136_a_manual_of_text_alone_is_admitted():
    paths = [path for path in tracked_and_new(REPO) if path.startswith("src/tessr/")]
    files = {path[len("src/"):]: (REPO / path).read_text("utf-8") for path in paths}
    findings = layout_findings({**files, **PLANTED_MANUAL})
    assert findings == [], "AC-136 with a manual of text:\n" + "\n".join(findings)


@pytest.mark.reads_repository
@pytest.mark.parametrize("planted", ["tessr/manual/words.py", "tessr/manual/examples/run.py"],
                         ids=["at-its-root", "deeper"])
def test_ac136_a_python_file_in_the_manual_is_refused(planted):
    paths = [path for path in tracked_and_new(REPO) if path.startswith("src/tessr/")]
    files = {path[len("src/"):]: (REPO / path).read_text("utf-8") for path in paths}
    findings = layout_findings({**files, **PLANTED_MANUAL, planted: "print()\n"})
    assert findings == [f"src/{planted}: a Python file in src/tessr/manual/, which holds shipped text alone"], findings


@pytest.mark.reads_repository
def test_ac136_the_wheel_holds_every_file_of_the_manual(tmp_path):
    source = tmp_path / "source"
    package_copy(source)
    readme = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]["readme"]
    for name in (readme, "LICENSE", "LICENSES"):
        copy = shutil.copytree if (REPO / name).is_dir() else shutil.copyfile
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        copy(REPO / name, source / name)
    for path, text in PLANTED_MANUAL.items():
        (source / "src" / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(source / "src" / path, text)
    manual = source / "src/tessr/manual"
    wanted = {"tessr/manual/" + path.relative_to(manual).as_posix(): path.read_bytes()
              for path in sorted(manual.rglob("*")) if path.is_file()}
    assert set(PLANTED_MANUAL) <= set(wanted), sorted(wanted)
    with zipfile.ZipFile(built_wheel(tmp_path / "dist", source)) as wheel:
        held = {name: wheel.read(name) for name in wheel.namelist() if name.startswith("tessr/manual/")}
    assert held == wanted, f"the wheel holds {sorted(held)} of the manual's {sorted(wanted)}"


def test_ac136_python_m_tessr_is_the_console_script(world):
    """`python -m tessr status` and the console script pyproject.toml declares print the same bytes."""
    entry = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]["scripts"]["tessr"]
    module, function = entry.split(":")
    script = f"import sys\nfrom {module} import {function}\nsys.exit({function}())\n"
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    try:
        runs = [subprocess.run([sys.executable, *argv, "status"], cwd=clone, env=world.env, capture_output=True,
                               timeout=120) for argv in (["-m", "tessr"], ["-c", script])]
    finally:
        world.tessr(clone, "system", "engine", "stop")
    for argv, run in zip(("python -m tessr", entry), runs):
        assert run.returncode == 0, f"{argv} status exited {run.returncode}: {run.stderr!r}"
    assert runs[0].stdout == runs[1].stdout, \
        f"python -m tessr status printed {runs[0].stdout!r}, the console script {entry} printed {runs[1].stdout!r}"


@pytest.mark.reads_repository
def test_ac137_domains_import_downward_only():
    paths = [path for path in tracked_and_new(REPO) if path.startswith("src/tessr/")]
    files = {path[len("src/"):]: (REPO / path).read_text("utf-8") for path in paths}
    findings = import_findings(files) + fold_findings(files)
    assert findings == [], "AC-137:\n" + "\n".join(findings)


@pytest.mark.parametrize("planted, plant, expected", [
    pytest.param("documents/markdown.py", "\n\ndef planted():\n    from ..registries import ledger\n    return ledger\n",
                 "documents imports registries", id="function-local"),
    pytest.param("foundation/slug.py", "\nfrom ..documents import markdown\n", "foundation imports documents",
                 id="foundation-imports-a-domain"),
    pytest.param("doors/cli.py", "\nfrom ..engine.service import Service\n", "doors imports engine",
                 id="door-loads-the-engine"),
    pytest.param("registries/ledger.py", "\nimport tessr.citations.check\n", "registries imports citations",
                 id="absolute-upward"),
])
def test_ac137_a_planted_import_against_the_order_fails(tmp_path, planted, plant, expected):
    copy = tmp_path / "tessr"
    shutil.copytree(SRC / "tessr", copy, ignore=shutil.ignore_patterns("__pycache__"))
    target = copy / planted
    original = target.read_text("utf-8")
    write_lf(target, original + plant)
    line = original.count("\n") + plant[:plant.index("import")].count("\n") + 1
    findings = import_findings(package_tree(copy))
    assert findings == [f"src/tessr/{planted}:{line}: {expected}"], findings


@pytest.mark.parametrize("planted, plant, expected", [
    pytest.param("doors/cli.py", "\nfrom ..foundation import unicode15\n", "reads the Unicode tables outside foundation",
                 id="door-reads-the-tables"),
    pytest.param("documents/anchors.py", "\n\ndef planted(text):\n    from ..foundation.unicode15 import LOWERCASE\n"
                 "    return LOWERCASE\n", "reads the Unicode tables outside foundation", id="function-local-tables"),
    pytest.param("citations/brief.py", "\n\ndef planted(text):\n    return text.casefold()\n",
                 "folds case outside foundation", id="interpreter-casefold"),
])
def test_ac137_a_slug_or_a_fold_outside_foundation_fails(tmp_path, planted, plant, expected):
    """A module of another domain or a door that derives a fold from the tables, or takes the interpreter's, is named
    by file and line; the same plant in `foundation` is no finding."""
    copy = tmp_path / "tessr"
    shutil.copytree(SRC / "tessr", copy, ignore=shutil.ignore_patterns("__pycache__"))
    assert fold_findings(package_tree(copy)) == []
    target = copy / planted
    original = target.read_text("utf-8")
    write_lf(target, original + plant)
    line = original.count("\n") + plant[:plant.index("unicode15" if "unicode15" in plant else "casefold")].count("\n") + 1
    assert fold_findings(package_tree(copy)) == [f"src/tessr/{planted}:{line}: {expected}"]
    write_lf(target, original)
    write_lf(copy / "foundation/slug.py", (copy / "foundation/slug.py").read_text("utf-8") + plant)
    assert fold_findings(package_tree(copy)) == []


@pytest.mark.reads_repository
def test_ac138_tests_mirror_the_domains():
    findings = mirror_findings(*repository_layout(REPO))
    assert findings == [], "AC-138:\n" + "\n".join(findings)


@pytest.mark.reads_repository
@pytest.mark.parametrize("path, text, expected", [
    pytest.param("tests/doors/test_ledger.py", "", "tests/doors/test_ledger.py: names no module of doors "
                 "(cli, client, completion, doorlog, found, hint, lsp, manual, mcp, rewrite_hook)", id="wrong-domain"),
    pytest.param("tests/registries/test_entries_planted.py", "from test_mcp import Mcp\n",
                 "tests/registries/test_entries_planted.py:1: imports test_mcp, a test file", id="imports-a-test"),
    pytest.param("tests/system/test_planted.py", "", "tests/system/test_planted.py: not in the declared list of "
                 f"system tests {sorted(SYSTEM_TESTS)}", id="undeclared-system-test"),
    pytest.param("tests/harness/test_planted.py", "",
                 "tests/harness/test_planted.py: names no module of tests/support nor conftest", id="harness-names-no-module"),
    pytest.param("tests/support/test_helpers.py", "", "tests/support/test_helpers.py: support holds no test file",
                 id="test-in-support"),
    pytest.param("tests/documents/test_engine.py", "",
                 "tests/documents/test_engine.py: names no module of documents (address, anchors, destinations, forms, "
                 "markdown, passages, rows, shapes)", id="module-of-another-domain"),
])
def test_ac138_a_planted_test_file_fails(path, text, expected):
    paths, texts, modules, scripts = repository_layout(REPO)
    findings = mirror_findings(sorted(paths + [path]), {**texts, path: text}, modules, scripts)
    assert expected in findings, f"expected {expected!r} among {findings}"
    if path.endswith("test_engine.py"):
        assert any("the file name test_engine.py is also" in finding for finding in findings), findings


@pytest.mark.reads_repository
def test_ac139_one_configuration_schema_and_the_validator_reads_it():
    from tessr.config.config import SCHEMA_FILE, load_schema

    schemas = [path for path in tracked_and_new(REPO) if SCHEMA_NAME.match(PurePosixPath(path).name)]
    assert [str(PurePosixPath(path).parent) for path in schemas] == [SCHEMA_DIRECTORY], \
        f"the tree holds {schemas}, expected exactly one schema file below {SCHEMA_DIRECTORY}"
    read = Path(str(resources.files("tessr.config").joinpath(SCHEMA_FILE))).resolve()
    assert read == (REPO / schemas[0]).resolve(), f"the validator reads {read}, the tree holds {schemas[0]}"
    assert load_schema() == json.loads((REPO / schemas[0]).read_text("utf-8"))


@pytest.mark.reads_repository
def test_ac139_the_wheel_carries_the_schema_and_presets_and_works_installed(world, tmp_path):
    wheel = built_wheel(tmp_path / "dist")
    listed = set(zipfile.ZipFile(wheel).namelist())
    schema = next(path for path in tracked_and_new(REPO) if SCHEMA_NAME.match(PurePosixPath(path).name))
    wanted = {schema[len("src/"):], "tessr/config/draft.toml"} | {f"tessr/config/presets/{preset}/registries.toml"
                                                                   for preset in PRESETS}
    assert wanted <= listed, f"the wheel lacks {sorted(wanted - listed)}"
    venv = tmp_path / "venv"
    installed_from(wheel, venv)
    env = {key: value for key, value in world.env.items() if key != "PYTHONPATH"}
    tessr = str(venv_executable(venv, "tessr"))
    repo = world.repo("installed")
    write_lf(repo / "README.md", "# Installed\n")
    world.commit_all(repo, "readme")

    def run(*argv: str) -> subprocess.CompletedProcess:
        return subprocess.run([tessr, *argv], cwd=repo, env=env, capture_output=True, encoding="utf-8", timeout=120)

    try:
        initialised = run("init", "--defaults", "--preset", "decisions")
        assert initialised.returncode == 0, f"tessr init exited {initialised.returncode}: {initialised.stderr}"
        world.commit_all(repo, "configuration")
        for argv in (("setup", "validate"), ("setup", "converge", "--new-ledger", "adr", "--new-ledger", "design-notes")):
            result = run(*argv)
            assert result.returncode == 0, f"tessr {' '.join(argv)} exited {result.returncode}: {result.stderr}"
        minted = run("mint", "adr", "From the wheel")
        assert minted.returncode == 0 and minted.stdout.startswith("ADR-1\t"), (minted.stdout, minted.stderr)
        loaded = subprocess.run([str(venv_executable(venv, "python")), "-c", "import tessr; print(tessr.__file__)"], env=env,
                                capture_output=True, encoding="utf-8", timeout=60)
        assert loaded.stdout.startswith(str(venv)), f"the installed run imported tessr from {loaded.stdout!r}"
    finally:
        run("system", "engine", "stop")


APPENDING = "tests/support/appending.py"
"""The one source a test hands another process to append to a log with: `_append`, whose every write the OS lands
whole at the file's end."""
APPENDS_ELSEWHERE = {APPENDING: "the one source", "tests/system/test_layout.py": "the appends planted below"}
"""The files whose sources may append, and why."""
ONE_WRITER = {("tests/support/catfile.py", 'asked = open(os.path.join(LOG, f"batch-{pid}.in"), "ab")'):
              "one relay's own file, opened once for the relay's life: no other process writes it"}
"""The appends of one writer, line by line, and why no other process writes their file."""
BARE_APPEND = re.compile(r"""\bopen\(.*,\s*(?:mode\s*=\s*)?["'][bt+]*a|\bO_APPEND\b""")
"""An append in a source's text: `open(..., "a")` or `O_APPEND`."""


def bare_appends(path: str, source: str) -> list[str]:
    """The lines of `source`, a string of the file at `path`, that append outside `APPENDING`'s `_append`."""
    if path in APPENDS_ELSEWHERE:
        return []
    return [line.strip() for line in source.splitlines()
            if BARE_APPEND.search(line) and (path, line.strip()) not in ONE_WRITER]


def harness_findings(texts: dict[str, str]) -> list[str]:
    """AC-189 over the test files' text: no `write_text(` call (fixtures go through `support.world.write_lf`), no
    `text=True` nor a `read_text()` without its encoding (output and files are decoded as UTF-8), and no
    `os.kill(<pid>, 0)` liveness probe (the engine lock is the liveness truth), and no text `input=` (bytes go to a
    child's standard input, which a text one writes with CR LF on Windows). And no append in a source a test writes
    for another process (a shim, a recording git, a hook) but `APPENDING`'s, `ONE_WRITER`'s and the planted ones:
    processes appending to one log at once lose lines on Windows, where the C runtime's append seeks to the end, then
    writes."""
    findings = []
    for path, text in sorted(texts.items()):
        tree = ast.parse(text)
        prose = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in prose:
                findings.extend(f"{path}:{node.lineno}: a bare append in a source written for another process loses "
                                f"lines on Windows; use support.appending.APPEND: {line}"
                                for line in bare_appends(path, node.value))
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name == "write_text":
                findings.append(f"{path}:{node.lineno}: write_text( writes CR LF on Windows; use write_lf")
            if name == "read_text" and not node.args and not node.keywords:
                findings.append(f"{path}:{node.lineno}: read_text() decodes in the locale; pass \"utf-8\"")
            if any(keyword.arg == "text" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True
                   for keyword in node.keywords):
                findings.append(f"{path}:{node.lineno}: text=True decodes in the locale; pass encoding=\"utf-8\"")
            keywords = {keyword.arg for keyword in node.keywords}
            if {"input", "encoding"} <= keywords:
                findings.append(f"{path}:{node.lineno}: a text input= is written with CR LF on Windows; pass bytes")
            if (name == "kill" and len(node.args) == 2 and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == 0):
                findings.append(f"{path}:{node.lineno}: os.kill(pid, 0) is no liveness probe on Windows; read the lock")
    return findings


STARTERS = frozenset({"run", "Popen", "check_output", "check_call", "call"})
"""The `subprocess` functions that start a process."""


def environment_findings(texts: dict[str, str]) -> list[str]:
    """AC-189 over the environments the test files hand a process they start (`subprocess.<STARTERS>` and
    `run_bounded`): an environment built by hand, a dict display passed as `env=` or bound to the name passed in the
    same function, unpacks a base (`**world.env`, `**os.environ`, `**support.world.windows_environment()`), since one
    without `SYSTEMROOT` starts a process that cannot load Winsock on Windows (`OSError [WinError 10106]`). A base that
    is itself a bare display, unpacked by name, is not followed."""
    findings = []
    for path, text in sorted(texts.items()):
        tree = ast.parse(text)
        for scope in [tree, *(node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))]:
            nodes, stack = [], list(ast.iter_child_nodes(scope))
            while stack:
                node = stack.pop()
                nodes.append(node)
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                    stack.extend(ast.iter_child_nodes(node))
            bound = {node.targets[0].id: node.value for node in nodes if isinstance(node, ast.Assign)
                     and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                     and isinstance(node.value, ast.Dict)}
            for node in nodes:
                if not isinstance(node, ast.Call):
                    continue
                function = node.func
                starts = ((isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name)
                           and function.value.id == "subprocess" and function.attr in STARTERS)
                          or (isinstance(function, ast.Name) and function.id == "run_bounded"))
                for keyword in node.keywords if starts else ():
                    built = keyword.value if isinstance(keyword.value, ast.Dict) else bound.get(
                        getattr(keyword.value, "id", None))
                    if keyword.arg == "env" and built is not None and None not in built.keys:
                        findings.append(f"{path}:{node.lineno}: an environment with no base starts a process that "
                                        "cannot load Winsock on Windows; unpack windows_environment()")
    return findings


@pytest.mark.reads_repository
def test_ac189_the_suite_writes_lf_decodes_utf8_and_reads_liveness_from_the_lock():
    _, texts, _, _ = repository_layout(REPO)
    tests = {path: text for path, text in texts.items() if path.startswith("tests/")}
    findings = harness_findings(tests) + environment_findings(tests)
    assert findings == [], "AC-189:\n" + "\n".join(findings)


@pytest.mark.parametrize("text, expected", [
    pytest.param("path.write_text('x', 'utf-8')\n", "tests/planted.py:1: write_text(", id="write-text"),
    pytest.param("subprocess.run(['git'], text=True)\n", "tests/planted.py:1: text=True", id="text-mode"),
    pytest.param("os.kill(pid, 0)\n", "tests/planted.py:1: os.kill(pid, 0)", id="kill-zero"),
    pytest.param("path.read_text()\n", "tests/planted.py:1: read_text()", id="read-locale"),
    pytest.param('SHIM = """with open(log, "a", encoding="utf-8") as out:\n    out.write(line)\n"""\n',
                 "tests/planted.py:1: a bare append", id="open-append-in-a-shim"),
    pytest.param('SHIM = """fd = os.open(log, os.O_WRONLY | os.O_APPEND | os.O_CREAT)"""\n',
                 "tests/planted.py:1: a bare append", id="o-append-in-a-shim"),
    pytest.param("subprocess.run(['git'], input='x', encoding='utf-8')\n", "tests/planted.py:1: a text input=",
                 id="text-input"),
])
def test_ac189_a_planted_harness_defect_is_found(text, expected):
    findings = harness_findings({"tests/planted.py": text})
    assert len(findings) == 1 and findings[0].startswith(expected), findings



@pytest.mark.parametrize("text, expected", [
    pytest.param("subprocess.run(['git'], env={'PATH': '/usr/bin'})\n", 1, id="display"),
    pytest.param("def f():\n    env = {'PATH': '/usr/bin'}\n    run_bounded(['git'], env=env)\n", 3, id="bound"),
    pytest.param("subprocess.Popen(['git'], env={'PATH': '/usr/bin', **windows_environment()})\n", None,
                 id="based"),
    pytest.param("world.tessr(repo, 'status', env={'NO_COLOR': '1'})\n", None, id="not-a-start"),
])
def test_ac189_a_planted_environment_with_no_base_is_found(text, expected):
    findings = environment_findings({"tests/planted.py": text})
    if expected is None:
        assert findings == [], findings
    else:
        assert len(findings) == 1 and findings[0].startswith(f"tests/planted.py:{expected}: an environment"), \
            findings


ONE_SYSTEM = frozenset({"_posixsubprocess", "_winapi", "crypt", "curses", "fcntl", "grp", "msvcrt", "nis", "nt", "ossaudiodev",
                        "posix", "pty", "pwd", "readline", "resource", "spwd", "syslog", "termios", "tty", "winreg",
                        "winsound"})
"""The modules of the standard library that Windows, or every other system, lacks."""


def one_system_imports(texts: dict[str, str]) -> list[str]:
    """The imports of `ONE_SYSTEM` that a file runs, unconditionally, as it is read: on a system that lacks the module,
    pytest stops there, before any mark of the file can skip its tests, and the whole run is red."""
    return [f"{path}:{node.lineno}: {name} is not on every system; import it in the function that needs it"
            for path, text in sorted(texts.items()) for node in ast.parse(text).body
            for name in ([alias.name for alias in node.names] if isinstance(node, ast.Import) else
                         [node.module] if isinstance(node, ast.ImportFrom) and not node.level else [])
            if name.partition(".")[0] in ONE_SYSTEM]


@pytest.mark.reads_repository
def test_each_file_of_the_tests_can_be_read_on_every_system():
    _, texts, _, _ = repository_layout(REPO)
    assert one_system_imports({path: text for path, text in texts.items() if path.startswith("tests/")}) == []


@pytest.mark.parametrize("text, found", [
    pytest.param("import os\nimport resource\n", 1, id="at-the-top"),
    pytest.param("import os, fcntl\n", 1, id="beside-another"),
    pytest.param("from termios import tcgetattr\n", 1, id="a-name-of-it"),
    pytest.param("def f():\n    import resource\n", 0, id="in-a-function"),
    pytest.param("if os.name == 'nt':\n    import msvcrt\n", 0, id="under-its-system"),
])
def test_a_planted_import_of_one_system_is_found(text, found):
    assert len(one_system_imports({"tests/planted.py": text})) == found
