"""AC-16 install: `uv tool install` from the repository yields a working `tessr`; the pre-commit framework,
installing the repository through its `.pre-commit-hooks.yaml`, runs `tessr check` on the staged tree; and
AC-218: the VS Code extension installs as its README prints, with AC-217's and AC-222's halves of the manifest;
AC-228, the extension's terminal links, and AC-232, the extension's Markdown preview, the halves that run
under Node without VS Code; and AC-229, the Claude Code mod in `editors/claude-code`, whose kit tests and manifest
check `claude` runs; AC-239, every licence copy the licence it names, judged from the tree; and AC-311, an
installed copy reads its version from the one `METADATA` beside its package, loading neither the standard
library's metadata reader nor its TOML parser; and AC-588, the release train's version: one source, a wheel of the
tree with no `.git` stating the clone's, a local version on every commit but a release commit, the cloud plugin pinned
to the last release, and a development release installed by its exact pin.

AC-218's steps need Node, npm and the npm registry, so each skips naming what it lacks, and every Node on the `PATH`
counts: one of 22 or later runs the steps, one below 22 proves the refusal. The steps never reach a VS Code in use: the
one `code` they run gets a sandbox's directories and no IPC handle (`isolated_code`). AC-229's runs need Claude Code's
`claude` on the `PATH` and skip naming it when there is none, except in the tests workflow, which installs a pinned
Claude Code and fails them instead (CONTRIBUTING.md)."""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from functools import cache
from pathlib import Path, PurePosixPath

import pytest

from support.builds import built_wheel, installed_from, loaded_modules
from support.lsp import Session
from support.required import REQUIRE, TOOLS, absent
from support.world import (EXAMPLE_REGISTRIES, REPO, clone_under_test, executable, local_repo_with, path_first, run_bounded,
                           venv_executable, write_lf)
from tessr.citations.citations import scan_bytes, token_pattern


def find_uv() -> str | None:
    beside = executable(Path(sys.executable).parent, "uv")
    return str(beside) if beside.exists() else shutil.which("uv")



# -- AC-311 an installed copy's version, read beside its package -------------------------------------------------

@pytest.fixture(scope="module")
def wheel(tmp_path_factory) -> Path:
    return built_wheel(tmp_path_factory.mktemp("wheel"))


INSTALLED_VERSION = "7.7.7"
"""The `Version:` the installed copy's `METADATA` is rewritten to state: no other source of the version holds it."""


def installed_copy(world, wheel: Path) -> tuple[Path, Path, dict[str, str]]:
    """A virtual environment holding tessr installed from `wheel`, its `METADATA` stating `INSTALLED_VERSION`; its
    package directory; and the environment a run of it is given, with no `PYTHONPATH`."""
    venv = world.root / "venv"
    package = installed_from(wheel, venv)
    (metadata,) = package.parent.glob("tessr-*.dist-info/METADATA")
    text = metadata.read_bytes().decode("utf-8")
    stated = re.search(r"^Version: (.*)$", text, re.MULTILINE)
    assert stated is not None, f"{metadata} states no Version: line"
    metadata.write_bytes(text.replace(stated.group(0), f"Version: {INSTALLED_VERSION}", 1).encode("utf-8"))
    return venv, package, {key: value for key, value in world.env.items() if key != "PYTHONPATH"}


def install_refusal(package: Path) -> list[str]:
    """`E-INSTALL` as the CLI writes it at `package` (ADR-3.2)."""
    return [f"tessr: error[E-INSTALL]: {package.resolve().as_posix()}: this copy of tessr was never installed, so it "
            "has no version; expected an installed package, found a copy of the package with no metadata.",
            "  next: install it: pip install <the project directory>; for a checkout you edit: pip install -e <the project directory>"]


@pytest.mark.reads_repository
def test_ac311_an_installed_copy_names_the_version_of_the_metadata_beside_its_package(world, wheel):
    """AC-311: `tessr --version` and the engine an installed `tessr status` starts name the `Version:` of the one
    `tessr-<version>.dist-info` beside the package directory."""
    venv, package, env = installed_copy(world, wheel)
    tessr = str(venv_executable(venv, "tessr"))
    told = run_bounded([tessr, "--version"], cwd=world.root, env=env, capture_output=True, encoding="utf-8")
    assert (told.returncode, told.stderr) == (0, ""), told.stderr
    assert told.stdout.startswith(f"tessr {INSTALLED_VERSION}, build "), told.stdout
    clone = world.clone(world.seeded_remote(), "clone")
    try:
        status = run_bounded([tessr, "status", "--json"], cwd=clone, env=env, capture_output=True, encoding="utf-8")
        assert status.returncode == 0, status.stderr
        assert json.loads(status.stdout)["engine_version"] == INSTALLED_VERSION, status.stdout
    finally:
        run_bounded([tessr, "system", "engine", "stop"], cwd=clone, env=env, capture_output=True)


@pytest.mark.reads_repository
@pytest.mark.parametrize("planted", ["none", "a second one", "only on another path entry"])
def test_ac311_an_installed_copy_without_exactly_one_metadata_beside_it_refuses_e_install(world, wheel, planted):
    """AC-311: with no `tessr-<version>.dist-info` beside the package directory (removed, or moved to another entry
    of `sys.path`, where a search of the installed metadata would find it), or with a second one placed there, every
    command refuses `E-INSTALL`, exit 2, located at the package directory, in text and as `--json`, and starts no
    engine."""
    venv, package, env = installed_copy(world, wheel)
    (dist_info,) = package.parent.glob("tessr-*.dist-info")
    if planted == "a second one":
        shutil.copytree(dist_info, package.parent / "tessr-0.0.1.dist-info")
    elif planted == "only on another path entry":
        elsewhere = world.root / "elsewhere"
        elsewhere.mkdir()
        dist_info.rename(elsewhere / dist_info.name)
        env = {**env, "PYTHONPATH": str(elsewhere)}
    else:
        shutil.rmtree(dist_info)
    tessr = str(venv_executable(venv, "tessr"))
    repo = world.repo("repo")
    for argv in (["--version"], ["status"], ["check"]):
        text = run_bounded([tessr, *argv], cwd=repo, env=env, capture_output=True, encoding="utf-8")
        assert (text.returncode, text.stdout, text.stderr.splitlines()) == (2, "", install_refusal(package)), \
            f"tessr {' '.join(argv)} with {planted} beside {package}: exit {text.returncode}, {text.stdout!r}, " \
            f"{text.stderr!r}"
    data = run_bounded([tessr, "status", "--json"], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert (data.returncode, data.stderr) == (2, ""), data.stderr
    assert json.loads(data.stdout)["error"]["code"] == "E-INSTALL", data.stdout
    assert not (repo / ".git/tessera/engine.log").exists(), f"an engine was started with {planted} beside {package}"


@pytest.mark.reads_repository
def test_ac311_status_loads_no_metadata_reader_installed_and_only_tomllib_from_a_source_tree(world, wheel):
    """AC-311: an installed copy's `tessr status`, its engine running, loads neither `importlib.metadata` nor
    `tomllib` in the whole of its process, so none before its request; run from the source tree under test, it loads
    `tomllib` and not `importlib.metadata`."""
    venv, package, env = installed_copy(world, wheel)
    python = str(venv_executable(venv, "python"))
    tessr = str(venv_executable(venv, "tessr"))
    clone = world.clone(world.seeded_remote(), "clone")
    try:
        assert run_bounded([tessr, "status"], cwd=clone, env=env, capture_output=True).returncode == 0
        where = run_bounded([python, "-c", "import tessr; print(tessr.__file__)"], env=env, capture_output=True,
                            encoding="utf-8")
        assert Path(where.stdout.strip()).parent == package, f"the probe imported tessr from {where.stdout!r}"
        told, loaded, names = loaded_modules(["status"], clone, env, python)
        assert told.startswith("0 "), f"the installed tessr status: {told}"
        assert "tessr.doors.client" in loaded, f"the installed tessr status sent no request: {loaded}"
        unneeded = [name for name in ("importlib.metadata", "tomllib") if name in names]
        assert not unneeded, f"the installed tessr status loaded {unneeded}; it reads its version with neither"
    finally:
        run_bounded([tessr, "system", "engine", "stop"], cwd=clone, env=env, capture_output=True)
    try:
        told, loaded, names = loaded_modules(["status"], clone, world.env)
        assert told.startswith("0 "), f"tessr status from the source tree: {told}"
        assert "tomllib" in names, "tessr status from the source tree read its version without tomllib"
        assert "importlib.metadata" not in names, "tessr status from the source tree loaded importlib.metadata"
    finally:
        world.tessr(clone, "system", "engine", "stop")


@pytest.mark.reads_repository
@pytest.mark.skipif(find_uv() is None, reason="uv is not installed")
def test_ac16_uv_tool_install(world, tmp_path, launcher_environment):
    """uv's download cache is the launcher's, under the launcher's home directory, never the sandbox's empty one."""
    env = {key: value for key, value in world.env.items() if key != "PYTHONPATH"}
    home = launcher_environment["USERPROFILE" if os.name == "nt" else "HOME"]
    cache = launcher_environment.get("UV_CACHE_DIR") or str(Path(home) / ".cache/uv")
    env.update({"UV_TOOL_DIR": str(tmp_path / "tools"), "UV_TOOL_BIN_DIR": str(tmp_path / "bin"), "UV_CACHE_DIR": cache})
    install = subprocess.run([find_uv(), "tool", "install", "--python", sys.executable, str(REPO)],
                             env=env, capture_output=True, encoding="utf-8", timeout=600)
    assert install.returncode == 0, install.stderr
    tessr = executable(tmp_path / "bin", "tessr")
    assert tessr.exists(), f"no tessr in {tmp_path / 'bin'}: {install.stderr}"
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    run_env = {**env, "PATH": path_first(tmp_path / "bin", env["PATH"])}
    status = subprocess.run([str(tessr), "status"], cwd=clone, env=run_env, capture_output=True, encoding="utf-8", timeout=120)
    try:
        assert status.returncode == 0, status.stderr
        assert status.stdout.startswith("mode: remote (origin)\n"), status.stdout
        unworded = subprocess.run([str(tessr), "mint", "dec", "Installed"], cwd=clone, env=run_env,
                                  capture_output=True, encoding="utf-8", timeout=120)
        assert unworded.returncode == 1 and "error[E-ALLOC-ABSENT]" in unworded.stderr, "no Ledger starts with no word"
        word = [part for key in tomllib.loads(EXAMPLE_REGISTRIES)["registries"] for part in ("--new-ledger", key)]
        start = subprocess.run([str(tessr), "setup", "converge", *word], cwd=clone, env=run_env,
                               capture_output=True, encoding="utf-8", timeout=120)
        assert start.returncode == 0, start.stderr
        mint = subprocess.run([str(tessr), "mint", "dec", "Installed"], cwd=clone, env=run_env,
                              capture_output=True, encoding="utf-8", timeout=120)
        assert mint.returncode == 0 and mint.stdout == "DEC-1\tdocs/dec/DEC-1.md\n", mint.stderr
    finally:
        subprocess.run([str(tessr), "system", "engine", "stop"], cwd=clone, env=run_env, capture_output=True, timeout=60)


REINSTALL_LINE = "uv tool install --reinstall tessr"
"""The move from main's build to the releases (ADR-26.2.18)."""


def release_source(root: Path) -> Path:
    """The tree under test as a release builds it: its package, readme and licences, its `pyproject.toml` stating the
    version without the local label `+unreleased` (the release workflow's rule)."""
    for name in ("src/tessr", "LICENSES"):
        shutil.copytree(REPO / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("LICENSE", "docs/pypi/README.md"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / name, root / name)
    stated = (REPO / "pyproject.toml").read_text("utf-8")
    version = tomllib.loads(stated)["project"]["version"]
    assert version.endswith("+unreleased"), f"the tree under test states {version}, not a version +unreleased"
    write_lf(root / "pyproject.toml", stated.replace(f'version = "{version}"', f'version = "{version[:-11]}"'))
    return root


NO_INDEX = "http://127.0.0.1:1/simple"
"""An index where nothing listens, in the real one's place: a uv that asks an index for `tessr` fails, whatever the real one
serves that day."""


class Uv:
    """uv with a tool folder of its own and an index, a folder, that serves the release of the tree under test, so no
    test reads the real one."""

    def __init__(self, world, tmp_path: Path):
        release = built_wheel(tmp_path / "index", release_source(tmp_path / "release"))
        self.release = release.name.split("-")[1]
        self.tessr = executable(tmp_path / "bin", "tessr")
        write_lf(tmp_path / "uv.toml", "no-index = true\n")
        self.env = {**{key: value for key, value in world.env.items() if key != "PYTHONPATH"},
                    "UV_TOOL_DIR": str(tmp_path / "tools"), "UV_TOOL_BIN_DIR": str(tmp_path / "bin"),
                    "UV_CACHE_DIR": str(tmp_path / "uv-cache"), "UV_PYTHON": sys.executable, "UV_CONFIG_FILE": str(tmp_path / "uv.toml"),
                    "UV_FIND_LINKS": str(release.parent), "UV_DEFAULT_INDEX": NO_INDEX}

    def run(self, line: str) -> None:
        program, *argv = shlex.split(line)
        assert program == "uv", line
        done = run_bounded([find_uv(), *argv], env=self.env, capture_output=True, encoding="utf-8")
        assert done.returncode == 0, f"{line}: exit {done.returncode}: {done.stderr}"

    def version(self) -> str:
        printed = run_bounded([str(self.tessr), "--version"], env=self.env, capture_output=True, encoding="utf-8")
        assert printed.returncode == 0, printed.stderr
        return printed.stdout.split(" ", 1)[1].split(",", 1)[0]


@pytest.mark.reads_repository
@pytest.mark.skipif(find_uv() is None, reason="uv is not installed")
def test_ac463_the_reinstall_line_replaces_mains_build_with_the_release(world, tmp_path):
    """Main's build states a version with the local label `+unreleased`; the release's has none."""
    uv = Uv(world, tmp_path)
    uv.run(f"uv tool install {shlex.quote(str(built_wheel(tmp_path / 'git-build')))}")
    assert uv.version() == f"{uv.release}+unreleased"
    uv.run(REINSTALL_LINE)
    assert uv.version() == uv.release


@pytest.mark.reads_repository
@pytest.mark.skipif(find_uv() is None, reason="uv is not installed")
@pytest.mark.skipif(os.name == "nt", reason="the hook is run by its own #!/bin/sh")
def test_ac463_the_line_a_hook_that_finds_no_tessr_prints_installs_the_release(world, tmp_path):
    repo = local_repo_with(world, {"docs/readme.md": "# Readme\n"}, name="hooked")
    assert world.tessr(repo, "setup", "hooks").code == 0
    bare = tmp_path / "no-tessr"
    bare.mkdir()
    refused = run_bounded([str(repo / ".git/hooks/pre-commit")], cwd=repo, env={**world.env, "PATH": str(bare)},
                          capture_output=True, encoding="utf-8")
    told = [line.removeprefix("  next: ") for line in (refused.stdout + refused.stderr).splitlines()
            if line.startswith("  next: ")]
    assert refused.returncode != 0 and len(told) == 1, (refused.returncode, refused.stdout, refused.stderr)
    uv = Uv(world, tmp_path)
    assert not uv.tessr.exists()
    uv.run(told[0])
    assert uv.version() == uv.release


@pytest.mark.reads_repository
def test_the_pre_commit_framework_runs_check_on_the_staged_tree(world, tmp_path):
    """`pre-commit try-repo` installs this repository by its `.pre-commit-hooks.yaml` and runs the hook in a clone
    whose index holds one dangling citation: the hook prints check's finding and the framework exits 1; with the
    citation unstaged it exits 0."""
    framework = shutil.which("pre-commit", path=path_first(Path(sys.executable).parent, os.environ.get("PATH", "")))
    if framework is None:
        absent("pre-commit", "the pre-commit framework is not installed")
    if os.path.splitdrive(REPO)[0].lower() != os.path.splitdrive(tmp_path)[0].lower():
        pytest.skip("pre-commit rewrites the repository's path relative to the clone, which a path on another drive "
                    "cannot be (a Windows runner's checkout on D:, its temporary directory on C:)")
    env = {key: value for key, value in world.env.items() if key != "PYTHONPATH"}
    env["PRE_COMMIT_HOME"] = str(tmp_path / "pre-commit-home")
    remote = world.seeded_remote()
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / "notes.md", "# Notes\n\nSee DEC-77.\n")
    world.git(clone, "add", "notes.md")

    def hook() -> subprocess.CompletedProcess:
        return subprocess.run([framework, "try-repo", str(REPO), "tessr-check"], cwd=clone, env=env,
                              capture_output=True, encoding="utf-8", timeout=900)

    red = hook()
    assert red.returncode == 1, f"exit {red.returncode}\n{red.stdout}{red.stderr}"
    assert "error[E-CITE-UNKNOWN]: notes.md:3:5: DEC-77 was never allocated" in red.stdout, red.stdout + red.stderr
    world.git(clone, "rm", "-q", "--cached", "notes.md")
    green = hook()
    assert green.returncode == 0, f"exit {green.returncode}\n{green.stdout}{green.stderr}"


@pytest.mark.reads_repository
def test_the_pre_commit_frameworks_manifest_runs_each_hooks_command_at_its_own_stage():
    """ADR-26.2.18: `tessr-check` runs `tessr system pre-commit` at the `pre-commit` stage alone, and
    `tessr-check-merge` runs `tessr system pre-merge-commit` at the `pre-merge-commit` stage; neither reads file
    names, and each runs at every commit or merge of its stage."""
    import yaml  # a test tool (.github/test-requirements.txt), read by this test alone

    hooks = yaml.safe_load((REPO / ".pre-commit-hooks.yaml").read_text("utf-8"))
    assert [(hook["id"], hook["entry"], hook["stages"], hook["pass_filenames"], hook["always_run"])
            for hook in hooks] == [
        ("tessr-check", "tessr system pre-commit", ["pre-commit"], False, True),
        ("tessr-check-merge", "tessr system pre-merge-commit", ["pre-merge-commit"], False, True)], hooks


# -- AC-217, AC-218: the VS Code extension -----------------------------------------------------------------------

EXTENSION = "editors/vscode"
GUIDE = "docs/user-guide/005-your-editor.md"
STEPS = ["cd editors/vscode", "npm ci", "npm run package", "code --install-extension tessera.vsix --force"]
PACKAGED = ("extension/extension.js", "extension/preview.js", "extension/preview.css", "extension/package.json",
            "extension/node_modules/vscode-languageclient/node.js")
LOCK = f"{EXTENSION}/package-lock.json"
UNREACHABLE = re.compile(r"\b(ENOTFOUND|EAI_AGAIN|ECONNREFUSED|ECONNRESET|ETIMEDOUT|ENETUNREACH|EHOSTUNREACH)\b")
NETWORK_ENVIRONMENT = ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
                       "NPM_CONFIG_REGISTRY")


def install_steps(text: str) -> list[str]:
    """The lines of the first fenced block after a text's `Install, from a clean clone` (a README's) or `From a clone
    of that repository` (the User guide's)."""
    found = re.search(r"(?:Install, from a clean clone|From a clone of that repository).*?\n```\n(.*?)\n```\n", text,
                      re.DOTALL)
    assert found is not None, "no install block"
    return found.group(1).split("\n")


def packaged_findings(names: list[str]) -> list[str]:
    """AC-218 over the names of a `.vsix`: what it must hold and must not."""
    findings = [f"{name}: missing" for name in PACKAGED if name not in names]
    for name in names:
        base = PurePosixPath(name).name
        if ("@vscode/vsce" in name or "node_modules/markdown-it/" in name or base in (".npmrc", "package-lock.json")
                or base.endswith(".vsix")):
            findings.append(f"{name}: must not be packaged")
    return findings


def lock_citations(data: bytes) -> list[str]:
    declared = tomllib.loads((REPO / ".tessera/registries.toml").read_text("utf-8"))["registries"]
    pattern = token_pattern([registry["prefix"] for registry in declared.values()],
                            [registry["prefix"] for registry in declared.values()
                             if registry.get("cite_policy", "relaxed") == "relaxed"])
    return [citation.location for citation in scan_bytes(LOCK, data, pattern)]


@cache
def nodes() -> tuple[tuple[int, str], ...]:
    found = []
    for directory in dict.fromkeys(os.environ.get("PATH", "").split(os.pathsep)):
        program = executable(Path(directory), "node")
        if directory and program.is_file():
            version = subprocess.run([str(program), "--version"], capture_output=True, encoding="utf-8", timeout=60)
            if version.returncode == 0:
                found.append((int(version.stdout.strip().lstrip("v").split(".")[0]), directory))
    return tuple(found)


def node_env(world, directory: str) -> dict[str, str]:
    """The sandbox's environment, this Node first, and npm's way out; never the terminal's IPC handles."""
    env = {**world.env, "PATH": path_first(Path(directory), world.env["PATH"]), "npm_config_fetch_retries": "1",
           **{name: os.environ[name] for name in NETWORK_ENVIRONMENT if name in os.environ}}
    assert "VSCODE_IPC_HOOK_CLI" not in env, "a VS Code terminal's handle would forward `code` to that window"
    return env


def find_npm(env: dict[str, str]) -> str:
    found = shutil.which("npm", path=env["PATH"])
    if found is None:
        pytest.skip("AC-218 needs npm on the PATH, and there is none")
    return found


def isolated_code(data: Path) -> list[str]:
    """`code` with its state under `data`, or a skip naming why none can be. VS Code's remote `code` is a shim that
    forwards to the window behind it, so its sibling `code-server` runs in its place; and a `code` of the Windows side,
    seen from WSL, reaches that side's installation whatever it is told. Neither may ever run here."""
    found = shutil.which("code")
    if found is None:
        pytest.skip("AC-218 ran every step but the last: no `code` on the PATH")
    program = Path(found).resolve()
    if program.is_relative_to("/mnt"):
        pytest.skip(f"AC-218 ran every step but the last: {program} is the Windows side's `code`, never isolated")
    if program.parent.name == "remote-cli":
        server = program.parent.parent / "code-server"
        if not server.is_file():
            pytest.skip(f"AC-218 ran every step but the last: no code-server beside the forwarding shim {program}")
        return [str(server), "--server-data-dir", str(data)]
    return [found, "--user-data-dir", str(data)]


@pytest.mark.reads_repository
def test_ac217_the_manifest_underlines_the_token_and_the_extension_holds_no_logic_for_it():
    """AC-217's underline, AC-220's definition rule and AC-223's two rules, red for a refused citation and grey
    italic for a retired one, all with no underline; the manifest declares no modifier of its own (`refused` is the
    server's legend, AC-223)."""
    manifest = json.loads((REPO / EXTENSION / "package.json").read_text("utf-8"))
    assert manifest["contributes"]["configurationDefaults"] == {
        "[markdown]": {"editor.semanticHighlighting.enabled": True},
        "editor.semanticTokenColorCustomizations": {"rules": {
            "enumMember:markdown": {"underline": True},
            "enumMember.declaration:markdown": {"foreground": "#A05EE0", "bold": True, "underline": False},
            "enumMember.refused:markdown": {"foreground": "#CC5867", "underline": False},
            "enumMember.deprecated:markdown": {"foreground": "#7F7F7F", "italic": True, "underline": False}}},
    }, manifest["contributes"]
    assert "semanticTokenModifiers" not in manifest["contributes"], manifest["contributes"]
    glue = (REPO / EXTENSION / "extension.js").read_text("utf-8").lower()
    # The one semantic name the glue holds is the middleware that hears the editor's tokens answered, the preview's
    # trigger (ADR-25.2.4); it builds, decodes and decorates none.
    assert glue.count("semantic") == glue.count("providedocumentsemantictokens") == 1, glue
    assert not [word for word in ("decoration", "documentlink") if word in glue], glue


@pytest.mark.reads_repository
def test_ac222_the_extension_starts_only_in_a_window_holding_a_tessera_clone_and_holds_no_logic_for_it():
    """The editor's manifest line decides where the server starts, a folder holding a Tessera clone at its root or
    below it, and the glue searches that line's glob, read from its manifest, in each folder of the window; which
    documents the server answers for stays the server's (ADR-25.2.1), so the glue names no Tessera path."""
    manifest = json.loads((REPO / EXTENSION / "package.json").read_text("utf-8"))
    assert manifest["activationEvents"] == ["workspaceContains:**/.tessera/registries.toml"], \
        manifest["activationEvents"]
    glue = (REPO / EXTENSION / "extension.js").read_text("utf-8").lower()
    assert not [word for word in ("registries.toml", ".tessera", "showmessage") if word in glue], glue
    assert "packagejson" in glue and "activationevents" in glue, glue


@pytest.mark.reads_repository
def test_ac218_the_manifest_steps_and_lockfile_are_the_declared_ones():
    """The half of AC-218 that needs no Node: it runs everywhere, so a machine without one still judges the pins."""
    root = REPO / EXTENSION
    manifest = json.loads((root / "package.json").read_text("utf-8"))
    assert f"{manifest['publisher']}.{manifest['name']}" == "coderoast.tessera", manifest
    assert manifest["repository"]["directory"] == EXTENSION, manifest["repository"]
    assert manifest["engines"]["node"] == ">=22", manifest["engines"]
    assert manifest["license"] == "BUSL-1.1", manifest.get("license")
    assert (root / "LICENSE").read_bytes() == (REPO / "LICENSE").read_bytes(), "the packaged licence is not the repository's"
    assert manifest["scripts"]["package"] == "vsce package --out tessera.vsix", manifest["scripts"]
    assert manifest["devDependencies"] == {"@vscode/vsce": "4.1.0", "markdown-it": "14.3.2"}, manifest["devDependencies"]
    assert manifest["dependencies"] == {"vscode-languageclient": "9.0.1"}, manifest["dependencies"]
    assert "files" not in manifest and not (root / ".vscodeignore").exists(), "a files list drops node_modules"
    assert (root / ".npmrc").read_bytes() == b"engine-strict=true\n"
    assert install_steps((root / "README.md").read_text("utf-8")) == STEPS
    assert install_steps((REPO / GUIDE).read_text("utf-8")) == STEPS
    locked = json.loads((root / "package-lock.json").read_text("utf-8"))["packages"]
    assert locked[""]["version"] == manifest["version"], locked[""]
    assert locked[""]["license"] == manifest["license"], locked[""]
    assert locked[""]["devDependencies"] == manifest["devDependencies"], locked[""]
    assert locked[""]["dependencies"] == manifest["dependencies"], locked[""]
    assert locked[""]["engines"]["node"] == ">=22", locked[""]
    assert locked["node_modules/@vscode/vsce"]["version"] == "4.1.0"
    assert locked["node_modules/vscode-languageclient"]["version"] == "9.0.1"
    assert locked["node_modules/markdown-it"]["version"] == "14.3.2" and locked["node_modules/markdown-it"]["dev"]
    data = (REPO / LOCK).read_bytes()
    assert lock_citations(data) == []
    assert lock_citations(data + b"\nAC-1\n"), "the scan finds no citation it should"


@pytest.mark.parametrize("names, expected", [
    pytest.param([*PACKAGED, "extension/extension.vsixmanifest", "[Content_Types].xml"], [], id="as-built"),
    pytest.param(PACKAGED[1:], [f"{PACKAGED[0]}: missing"], id="no-glue"),
    pytest.param([*PACKAGED, "extension/node_modules/@vscode/vsce/package.json"],
                 ["extension/node_modules/@vscode/vsce/package.json: must not be packaged"], id="the-packager"),
    pytest.param([*PACKAGED, "extension/node_modules/markdown-it/package.json"],
                 ["extension/node_modules/markdown-it/package.json: must not be packaged"], id="the-test-engine"),
    pytest.param([*PACKAGED, "extension/.npmrc"], ["extension/.npmrc: must not be packaged"], id="npmrc"),
    pytest.param([*PACKAGED, "extension/package-lock.json"], ["extension/package-lock.json: must not be packaged"],
                 id="lockfile"),
    pytest.param([*PACKAGED, "extension/tessera.vsix"], ["extension/tessera.vsix: must not be packaged"], id="itself"),
])
def test_ac218_a_planted_vsix_name_is_found(names, expected):
    assert packaged_findings(names) == expected


@pytest.mark.parametrize("found, beside, expected", [
    pytest.param("bin/remote-cli/code", "bin/code-server", ["bin/code-server", "--server-data-dir"],
                 id="forwarding-shim"),
    pytest.param("bin/remote-cli/code", None, "no code-server beside the forwarding shim", id="forwarding-shim-alone"),
    pytest.param("bin/code", None, ["bin/code", "--user-data-dir"], id="local"),
    pytest.param("/mnt/c/Users/me/Microsoft VS Code/bin/code", None, "the Windows side's `code`", id="windows-side",
                 marks=pytest.mark.skipif(os.name == "nt", reason="a WSL path")),
])
def test_ac218_the_code_chosen_cannot_reach_a_vs_code_in_use(tmp_path, monkeypatch, found, beside, expected):
    """The tripwire of the one way the steps could touch an installed VS Code, proved without running any `code`."""
    root = tmp_path.resolve()
    for name in (found, beside):
        if name is not None and not name.startswith("/"):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            write_lf(root / name, "")
    monkeypatch.setattr(shutil, "which", lambda name: str(root / found))
    if isinstance(expected, str):
        with pytest.raises(pytest.skip.Exception, match=re.escape(expected)):
            isolated_code(root / "data")
    else:
        assert isolated_code(root / "data") == [str(root / expected[0]), expected[1], str(root / "data")]


@pytest.mark.reads_repository
def test_ac218_the_steps_run_as_the_readme_prints_them(world, tmp_path):
    current = [directory for major, directory in nodes() if major >= 22]
    if not current:
        pytest.skip(f"AC-218 needs Node 22 or later on the PATH, found majors {[major for major, _ in nodes()]}")
    env = node_env(world, current[0])
    npm = find_npm(env)
    clone = tmp_path / "clone"
    clone_under_test(clone)
    locked = (clone / LOCK).read_bytes()
    cd, ci, package, install = install_steps((clone / EXTENSION / "README.md").read_text("utf-8"))
    cwd = clone / shlex.split(cd)[1]

    def run(*argv: str) -> subprocess.CompletedProcess:
        return subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                              timeout=600)

    def passed(step: subprocess.CompletedProcess) -> subprocess.CompletedProcess:
        assert step.returncode == 0, f"{step.args} exited {step.returncode}:\n{step.stdout}\n{step.stderr}"
        return step

    installed = run(npm, *shlex.split(ci)[1:])
    if installed.returncode != 0 and (reason := UNREACHABLE.search(installed.stderr + installed.stdout)):
        pytest.skip(f"AC-218 needs the npm registry, unreachable here: {reason.group(1)}")
    passed(installed)
    assert (clone / LOCK).read_bytes() == locked, "npm ci changed package-lock.json"
    for build in ("first", "second"):
        passed(run(npm, *shlex.split(package)[1:]))
        with zipfile.ZipFile(cwd / "tessera.vsix") as vsix:
            assert packaged_findings(vsix.namelist()) == [], f"the {build} `npm run package`"
    assert world.git(clone, "status", "--porcelain") == "", "the steps left the tree dirty"
    code = isolated_code(tmp_path / "code-data")
    extensions = tmp_path / "extensions"
    isolated = [*code, "--extensions-dir", str(extensions)]
    passed(run(*isolated, *shlex.split(install)[1:]))
    listed = passed(run(*isolated, "--list-extensions")).stdout.split()
    assert "coderoast.tessera" in listed, listed
    assert list(extensions.glob("coderoast.tessera-*")), f"nothing landed in the isolated {extensions}"
    assert world.git(clone, "status", "--porcelain") == "", "the last step left the tree dirty"


@pytest.mark.reads_repository
def test_ac228_the_manifest_requires_the_first_vs_code_whose_stable_api_has_shell_integration():
    """`engines.vscode` `^1.93.0` (AC-228): `terminal.shellIntegration.cwd`, the directory a line is
    read in, is absent from 1.92's `vscode.d.ts`. The lockfile's root carries the same pin, as `npm ci` checks."""
    manifest = json.loads((REPO / EXTENSION / "package.json").read_text("utf-8"))
    assert manifest["engines"] == {"vscode": "^1.93.0", "node": ">=22"}, manifest["engines"]
    locked = json.loads((REPO / LOCK).read_text("utf-8"))["packages"][""]
    assert locked["engines"] == manifest["engines"], locked["engines"]


@pytest.mark.reads_repository
def test_ac218_a_node_below_22_is_refused_naming_the_version(world, tmp_path):
    """`npm ci` over the three files that decide it: refused before anything is fetched, so no registry is needed. Only
    a real old Node proves it: npm's own `node-version` setting does not reach this check (measured at npm 9.2.0)."""
    old = [directory for major, directory in nodes() if major < 22]
    if not old:
        pytest.skip(f"AC-218's refusal needs a Node below 22 on the PATH, found {[major for major, _ in nodes()]}")
    env = node_env(world, old[0])
    npm = find_npm(env)
    for name in ("package.json", "package-lock.json", ".npmrc"):
        shutil.copyfile(REPO / EXTENSION / name, tmp_path / name)
    result = subprocess.run([npm, "ci"], cwd=tmp_path, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                            encoding="utf-8", timeout=300)
    assert result.returncode != 0, result.stdout
    assert "EBADENGINE" in result.stderr and ">=22" in result.stderr, result.stderr
    assert not (tmp_path / "node_modules").exists(), "the refusal left an install behind"


# -- AC-228, terminal links: the extension's half, as far as it runs without VS Code -------------------------------
# `extension.js` is loaded by Node with `vscode` and the language client replaced by recording fakes, and its terminal
# link provider is driven as VS Code drives it: what it sends `tessr system lsp`, with which directory and token, what it hands
# back, what a ctrl-click opens, and when it declares itself to its terminals. That VS Code draws those links, sends the
# cancellations and carries the variable into a Remote-WSL terminal is observed in a running window, not here.

LINKS_HARNESS = r"""
const Module = require("module");
const fs = require("fs");
const path = require("path");
const [extension, bin, planted, scratch] = process.argv.slice(2);
// The PATH the extension looks `tessr` up in: one absolute directory holding it.
process.env.PATH = bin;

class Uri {
  constructor(scheme, path) { this.scheme = scheme; this.path = path; }
  static file(path) { return new Uri("file", path); }
  static joinPath(base, ...parts) { return new Uri(base.scheme, [base.path, ...parts].join("/")); }
  toString() { return `${this.scheme}://${this.path}`; }
}

class RelativePattern {
  constructor(base, pattern) { this.base = base; this.pattern = pattern; }
}
// The manifest's own activation events, as VS Code hands them to the extension.
const MANIFEST = require(require("path").join(require("path").dirname(extension), "package.json"));

function load(world) {
  const vscode = {
    Uri,
    RelativePattern,
    ViewColumn: { Beside: -2 },
    workspace: {
      getConfiguration: () => ({ get: (key, fallback) => world.command ?? fallback }),
      workspaceFolders: [{ uri: Uri.file("/work/clone") }],
      findFiles: async (pattern) => [Uri.joinPath(pattern.base.uri, ".tessera/registries.toml")],
      onDidChangeWorkspaceFolders: () => ({ dispose() {} }),
      onDidChangeTextDocument: () => ({ dispose() {} }),
      onDidCloseTextDocument: () => ({ dispose() {} }),
    },
    commands: { registerCommand: () => ({ dispose() {} }) },
    TextEditorRevealType: { Default: 0, InCenter: 1, InCenterIfOutsideViewport: 2, AtTop: 3 },
    window: {
      showErrorMessage: (message) => { world.errors.push(message); },
      registerTerminalLinkProvider: (provider) => { world.provider = provider; return { dispose() {} }; },
      // A document already open in a tab keeps that tab's scroll: `selection` moves the cursor, not the view.
      showTextDocument: async (uri, options) => {
        world.opened.push({ uri: String(uri), options });
        const editor = {
          visibleRanges: [world.views[String(uri)] || { start: { line: 0, character: 0 }, end: { line: 33, character: 0 } }],
          revealRange(range, type) {
            world.revealed.push({ range, type });
            const [shown] = this.visibleRanges;
            const line = range.start.line;
            if (type === vscode.TextEditorRevealType.InCenterIfOutsideViewport && line >= shown.start.line && line <= shown.end.line) return;
            const half = Math.floor((shown.end.line - shown.start.line) / 2);
            this.visibleRanges = [{ start: { line: line - half, character: 0 }, end: { line: line + half, character: 0 } }];
          },
        };
        world.editors.push(editor);
        return editor;
      },
    },
  };
  class LanguageClient {
    constructor(id, name, server) {
      world.server = server;
      this.code2ProtocolConverter = { asUri: (uri) => uri.toString() };
      this.protocol2CodeConverter = { asLocation: (location) => ({ uri: new Uri("file", location.uri.slice(7)), range: location.range }) };
      this.outputChannel = { appendLine: (line) => world.logged.push(line) };
    }
    start() { return world.start().catch((error) => { world.failed = error.message; throw error; }); }
    stop() { return Promise.resolve(); }
    sendRequest(method, params, token) {
      world.requests.push({ method, params, tokenPassed: token === world.token });
      return world.answer(method, params, token);
    }
  }
  const original = Module._load;
  Module._load = function (request, parent, isMain) {
    if (request === "vscode") return vscode;
    if (request === "vscode-languageclient/node") return { LanguageClient, LSPErrorCodes };
    return original.call(this, request, parent, isMain);
  };
  delete require.cache[require.resolve(extension)];
  delete require.cache[require.resolve(require("path").join(require("path").dirname(extension), "preview.js"))];
  const loaded = require(extension);
  Module._load = original;
  return loaded;
}

const LSPErrorCodes = { RequestCancelled: -32800, ServerCancelled: -32802 };
const settled = async () => { for (let i = 0; i < 4; i++) await new Promise((resolve) => setImmediate(resolve)); };

function refusal(code, message) {
  return async () => { const error = new Error(message); error.code = code; throw error; };
}

function collection() {
  const held = { variables: {}, description: undefined, cleared: 0 };
  return {
    held,
    api: {
      set description(value) { held.description = value; },
      replace(name, value) { held.variables[name] = value; },
      clear() { held.variables = {}; held.cleared += 1; },
    },
  };
}

const LINKS = {
  links: [
    { start: 4, end: 9, tooltip: "ADR-3 · One engine per clone, thin doors · adr · docs/adr/ADR-003-engine.md:1 · bound",
      location: { uri: "file:///work/clone/docs/adr/ADR-003-engine.md", range: { start: { line: 0, character: 0 }, end: { line: 0, character: 0 } } } },
  ],
};

async function activated(start, answer, command) {
  const world = { requests: [], opened: [], logged: [], revealed: [], editors: [], views: {}, errors: [],
                  token: { isCancellationRequested: false }, start, answer, command };
  const env = collection();
  const extension = load(world);
  const context = { subscriptions: [], environmentVariableCollection: env.api,
                    extension: { packageJSON: MANIFEST } };
  const exported = extension.activate(context);
  await settled();
  const outcome = world.failed === undefined ? "started" : `refused: ${world.failed}`;
  return { world, env: env.held, outcome, plugin: typeof exported.extendMarkdownIt };
}

async function provided(terminal, answer = async () => LINKS) {
  const { world } = await activated(async () => undefined, answer);
  const links = await world.provider.provideTerminalLinks({ line: "see ADR-3 now", terminal }, world.token);
  return { links, requests: world.requests, logged: world.logged };
}

(async () => {
  const report = {};
  const started = await activated(async () => undefined, async () => LINKS);
  report.started = { outcome: started.outcome, variables: started.env.variables, described: typeof started.env.description === "string", plugin: started.plugin };
  report.server = started.world.server;
  // A `tessr` in the working directory and in a relative PATH entry, and no absolute directory holding one.
  const home = process.cwd();
  process.chdir(planted);
  process.env.PATH = ["", ".", "relative"].join(path.delimiter);
  const unfound = await activated(async () => undefined, async () => LINKS);
  process.chdir(home);
  process.env.PATH = bin;
  report.unfound = { server: unfound.world.server === undefined ? null : unfound.world.server, errors: unfound.world.errors,
                     variables: unfound.env.variables, provider: unfound.world.provider !== undefined };
  // A relative command, which a PATH directory would hold if it were joined to one.
  const relative = await activated(async () => undefined, async () => LINKS, "sub/tessr");
  report.relative = { server: relative.world.server === undefined ? null : relative.world.server, errors: relative.world.errors };
  // Earlier PATH directories holding a `tessr` that is not executable, then one that is a directory.
  process.env.PATH = [path.join(scratch, "noexec"), path.join(scratch, "directory"), bin].join(path.delimiter);
  report.skipped = (await activated(async () => undefined, async () => LINKS)).world.server;
  process.env.PATH = bin;
  // On Windows: which PATH entries are looked in, and the `.exe` taken. The file system answers for `C:\Tools` alone.
  const platform = Object.getOwnPropertyDescriptor(process, "platform");
  const { accessSync, statSync } = fs;
  const probed = [];
  Object.defineProperty(process, "platform", { value: "win32" });
  fs.accessSync = (file) => { probed.push(file); if (file !== "C:\\Tools\\tessr.exe") throw new Error(`ENOENT ${file}`); };
  fs.statSync = () => ({ isFile: () => true });
  process.env.PATH = ["C:bin", "\\rooted", "\\rooted\\bin", ".", "", "\\\\host\\share\\bin", "C:\\Tools", "C:\\Later"].join(";");
  try {
    report.windows = { server: (await activated(async () => undefined, async () => LINKS)).world.server, probed };
  } finally {
    Object.defineProperty(process, "platform", platform);
    Object.assign(fs, { accessSync, statSync });
    process.env.PATH = bin;
  }
  const failed = await activated(async () => { throw new Error("no tessr"); }, async () => LINKS);
  report.failed = { outcome: failed.outcome, variables: failed.env.variables, cleared: failed.env.cleared, plugin: failed.plugin };
  report.shell = await provided({ shellIntegration: { cwd: Uri.file("/work/clone/sub") }, creationOptions: { cwd: "/elsewhere" } });
  report.createdPath = await provided({ creationOptions: { cwd: "/work/clone" } });
  report.createdUri = await provided({ creationOptions: { cwd: Uri.file("/work/clone") } });
  report.nowhere = await provided({ creationOptions: {} });
  report.cancelled = await provided({ creationOptions: { cwd: "/work/clone" } }, refusal(-32800, "The request was cancelled"));
  report.replaced = await provided({ creationOptions: { cwd: "/work/clone" } }, refusal(-32802, "a newer line replaced this one"));
  report.tokenCancelled = await provided({ creationOptions: { cwd: "/work/clone" } }, async (method, params, token) => {
    token.isCancellationRequested = true;
    const error = new Error("Request tessr/terminalLinks failed.");
    error.code = -32603;
    throw error;
  });
  report.broken = await provided({ creationOptions: {} }, refusal(-32603, "Request tessr/terminalLinks failed."));
  const { world } = await activated(async () => undefined, async () => LINKS);
  const [link] = await world.provider.provideTerminalLinks({ line: "see ADR-3 now", terminal: { creationOptions: { cwd: "/work/clone" } } }, world.token);
  await world.provider.handleTerminalLink(link);
  report.opened = world.opened;
  const far = { links: [{ start: 4, end: 10, tooltip: "ADR-19", location: { uri: "file:///work/clone/docs/adr/ADR-019-far.md",
    range: { start: { line: 288, character: 0 }, end: { line: 288, character: 0 } } } }] };
  const scrolled = (await activated(async () => undefined, async () => far)).world;
  scrolled.views["file:///work/clone/docs/adr/ADR-019-far.md"] = { start: { line: 216, character: 0 }, end: { line: 249, character: 0 } };
  const [citation] = await scrolled.provider.provideTerminalLinks({ line: "see ADR-19 now", terminal: { creationOptions: { cwd: "/work/clone" } } }, scrolled.token);
  await scrolled.provider.handleTerminalLink(citation);
  report.scrolled = { visible: scrolled.editors.map((editor) => editor.visibleRanges), revealed: scrolled.revealed };
  process.stdout.write(JSON.stringify(report));
})().catch((error) => { process.stderr.write(String(error && error.stack || error)); process.exit(1); });
"""

LINKS_TOOLTIP = "ADR-3 · One engine per clone, thin doors · adr · docs/adr/ADR-003-engine.md:1 · bound"
LINKS_LOCATION = {"uri": "file:///work/clone/docs/adr/ADR-003-engine.md",
                  "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}}}
LINKS_LINK = {"startIndex": 4, "length": 5, "tooltip": LINKS_TOOLTIP, "location": LINKS_LOCATION}


@pytest.fixture(scope="module")
def links_report(tmp_path_factory) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("the extension's terminal link provider runs under Node, and none is on the PATH")
    scratch = tmp_path_factory.mktemp("extension")
    harness = scratch / "harness.js"
    write_lf(harness, LINKS_HARNESS)
    for directory in (scratch / "bin", scratch / "bin" / "sub", scratch / "planted", scratch / "planted" / "relative",
                      scratch / "noexec"):
        _tessr_program(directory)
    executable(scratch / "noexec", "tessr").chmod(0o644)
    executable(scratch / "directory", "tessr").mkdir(parents=True)
    run = subprocess.run([node, str(harness), str(REPO / EXTENSION / "extension.js"), str(scratch / "bin"),
                          str(scratch / "planted"), str(scratch)], capture_output=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, f"the harness exited {run.returncode}:\n{run.stdout}\n{run.stderr}"
    return {**json.loads(run.stdout), "bin": str(scratch / "bin")}


def _tessr_program(directory: Path) -> Path:
    """An executable file named as the extension looks `tessr` up on this OS (`tessr.exe` on Windows); never run."""
    directory.mkdir(parents=True, exist_ok=True)
    program = executable(directory, "tessr")
    write_lf(program, "#!/bin/sh\nexit 1\n")
    program.chmod(0o755)
    return program


def links_sent(cwd: str) -> list[dict]:
    return [{"method": "tessr/terminalLinks", "params": {"text": "see ADR-3 now", "cwd": cwd}, "tokenPassed": True}]


@pytest.mark.reads_repository
def test_the_extension_starts_tessr_by_the_absolute_path_path_names(links_report):
    """The server is started by the file an absolute directory of PATH holds, never by its name, which Node looks up
    in the server's working directory, the workspace's folder, first on Windows."""
    expected = str(executable(Path(links_report["bin"]), "tessr"))
    assert links_report["server"] == {"command": expected, "args": ["system", "lsp"]}, links_report["server"]


@pytest.mark.reads_repository
def test_the_extension_never_starts_a_tessr_of_the_working_directory_or_a_relative_path_entry(links_report):
    unfound = links_report["unfound"]
    assert unfound["server"] is None and unfound["provider"] is False and unfound["variables"] == {}, unfound
    assert len(unfound["errors"]) == 1 and "names no tessr" in unfound["errors"][0], unfound["errors"]


@pytest.mark.reads_repository
def test_the_extension_never_looks_a_relative_command_up_in_path(links_report):
    relative = links_report["relative"]
    assert relative["server"] is None and len(relative["errors"]) == 1, relative


@pytest.mark.reads_repository
@pytest.mark.skipif(os.name == "nt", reason="Windows has no execute bit: any tessr.exe file is a program")
def test_the_extension_passes_over_a_tessr_that_is_not_executable_or_not_a_file(links_report):
    expected = str(executable(Path(links_report["bin"]), "tessr"))
    assert links_report["skipped"] == {"command": expected, "args": ["system", "lsp"]}, links_report["skipped"]


@pytest.mark.reads_repository
def test_on_windows_the_extension_looks_only_in_drive_or_unc_rooted_path_entries_for_tessr_exe(links_report):
    """`C:bin` hangs on the drive's current directory, `\\rooted` on the current drive, `.` and an empty entry on the
    current directory: none is looked in."""
    windows = links_report["windows"]
    assert windows["probed"] == ["\\\\host\\share\\bin\\tessr.exe", "C:\\Tools\\tessr.exe"], windows["probed"]
    assert windows["server"] == {"command": "C:\\Tools\\tessr.exe", "args": ["system", "lsp"]}, windows["server"]


@pytest.mark.reads_repository
def test_the_extension_s_command_is_a_machine_setting_and_it_does_not_run_in_an_untrusted_workspace():
    """A workspace's own settings cannot name the program, and Restricted Mode runs none of the extension."""
    manifest = json.loads((REPO / EXTENSION / "package.json").read_text("utf-8"))
    command = manifest["contributes"]["configuration"]["properties"]["tessera.command"]
    assert (command["scope"], command["default"]) == ("machine", "tessr"), command
    assert manifest["capabilities"] == {"untrustedWorkspaces": {"supported": False}}, manifest.get("capabilities")


@pytest.mark.reads_repository
def test_ac228_the_extension_declares_itself_once_its_server_runs(links_report):
    expected = {"outcome": "started", "variables": {"TESSERA_TERMINAL_LINKS": "editor"}, "described": True,
                "plugin": "function"}
    assert links_report["started"] == expected, links_report["started"]


@pytest.mark.reads_repository
def test_ac228_a_server_that_does_not_start_leaves_the_terminals_undeclared(links_report):
    """Activation still returns the preview's plugin: it never waits for the server, and never rejects."""
    expected = {"outcome": "refused: no tessr", "variables": {}, "cleared": 2, "plugin": "function"}
    assert links_report["failed"] == expected, links_report["failed"]


@pytest.mark.reads_repository
@pytest.mark.parametrize("case, cwd", [
    pytest.param("shell", "file:///work/clone/sub", id="shell-integration-first"),
    pytest.param("createdPath", "file:///work/clone", id="created-in-a-path"),
    pytest.param("createdUri", "file:///work/clone", id="created-in-a-uri"),
])
def test_ac228_a_line_is_sent_whole_with_its_directory_and_token_and_answered_as_is(links_report, case, cwd):
    assert links_report[case]["requests"] == links_sent(cwd), json.dumps(links_report[case], indent=1)
    assert links_report[case]["links"] == [LINKS_LINK], json.dumps(links_report[case], indent=1)
    assert links_report[case]["logged"] == [], json.dumps(links_report[case], indent=1)


@pytest.mark.reads_repository
def test_ac228_a_terminal_in_no_known_directory_sends_the_line_without_cwd_for_the_server_to_decide(
        links_report):
    expected = {"links": [LINKS_LINK], "logged": [],
                "requests": [{"method": "tessr/terminalLinks", "params": {"text": "see ADR-3 now"}, "tokenPassed": True}]}
    assert links_report["nowhere"] == expected, json.dumps(links_report["nowhere"], indent=1)


@pytest.mark.reads_repository
@pytest.mark.parametrize("case", ["cancelled", "replaced", "tokenCancelled"])
def test_ac228_a_cancelled_or_replaced_line_has_no_link_and_logs_nothing(links_report, case):
    """Answered RequestCancelled or ServerCancelled, or failing in any other way once VS Code's token is cancelled
    (the pointer moved on): no link, and nothing written to the output channel."""
    expected = {"links": [], "logged": [], "requests": links_sent("file:///work/clone")}
    assert links_report[case] == expected, json.dumps(links_report[case], indent=1)


@pytest.mark.reads_repository
def test_ac228_a_failed_request_has_no_link_and_is_written_to_the_output_channel(links_report):
    expected = {"links": [], "logged": ["tessr/terminalLinks failed (cwd unknown): Request tessr/terminalLinks failed."],
                "requests": [{"method": "tessr/terminalLinks", "params": {"text": "see ADR-3 now"}, "tokenPassed": True}]}
    assert links_report["broken"] == expected, json.dumps(links_report["broken"], indent=1)


@pytest.mark.reads_repository
def test_ac228_a_ctrl_click_opens_the_location_at_its_line_in_a_normal_tab(links_report):
    expected = [{"uri": "file:///work/clone/docs/adr/ADR-003-engine.md",
                 "options": {"selection": LINKS_LOCATION["range"], "preview": False}}]
    assert links_report["opened"] == expected, links_report["opened"]


@pytest.mark.reads_repository
def test_ac228_a_ctrl_clicked_citation_into_a_file_already_open_and_scrolled_elsewhere_brings_its_line_into_view(
        links_report):
    """Found on 2026-11-05: a file already open, lines 216 to 249 shown (0-based), a citation of a line
    288 ctrl-clicked. The fake editor keeps the tab's scroll as VS Code does for a document already open, so only a
    reveal brings the line into view; the reveal centres it only when it is outside the view."""
    scrolled = links_report["scrolled"]
    [[shown]] = scrolled["visible"]
    assert shown["start"]["line"] <= 288 <= shown["end"]["line"], (
        f"line 288 is outside the editor's visible range after the open: {json.dumps(scrolled)}")
    assert [entry["type"] for entry in scrolled["revealed"]] == [2], (
        f"the line is revealed once, centred only if outside the view (InCenterIfOutsideViewport): {scrolled}")


# -- AC-232, the Markdown preview: the extension's half, as far as it runs without VS Code ----------------
# The markdown-it plugin (`editors/vscode/preview.js`) placed in a replica of VS Code 1.144.0's preview engine, and the
# extension's rule of when it asks `tessr/previewSpans` (`extension.js`), driven with `vscode` and the language client
# replaced by recording fakes. The invariant: over every markdown file this repository tracks, with the spans
# `tessr system lsp` answers for it, the HTML of the engine with the plugin, less the plugin's elements, is byte-identical to
# the engine's HTML without it. The replica is VS Code's `markdownEngine.ts` at commit `2c33b50b16c4` (markdown-it
# 14.3.2, the version its Markdown extension locks; html, linkify without fuzzy links, the contributed plugins, then the
# link, image, heading and source-map rules) less its highlighter and its front-matter rule, which render fenced code
# and a leading `---` block, where the plugin places nothing. It needs `npm ci` run in `editors/vscode` (markdown-it is
# a devDependency there, never packaged) and skips naming that when it was not. That VS Code renders these elements,
# refreshes its preview and follows the links is AC-232's clause checked by eye, not here.

VSCODE = REPO / EXTENSION
MARKDOWN_IT = VSCODE / "node_modules/markdown-it"


def node_program() -> str:
    found = shutil.which("node")
    if found is None:
        pytest.skip("the extension's preview half runs under Node, and none is on the PATH")
    return found


def run_harness(tmp_path: Path, source: str, *argv: str) -> dict:
    harness = tmp_path / "harness.js"
    write_lf(harness, source)
    run = subprocess.run([node_program(), str(harness), *argv], capture_output=True, encoding="utf-8", timeout=300)
    assert run.returncode == 0, f"the harness exited {run.returncode}:\n{run.stdout}\n{run.stderr}"
    return json.loads(run.stdout)


# -- The invariant ---------------------------------------------------------------------------------------------------

ENGINE = r"""
const fs = require("fs");
const path = require("path");
const [preview, markdownIt, root, spansFile] = process.argv.slice(2);
const MarkdownIt = require(markdownIt);
const { previewPlugin, spansOf, linkOf } = require(preview);

// VS Code 1.144.0's preview engine (markdownEngine.ts), less the highlighter and the front-matter rule.
function plain(token) {
  if (token.children) return token.children.map(plain).join("");
  return ["text", "emoji", "code_inline"].includes(token.type) ? token.content : "";
}
function slugs() {
  const seen = new Map();
  const from = (heading) => heading.trim().toLowerCase().replace(/[\0-\x1F!-,./:-@[-^`{-\xA9\xAB-\xB4\xB6-\xB9\xBB-\xBF\xD7\xF7]/g, "").replace(/\s/g, "-");
  return { add(heading) { const slug = from(heading); const count = seen.get(slug); if (count === undefined) { seen.set(slug, 0); return slug; } seen.set(slug, count + 1); return from(`${slug}-${count + 1}`); } };
}
function engine(plugins) {
  let md = MarkdownIt({ html: true, highlight: (text) => md.utils.escapeHtml(text) });
  md.linkify.set({ fuzzyLink: false });
  for (const plugin of plugins) md = plugin(md);
  const image = md.renderer.rules.image;
  md.renderer.rules.image = (t, i, o, e, s) => { const src = t[i].attrGet("src"); if (src && !t[i].attrGet("data-src")) t[i].attrSet("data-src", src); return image(t, i, o, e, s); };
  const validate = md.validateLink;
  md.validateLink = (link) => validate(link) || /^data:image\/.*?;/.test(link);
  const heading = md.renderer.rules.heading_open;
  md.renderer.rules.heading_open = (t, i, o, e, s) => { t[i].attrSet("id", e.slugifier.add(plain(t[i + 1]))); return heading ? heading(t, i, o, e, s) : s.renderToken(t, i, o); };
  const link = md.renderer.rules.link_open;
  md.renderer.rules.link_open = (t, i, o, e, s) => { const href = t[i].attrGet("href"); if (typeof href === "string") t[i].attrSet("data-href", href); return link ? link(t, i, o, e, s) : s.renderToken(t, i, o); };
  md.core.ruler.push("source_map_data_attribute", (state) => {
    for (const token of state.tokens) if (token.map && token.type !== "inline") { token.attrSet("data-line", String(token.map[0])); token.attrJoin("class", "code-line"); token.attrJoin("dir", "auto"); }
  });
  const block = md.renderer.rules.html_block;
  md.renderer.rules.html_block = (t, i, o, e, s) => `<div ${s.renderAttrs(t[i])} ></div>\n` + block(t, i, o, e, s);
  md.set({ breaks: false, linkify: true, typographer: false });
  return md;
}
function render(md, text) {
  const tokens = md.parse(text, { currentDocument: undefined, containingImages: new Set(), slugifier: slugs() });
  return { tokens, html: md.renderer.render(tokens, md.options, { containingImages: new Set(), slugifier: slugs() }) };
}

// The plugin's elements: its line anchors, and its spans and links around their escaped text.
const ANCHOR = /<span class="code-line tessera-line" data-line="(\d+)" id="L(\d+)"><\/span>/g;
const SPAN = /<(a|span) class="tessera-(cite|declaration|refused|retired)"(?: href="([^"]*)" data-href="([^"]*)")?>([^<]*)<\/\1>/g;
function bare(html) {
  return html.replace(ANCHOR, "").replace(SPAN, "$5");
}
function placedIn(tokens) {
  return tokens.flatMap((token) => (token.children || []).filter((child) => child.type === "tessera_open"));
}

const store = { kept: null, spansFor: (src) => (store.kept && store.kept.text === src ? store.kept.spans : null), rendered: () => undefined };
const vanilla = engine([]);
const ours = engine([(md) => md.use(previewPlugin(store))]);
const answers = JSON.parse(fs.readFileSync(spansFile, "utf8"));
const report = { files: 0, plain: 0, coloured: 0, spans: 0, placed: 0, kinds: {}, links: 0, anchors: 0, differ: [], missing: [], hrefs: [], types: [], perFile: {} };
const types = new Set();
for (const [rel, answer] of Object.entries(answers)) {
  const file = path.join(root, rel);
  const text = fs.readFileSync(file, "utf8");
  report.files += 1;
  const own = render(vanilla, text);
  const base = own.html;
  for (const token of own.tokens) {
    types.add(token.type === "heading_open" ? `heading ${token.markup[0]}` : token.type);
    for (const child of token.children || []) types.add(child.type === "link_open" && child.markup === "" ? "link_open written" : child.type === "link_open" ? `link_open ${child.markup}` : child.type);
  }
  store.kept = null;
  const unanswered = render(ours, text).html;
  if (bare(unanswered) === base) report.plain += 1; else report.differ.push(["plain", rel]);
  report.anchors += (unanswered.match(ANCHOR) || []).length;
  const spans = spansOf(answer.ranges, text, (definition) => linkOf(answer.uri, definition));
  store.kept = { text, spans };
  const coloured = render(ours, text);
  if (bare(coloured.html) === base) report.coloured += 1; else report.differ.push(["coloured", rel]);
  report.spans += spans.length;
  const placed = placedIn(coloured.tokens);
  report.placed += placed.length;
  report.perFile[rel] = [spans.length, placed.length];
  for (const token of placed) {
    report.kinds[token.meta.span.kind] = (report.kinds[token.meta.span.kind] || 0) + 1;
    if (token.tag === "a") report.links += 1;
  }
  const shown = new Set(placed.map((token) => token.meta.span));
  for (const span of spans) if (!shown.has(span)) report.missing.push([rel, JSON.stringify(text.slice(span.start - 20, span.end + 10))]);
  for (const found of coloured.html.matchAll(SPAN)) if (found[3] !== undefined && report.hrefs.length < 3) report.hrefs.push([rel, found[5], found[3]]);
}
report.types = [...types].sort();
process.stdout.write(JSON.stringify(report));
"""


PREVIEWED = """\
schema = 15

[project]
name = "previewed"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[registries.word]
prefix = "WORD"
title = "Words"
counter_start = 1

[registries.word.storage]
kind = "file"
path = "docs/words.md"

[registries.word.rows]
on = "table"
column = "Word"
key = "text"

[global]
key = "names"
files = ["docs/names.md"]
prefix = "NAME"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
CONSTRUCTS = {
    "headings": "# On DOC-1\n\nOver DOC-1\n==========\n\nUnder DOC-1\n-----------\n\n### Deeper, DOC-1 ###\n",
    "emphasis": "See *DOC-1*, **DOC-1**, ***DOC-1***, _DOC-1_ and ~~DOC-1~~.\n",
    "lists": "- DOC-1\n  - nested, DOC-1\n    1. ordered, DOC-1\n    2. two\n- [ ] a task on DOC-1\n- [x] done, DOC-1\n\n"
             "3) loose, DOC-1\n\n   its second paragraph, DOC-1\n",
    "table": "| Left | Right |\n|:-----|------:|\n| DOC-1 | `a \\| b` |\n| *DOC-1* | |\n",
    "blockquote": "> See DOC-1.\n>\n> > Deeper, DOC-1.\nlazy, DOC-1\n\n> - a list, DOC-1\n",
    "code": "```text\nDOC-1 in a fence\n```\n\n~~~\nDOC-1\n~~~\n\n    DOC-1 indented\n\nBeside `DOC-1` and ``a ` DOC-1``, DOC-1.\n",
    "links": "A [link to DOC-1](https://example.com), a [reference on DOC-1][there], [there] and [there][], beside DOC-1.\n\n"
             "[there]: https://example.com/a \"A title\"\n",
    "automatic": "At <https://example.com/a>, https://example.com/b?c=1&d=2 and <ada@example.com>, beside DOC-1.\n\n"
                 "At <https://example.com/DOC-1>, beside DOC-1.\n",
    "images": "![an image](a.png \"A title\") and ![another][pic], beside DOC-1.\n\n![of DOC-1](a.png)\n\n[pic]: b.png\n",
    "html": "<div class=\"note\">\n\nIn a block, DOC-1.\n\n</div>\n\n<!-- DOC-1 in a comment -->\n\n"
            "Press <kbd>K</kbd><br> beside <b>DOC-1</b>.\n\nSee <b title=\"DOC-1\">it</b>.\n",
    "breaks": "A line, DOC-1  \nbroken by spaces\\\nand by a backslash, DOC-1\nand a soft one.\n\n***\n\n---\n\nAfter DOC-1.\n",
    "entities": "&copy; &amp; &#35; &quot;DOC-1&quot; \\*not emphasis\\* < DOC-1 > &nosuch;\n",
    "crlf": "# On DOC-1\r\n\r\nSee DOC-1  \r\nand *DOC-1*.\r\n\r\n- DOC-1\r\n\r\n| A | B |\r\n|---|---|\r\n| DOC-1 | b |\r\n",
    "nested": "- a list, DOC-1\n\n  | A | B |\n  |---|---|\n  | DOC-1 | `b` |\n\n  ```text\n  DOC-1\n  ```\n\n  <div>DOC-1</div>\n\n"
              "  - deeper\n    - and deeper, DOC-1\n\n      | A |\n      |---|\n      | DOC-1 |\n\n> ## Quoted, DOC-1\n>\n"
              "> > - DOC-1\n>\n> 1. one\n>    2. two, DOC-1\n\n**A `code` in it, [`code`](a.md)\nand DOC-1**.\n",
    "names": "Text of the Gate, and of a *Gate*.\n",
}
"""A file for each construct, holding a citation in each part of it whose text takes one. A paragraph that cites where
no link can stand, in a URL, an image's text or an HTML attribute, shows none, and stands apart."""
TOKENS = {"heading #", "heading =", "heading -", "em_open", "strong_open", "s_open", "bullet_list_open",
          "ordered_list_open", "table_open", "blockquote_open", "fence", "code_block", "code_inline", "link_open written",
          "link_open autolink", "link_open linkify", "image", "html_block", "html_inline", "hardbreak", "softbreak", "hr",
          "text"}
"""What markdown-it reads them as, each found in the set's own tokens, so a file that loses its construct is seen."""


@pytest.mark.reads_repository
def test_ac232_the_preview_html_less_the_plugin_s_elements_is_vs_code_s_own_on_every_markdown_construct(world, tmp_path):
    """Each file rendered three ways: without the plugin, with it and no answer kept, and with it and the spans `tessr
    system lsp` answers for the file."""
    if not (MARKDOWN_IT / "package.json").is_file():
        pytest.skip(f"the invariant needs markdown-it, a devDependency: run `npm ci` in {VSCODE}")
    locked = json.loads((VSCODE / "package-lock.json").read_text("utf-8"))["packages"]["node_modules/markdown-it"]
    installed = json.loads((MARKDOWN_IT / "package.json").read_text("utf-8"))["version"]
    assert installed == locked["version"] == "14.3.2", (installed, locked["version"])
    node_program()
    files = {f"docs/{name}.md": text for name, text in CONSTRUCTS.items() if name != "names"}
    files["docs/uses.md"] = CONSTRUCTS["names"]
    files["docs/names.md"] = "# Names\n\n| Name | Meaning |\n|---|---|\n"
    files["docs/words.md"] = "# Words\n\n| Word | Meaning |\n|---|---|\n"
    repo = local_repo_with(world, files, PREVIEWED, "previewed")
    for argv in (("doc", "One"), ("word", "Fence"), ("names", "Gate")):
        minted = world.tessr(repo, "mint", *argv)
        assert minted.code == 0, minted.err
    world.commit_all(repo, "an entry and a name")
    rendered = sorted([*files, *world.git(repo, "ls-files", "docs/doc").split()])
    session = Session(world, repo, encodings=["utf-32"])
    answers = {}
    for rel in rendered:
        uri = (repo / rel).as_uri()
        answer = session.request("tessr/previewSpans", {"textDocument": {"uri": uri}})
        assert answer is not None and answer["version"] is None, (rel, answer)
        answers[rel] = {"uri": uri, "ranges": answer["ranges"]}
    session.close()
    spans = tmp_path / "spans.json"
    write_lf(spans, json.dumps(answers))
    report = run_harness(tmp_path, ENGINE, str(VSCODE / "preview.js"), str(MARKDOWN_IT), str(repo), str(spans))
    print(f"files {report['files']}; spans placed {report['placed']}/{report['spans']} "
          f"{json.dumps(report['kinds'], sort_keys=True)}; links {report['links']}; line anchors {report['anchors']}")
    shown = json.dumps(report, indent=1)
    assert report["files"] == len(rendered) and sorted(TOKENS - set(report["types"])) == [], shown
    assert report["differ"] == [] and report["plain"] == report["coloured"] == report["files"], shown
    unplaced = [rel.split("/")[-1] for rel, _ in report["missing"]]
    assert unplaced == ["automatic.md", "automatic.md", "html.md", "images.md"], shown
    bare = [rel for rel, (_, placed) in report["perFile"].items() if placed == 0 and rel != "docs/names.md"]
    assert bare == [], shown
    assert report["spans"] > 0 and report["links"] > 0 and report["anchors"] > 0, shown
    assert {"cite", "declaration"} <= set(report["kinds"]), shown
    assert report["hrefs"] and all(href.split("#")[1].startswith("L") for _, _, href in report["hrefs"]), shown


EDGES = r"""
const [preview, markdownIt] = process.argv.slice(2);
const MarkdownIt = require(markdownIt);
const { previewPlugin } = require(preview);
const store = { kept: null, spansFor: (src) => (store.kept && store.kept.text === src ? store.kept.spans : null), rendered: () => undefined };
const strip = (html) => html.replace(/<span class="code-line tessera-line" data-line="\d+" id="L\d+"><\/span>/g, "")
  .replace(/<(a|span) class="tessera-[a-z]+"(?: href="[^"]*" data-href="[^"]*")?>([^<]*)<\/\1>/g, "$2");
// Each case: a text, the word it marks (its first occurrence after `after`), and the span's kind and link.
const CASES = {
  prose: ["See DOC-3 here.\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  emphasis: ["See *DOC-3* here.\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  heading: ["# On DOC-3\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  table: ["| Term | Text |\n|---|---|\n| registry | DOC-3 |\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  listItem: ["- See DOC-3 here.\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  blockquote: ["> See DOC-3 here.\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  typographic: ['"See DOC-3" -- here (c)...\n', "DOC-3", "cite", "adr/DOC-003.md#L1"],
  linkText: ["A [link to DOC-3](https://example.com).\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  definition: ["| registry | text |\n|---|---|\n| x | y |\n", "registry", "declaration", undefined],
  refused: ["See DOC-999.\n", "DOC-999", "refused", undefined],
  retired: ["See DOC-7.\n", "DOC-7", "retired", undefined],
  referenceLabel: ["See [DOC-3] here.\n\n[DOC-3]: https://example.com\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  bareUrl: ["See https://example.com/DOC-3 here.\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  inlineHtml: ['See <abbr title="DOC-3">it</abbr>.\n', "DOC-3", "cite", "adr/DOC-003.md#L1"],
  imageAlt: ["![DOC-3](x.png)\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
  markerInText: ["See DOC-3  here.\n", "DOC-3", "cite", "adr/DOC-003.md#L1"],
};
const report = {};
for (const typographer of [false, true]) {
  const vanilla = MarkdownIt({ html: true, linkify: true, typographer });
  const ours = MarkdownIt({ html: true, linkify: true, typographer }).use(previewPlugin(store));
  vanilla.linkify.set({ fuzzyLink: false });
  ours.linkify.set({ fuzzyLink: false });
  for (const [name, [text, word, kind, href]] of Object.entries(CASES)) {
    const start = text.indexOf(word);
    const span = { start, end: start + word.length, kind };
    if (href !== undefined) span.href = href;
    store.kept = { text, spans: [span] };
    const html = ours.render(text, {});
    store.kept = null;
    report[`${name}@typographer-${typographer ? "on" : "off"}`] = { identical: strip(html) === vanilla.render(text, {}), html };
  }
}
process.stdout.write(JSON.stringify(report));
"""

PLACED = {
    "prose": '<a class="tessera-cite" href="adr/DOC-003.md#L1" data-href="adr/DOC-003.md#L1">DOC-3</a>',
    "emphasis": '<em><a class="tessera-cite" href="adr/DOC-003.md#L1" data-href="adr/DOC-003.md#L1">DOC-3</a></em>',
    "heading": '<h1><span class="code-line tessera-line" data-line="0" id="L1"></span>On <a class="tessera-cite" '
               'href="adr/DOC-003.md#L1" data-href="adr/DOC-003.md#L1">DOC-3</a></h1>',
    "table": '<td><span class="code-line tessera-line" data-line="2" id="L3"></span>registry</td>\n<td><a '
             'class="tessera-cite" href="adr/DOC-003.md#L1" data-href="adr/DOC-003.md#L1">DOC-3</a></td>',
    "listItem": '<li>See <a class="tessera-cite" href="adr/DOC-003.md#L1" data-href="adr/DOC-003.md#L1">DOC-3</a> '
                'here.</li>',
    "blockquote": '<blockquote>\n<p>See <a class="tessera-cite" href="adr/DOC-003.md#L1" '
                  'data-href="adr/DOC-003.md#L1">DOC-3</a> here.</p>\n</blockquote>',
    "typographic": '<a class="tessera-cite" href="adr/DOC-003.md#L1" data-href="adr/DOC-003.md#L1">DOC-3</a>',
    "linkText": '<a href="https://example.com">link to <span class="tessera-cite">DOC-3</span></a>',
    "definition": '<th><span class="code-line tessera-line" data-line="0" id="L1"></span><span '
                  'class="tessera-declaration">registry</span></th>',
    "refused": '<span class="tessera-refused">DOC-999</span>',
    "retired": '<span class="tessera-retired">DOC-7</span>',
}
UNPLACED = ("referenceLabel", "bareUrl", "inlineHtml", "imageAlt", "markerInText")


@pytest.fixture(scope="module")
def edges(tmp_path_factory) -> dict:
    if not (MARKDOWN_IT / "package.json").is_file():
        pytest.skip(f"the plugin's cases need markdown-it, a devDependency: run `npm ci` in {VSCODE}")
    return run_harness(tmp_path_factory.mktemp("edges"), EDGES, str(VSCODE / "preview.js"), str(MARKDOWN_IT))


TYPOGRAPHER = ("off", "on")
TYPOGRAPHIC = {"off": ("&quot;See ", "&quot; -- here (c)..."), "on": ("\u201cSee ", "\u201d \u2013 here \u00a9\u2026")}
"""The typographic case's text around its citation: replaced, and its quotes made curly, only with typographer on."""


@pytest.mark.reads_repository
@pytest.mark.parametrize("typographer", TYPOGRAPHER)
@pytest.mark.parametrize("case", [*PLACED, *UNPLACED])
def test_ac232_a_span_is_shown_in_its_place_or_not_at_all_and_the_html_is_unchanged(edges, case, typographer):
    """AC-232, in its place or not at all: a citation in prose, emphasis, a heading, a table cell, a list item, a
    blockquote or a link's text is placed, a link outside a link and a span inside one; a definition, a red and a grey
    citation a span of their class. A reference link's label, a bare URL, an inline HTML attribute, an image's alt and
    a text already holding a marker character keep VS Code's rendering, with no colour: never a changed document. Each
    with typographer off and on (AC-232, in its place or not at all)."""
    found = edges[f"{case}@typographer-{typographer}"]
    assert found["identical"], json.dumps(found, indent=1)
    if case == "typographic":
        before, after = TYPOGRAPHIC[typographer]
        assert f"{before}{PLACED[case]}{after}" in found["html"], json.dumps(found, indent=1)
    if case in PLACED:
        assert PLACED[case] in found["html"], json.dumps(found, indent=1)
    else:
        assert "tessera-cite" not in found["html"], json.dumps(found, indent=1)


# -- The spans of an answer, and the link's target -------------------------------------------------------------------
# `spansOf` and `linkOf`, as the extension calls them on an answer, then the plugin's render of the spans they give:
# the offsets each range lands at, and the `href` each link renders.

ANSWER = r"""
const [preview, markdownIt] = process.argv.slice(2);
const MarkdownIt = require(markdownIt);
const { previewPlugin, spansOf, linkOf } = require(preview);
const store = { kept: null, spansFor: (src) => (store.kept && store.kept.text === src ? store.kept.spans : null), rendered: () => undefined };
const vanilla = MarkdownIt({ html: true, linkify: true });
const ours = MarkdownIt({ html: true, linkify: true }).use(previewPlugin(store));
vanilla.linkify.set({ fuzzyLink: false });
ours.linkify.set({ fuzzyLink: false });
const strip = (html) => html.replace(/<(a|span) class="tessera-[a-z]+"(?: href="[^"]*" data-href="[^"]*")?>([^<]*)<\/\1>/g, "$2");
function rendered(uri, text, ranges) {
  const spans = spansOf(ranges, text, (definition) => linkOf(uri, definition));
  store.kept = { text, spans };
  const html = ours.render(text, {});
  store.kept = null;
  const elements = [...html.matchAll(/<(a|span) class="(tessera-[a-z]+)"(?: href="([^"]*)" data-href="([^"]*)")?>([^<]*)<\/\1>/g)]
    .map((found) => (found[3] === undefined ? [found[1], found[2], found[5]] : [found[1], found[2], found[5], found[3], found[4]]));
  return { spans: spans.map((span) => [span.start, span.end]), elements, identical: strip(html) === vanilla.render(text, {}) };
}
const at = (line, start, end, more = {}) => ({ line, start, end, ...more });
const definition = (uri, line) => ({ uri, range: { start: { line, character: 0 }, end: { line, character: 0 } } });
const report = {};
// Four lines ending CR LF, LF, CR and LF; the ranges answered in reverse order, one reaching past its line's end (into
// its CR LF) and one starting inside the range kept before it.
const lines = "A DOC-1 b\r\nC DOC-2 d\nE DOC-3 f\rG DOC-4 h\n";
report.lineEnds = rendered("file:///work/clone/docs/a.md", lines, [
  at(3, 2, 7, { refused: true }), at(2, 2, 7, { refused: true }), at(1, 4, 6, { refused: true }), at(1, 2, 7, { refused: true }),
  at(0, 8, 10, { refused: true }), at(0, 2, 7, { refused: true }),
]);
// One line, five opening citations of the document `docs/guide/a.md`: a file two directories up and one down whose
// decoded path holds a space and a non-ASCII letter, the document itself, another scheme, another host.
const document = "file:///work/clone/docs/guide/a.md";
const prose = "One DOC-1, two DOC-2, three DOC-3, four DOC-4.\n";
const word = (name) => [prose.indexOf(name), prose.indexOf(name) + name.length];
report.targets = rendered(document, prose, [
  at(0, ...word("DOC-1"), { definition: definition("file:///work/clone/src/notes/d%C3%A9cision%20one.md", 4) }),
  at(0, ...word("DOC-2"), { definition: definition(document, 2) }),
  at(0, ...word("DOC-3"), { definition: definition("untitled:Untitled-1", 0) }),
  at(0, ...word("DOC-4"), { definition: definition("file://server/work/clone/docs/guide/a.md", 0) }),
]);
// A Windows document and a definition whose drive letter VS Code wrote in lower case and percent-encoded.
const drive = "See DOC-5.\n";
report.drive = rendered("file:///C:/work/docs/a.md", drive, [at(0, 4, 9, { definition: definition("file:///c%3A/work/adr/x.md", 0) })]);
process.stdout.write(JSON.stringify(report));
"""


@pytest.fixture(scope="module")
def answer(tmp_path_factory) -> dict:
    if not (MARKDOWN_IT / "package.json").is_file():
        pytest.skip(f"the plugin's cases need markdown-it, a devDependency: run `npm ci` in {VSCODE}")
    return run_harness(tmp_path_factory.mktemp("answer"), ANSWER, str(VSCODE / "preview.js"), str(MARKDOWN_IT))


@pytest.mark.reads_repository
def test_ac232_the_spans_of_an_answer_split_lines_at_cr_lf_lf_and_cr_and_drop_a_range_beyond_or_overlapping(answer):
    """AC-232, the spans of an answer: each range lands at its line's offset whichever line end precedes it, the
    ranges taken in line then start order (answered in reverse here); the range reaching past line 0's end and the one
    starting inside line 1's kept range are dropped, and the four others are placed."""
    found = answer["lineEnds"]
    assert found["spans"] == [[2, 7], [13, 18], [23, 28], [33, 38]], found
    assert found["elements"] == [["span", "tessera-refused", f"DOC-{n}"] for n in (1, 2, 3, 4)], found
    assert found["identical"], found


@pytest.mark.reads_repository
def test_ac232_the_link_s_target_is_the_definition_s_file_relative_to_the_document_s_directory(answer):
    """AC-232, the link's target: `..` per directory up, then the segments down, from the decoded paths, written
    through markdown-it's `normalizeLink` (the space and the `é` percent-encoded again); a definition in the document
    itself targets its own file name; a drive letter compares in lower case."""
    up = "../../src/notes/d%C3%A9cision%20one.md#L5"
    own = "a.md#L3"
    assert answer["targets"]["elements"][:2] == [["a", "tessera-cite", "DOC-1", up, up],
                                                 ["a", "tessera-cite", "DOC-2", own, own]], answer["targets"]
    assert answer["drive"]["elements"] == [["a", "tessera-cite", "DOC-5", "../adr/x.md#L1", "../adr/x.md#L1"]], \
        answer["drive"]
    assert answer["targets"]["identical"] and answer["drive"]["identical"], answer


@pytest.mark.reads_repository
def test_ac232_a_definition_of_another_scheme_or_host_renders_the_citation_as_a_span_with_no_link(answer):
    spans = [["span", "tessera-cite", "DOC-3"], ["span", "tessera-cite", "DOC-4"]]
    assert answer["targets"]["elements"][2:] == spans, answer["targets"]


# -- The manifest's contributions and the stylesheet -----------------------------------------------------------------

def css_rules(text: str) -> dict[str, dict[str, str]]:
    body = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    rules = {}
    for selector, block in re.findall(r"([^{}]+)\{([^}]*)\}", body):
        declarations = [declaration.split(":", 1) for declaration in block.split(";") if declaration.strip()]
        rules[selector.strip()] = {name.strip(): value.strip() for name, value in declarations}
    return rules


@pytest.mark.reads_repository
def test_ac232_the_manifest_contributes_the_plugin_and_the_stylesheet_and_no_default_for_open_markdown_links():
    manifest = json.loads((VSCODE / "package.json").read_text("utf-8"))
    contributes = manifest["contributes"]
    assert contributes["markdown.markdownItPlugins"] is True, contributes
    assert contributes["markdown.previewStyles"] == ["./preview.css"], contributes
    assert "markdown.preview.openMarkdownLinks" not in json.dumps(manifest), "the manifest sets a default VS Code owns"


@pytest.mark.reads_repository
def test_ac232_the_stylesheet_reads_each_kind_s_variable_then_its_default_colour():
    assert css_rules((VSCODE / "preview.css").read_text("utf-8")) == {
        ".tessera-cite": {"color": "var(--tessera-cite, var(--vscode-textLink-foreground))",
                          "text-decoration": "underline"},
        ".tessera-declaration": {"color": "var(--tessera-declaration, #A05EE0)", "font-weight": "bold",
                                 "text-decoration": "none"},
        ".tessera-refused": {"color": "var(--tessera-refused, #CC5867)", "text-decoration": "none"},
        ".tessera-retired": {"color": "var(--tessera-retired, #7F7F7F)", "font-style": "italic",
                             "text-decoration": "none"},
    }


# -- When it is asked ------------------------------------------------------------------------------------------------

RULE = r"""
const Module = require("module");
const path = require("path");
const [extension, bin] = process.argv.slice(2);
// The PATH the extension looks `tessr` up in: one absolute directory holding it.
process.env.PATH = bin;

class Uri {
  constructor(scheme, path) { this.scheme = scheme; this.path = path; }
  static file(path) { return new Uri("file", path); }
  static joinPath(base, ...parts) { return new Uri(base.scheme, [base.path, ...parts].join("/")); }
  toString() { return `${this.scheme}://${this.path}`; }
}
class RelativePattern {
  constructor(base, pattern) { this.base = base; this.pattern = pattern; }
}
// The manifest's own activation events, as VS Code hands them to the extension.
const MANIFEST = require(require("path").join(require("path").dirname(extension), "package.json"));
// A glob of VS Code's as a regular expression over a path relative to its base: `**/` any directories, none
// included, `*` and `?` within one segment.
function globbed(glob) {
  const escaped = glob.split("**/").map((part) => part.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, "[^/]*").replace(/\?/g, "[^/]"));
  return new RegExp(`^${escaped.join("(?:.*/)?")}$`);
}
class CancellationTokenSource {
  constructor() { this.token = { isCancellationRequested: false }; this.disposed = false; }
  cancel() { this.token.isCancellationRequested = true; }
  dispose() { this.disposed = true; }
}
const ServerCancelled = -32802;
const RequestCancelled = -32800;

function world({ folders = ["/work/clone"], present = ["/work/clone/.tessera/registries.toml"], start = async () => undefined } = {}) {
  const w = { requests: [], commands: [], logged: [], started: 0, providers: 0, documents: [], listeners: {}, variables: {}, cleared: 0, searched: [] };
  const on = (name) => (listener) => { w.listeners[name] = listener; return { dispose() {} }; };
  const vscode = {
    Uri, RelativePattern, CancellationTokenSource, ViewColumn: { Beside: -2 },
    workspace: {
      getConfiguration: () => ({ get: (key, fallback) => fallback }),
      workspaceFolders: folders.map((path) => ({ uri: Uri.file(path) })),
      // The workspace's file search: the paths below the pattern's folder that its glob matches, at most `max`.
      findFiles: async (pattern, exclude, max) => {
        const base = pattern.base.uri.path;
        w.searched.push({ folder: base, glob: pattern.pattern, exclude, max });
        const found = present.filter((path) => path.startsWith(`${base}/`) && globbed(pattern.pattern).test(path.slice(base.length + 1)));
        return found.slice(0, max).map((path) => Uri.file(path));
      },
      onDidChangeWorkspaceFolders: on("folders"),
      onDidChangeTextDocument: on("change"),
      onDidCloseTextDocument: on("close"),
      get textDocuments() { return w.documents; },
    },
    languages: { match: (selector, document) => (document.uri.scheme === "file" && document.languageId === "markdown" ? 10 : 0) },
    commands: { registerCommand: () => ({ dispose() {} }), executeCommand: async (command) => { w.commands.push(command); } },
    window: { registerTerminalLinkProvider: () => { w.providers += 1; return { dispose() {} }; } },
  };
  class LanguageClient {
    constructor(id, name, server, options) {
      w.middleware = options.middleware;
      this.code2ProtocolConverter = { asUri: (uri) => uri.toString() };
      this.outputChannel = { appendLine: (line) => w.logged.push(line) };
    }
    start() { w.started += 1; return start(); }
    stop() { return Promise.resolve(); }
    sendRequest(method, params, token) {
      return new Promise((resolve, reject) => {
        w.requests.push({ method, uri: params.textDocument.uri, token, resolve, reject });
      });
    }
  }
  const original = Module._load;
  Module._load = function (request, parent, isMain) {
    if (request === "vscode") return vscode;
    if (request === "vscode-languageclient/node") return { LanguageClient, LSPErrorCodes: { RequestCancelled, ServerCancelled } };
    return original.call(this, request, parent, isMain);
  };
  for (const key of Object.keys(require.cache)) if (key.startsWith(require("path").dirname(extension))) delete require.cache[key];
  w.extension = require(extension);
  Module._load = original;
  const environmentVariableCollection = { set description(v) {}, replace(name, value) { w.variables[name] = value; }, clear() { w.variables = {}; w.cleared += 1; } };
  w.context = { subscriptions: [], environmentVariableCollection, extension: { packageJSON: MANIFEST } };
  return w;
}

const settle = async () => { for (let i = 0; i < 4; i++) await new Promise((resolve) => setImmediate(resolve)); };
function doc(path, text, version = 1) {
  return { uri: Uri.file(path), languageId: "markdown", version, isClosed: false, text, getText() { return this.text; } };
}
function edit(document, w, text, change) {
  document.version += 1;
  document.text = text;
  w.listeners.change({ document, contentChanges: [change] });
}
async function tokens(w, document) {
  return w.middleware.provideDocumentSemanticTokens(document, { isCancellationRequested: false }, async () => ({ data: [] }));
}
// A markdown-it stand-in: it records each text parsed, so a marked copy shows where the plugin placed its spans.
function fakeMd() {
  class Token { constructor(type, tag, nesting) { this.type = type; this.tag = tag; this.nesting = nesting; } }
  const md = { parsed: [], core: { ruler: { push() {} }, State: { prototype: { Token } } }, renderer: { rules: {} }, utils: {} };
  md.parse = (src) => { md.parsed.push(src); return []; };
  md.use = (plugin) => plugin(md);
  return md;
}
// The spans a marked copy holds, as [start, end] in the clean text.
function marks(marked) {
  const out = [];
  let at = 0;
  let open;
  for (let i = 0; i < marked.length; i++) {
    const code = marked.charCodeAt(i);
    if (code === 0xe000) { open = at; i += 2; } else if (code === 0xe001) { out.push([open, at]); } else at += 1;
  }
  return out;
}
function parseOf(md, text) {
  md.parsed.length = 0;
  md.parse(text, {});
  return md.parsed.slice(1).map(marks);
}
const ADR3 = { uri: "file:///work/clone/docs/adr/DOC-003.md", range: { start: { line: 0, character: 0 }, end: { line: 0, character: 0 } } };
const sent = (w) => w.requests.map((r) => ({ uri: r.uri, cancelled: r.token.isCancellationRequested }));

async function up(options) {
  const w = world(options);
  w.exports = w.extension.activate(w.context);
  w.md = fakeMd();
  w.exports.extendMarkdownIt(w.md);
  await settle();
  return w;
}

(async () => {
  const report = {};
  // In a window holding no clone the extension is active with no server: its plugin parses unchanged, asks nothing.
  const outside = await up({ present: [] });
  const lone = doc("/elsewhere/a.md", "See DOC-3 now.\n");
  outside.documents.push(lone);
  report.outside = { started: outside.started, providers: outside.providers, variables: outside.variables, parsed: parseOf(outside.md, lone.text), requests: outside.requests.length };
  // A clone folder added later starts the server, once, and declares it to the terminals.
  const added = await up({ folders: ["/elsewhere"], present: ["/work/b/.tessera/registries.toml"] });
  const before = added.started;
  added.listeners.folders({ added: [{ uri: Uri.file("/work/b") }, { uri: Uri.file("/work/b") }], removed: [] });
  await settle();
  report.added = { before, started: added.started, variables: added.variables };
  // A folder above its clones, as a directory of several repositories opened whole: a clone declaring Tessera one
  // or two levels below it starts the server, once, the search asking for one match; repositories that declare
  // nothing, or a file of that name outside `.tessera/`, start none.
  const above = await up({ folders: ["/work"], present: ["/work/plain/README.md", "/work/group/b/.tessera/registries.toml", "/work/a/.tessera/registries.toml"] });
  report.above = { started: above.started, variables: above.variables, searched: above.searched };
  const none = await up({ folders: ["/work"], present: ["/work/plain/README.md", "/work/plain/registries.toml", "/work/plain/tessera/registries.toml"] });
  report.none = { started: none.started, providers: none.providers, variables: none.variables };
  // A server that fails to start leaves the terminals undeclared, and activation still returned the plugin.
  const failing = await up({ start: async () => { throw new Error("no tessr"); } });
  report.failing = { started: failing.started, variables: failing.variables, cleared: failing.cleared };

  const w = await up();
  report.started = { started: w.started, providers: w.providers, variables: w.variables };
  // Asked once per version, after that version's tokens, the render of that text asking nothing more.
  const a = doc("/work/clone/docs/a.md", "See DOC-3 now.\n");
  w.documents.push(a);
  await tokens(w, a);
  await tokens(w, a);
  parseOf(w.md, a.text);
  report.once = sent(w);
  // An answer naming another version keeps nothing and refreshes nothing.
  w.requests[0].resolve({ version: 7, ranges: [{ line: 0, start: 4, end: 9, definition: ADR3 }] });
  await settle();
  report.otherVersion = { commands: [...w.commands], parsed: parseOf(w.md, a.text) };
  // A newer version is asked after its tokens.
  edit(a, w, "See DOC-3 now!\n", { rangeOffset: 13, rangeLength: 1, text: "!" });
  await tokens(w, a);
  // A newer version while one is in flight cancels it, and is sent once that one has settled.
  const b = doc("/work/clone/docs/b.md", "And DOC-3.\n");
  w.documents.push(b);
  await tokens(w, b);
  edit(b, w, "And DOC-3!\n", { rangeOffset: 9, rangeLength: 1, text: "!" });
  await tokens(w, b);
  report.inFlight = sent(w);
  w.requests[2].reject(Object.assign(new Error("cancelled"), { code: RequestCancelled }));
  await settle();
  report.afterSettle = sent(w).slice(3);
  // The answer for the version held is kept under its text and refreshes the preview; its parse places it.
  w.requests[1].resolve({ version: 2, ranges: [{ line: 0, start: 4, end: 9, definition: ADR3 }] });
  await settle();
  report.kept = { commands: [...w.commands], parsed: parseOf(w.md, a.text) };
  // ServerCancelled for the version still held is asked again; a failure is written to the output channel.
  w.requests[3].reject(Object.assign(new Error("a buffer changed"), { code: ServerCancelled }));
  await settle();
  report.retried = sent(w).slice(4);
  w.requests[4].reject(Object.assign(new Error("boom"), { code: -32603 }));
  await settle();
  report.logged = [...w.logged];
  report.afterFailure = w.requests.length;
  // Carried through edits: a span after a change shifts by its length, a span the change touches is dropped.
  const c = doc("/work/clone/docs/c.md", "x DOC-3 y DOC-4\n");
  w.documents.push(c);
  await tokens(w, c);
  w.requests[5].resolve({ version: 1, ranges: [{ line: 0, start: 2, end: 7, refused: true }, { line: 0, start: 10, end: 15, retired: true }] });
  await settle();
  report.answered = parseOf(w.md, c.text);
  edit(c, w, "xx DOC-3 y DOC-4\n", { rangeOffset: 0, rangeLength: 0, text: "x" });
  report.shifted = parseOf(w.md, c.text);
  edit(c, w, "xx ADR3 y DOC-4\n", { rangeOffset: 6, rangeLength: 1, text: "" });
  report.touched = parseOf(w.md, c.text);
  // Close cancels the request in flight and forgets the document: its late answer keeps and refreshes nothing.
  await tokens(w, c);
  const refreshes = w.commands.length;
  w.listeners.close(c);
  c.isClosed = true;
  w.documents.splice(w.documents.indexOf(c), 1);
  report.closed = { cancelled: w.requests[6].token.isCancellationRequested };
  w.requests[6].resolve({ version: 3, ranges: [] });
  await settle();
  report.closed.refreshed = w.commands.length - refreshes;
  // A text a preview renders with no answer kept is asked at that render, once.
  const d = doc("/work/clone/docs/d.md", "Only DOC-3 in a preview.\n");
  w.documents.push(d);
  parseOf(w.md, d.text);
  parseOf(w.md, d.text);
  report.atRender = sent(w).slice(7);

  // Activation returns the plugin before the server's start settles: here a start that never settles.
  const pending = world({ start: () => new Promise(() => undefined) });
  const returned = pending.extension.activate(pending.context);
  report.beforeStart = { plugin: typeof returned.extendMarkdownIt, thenable: typeof returned.then };
  await settle();
  Object.assign(report.beforeStart, { started: pending.started, variables: pending.variables });

  // A document that is not a `file:` markdown document is never asked, at its tokens or at a parse of its text; a
  // synced one beside them is, so the zero is not the harness's.
  const n = await up();
  const untitled = { ...doc("/work/clone/docs/u.md", "See DOC-3 untitled.\n"), uri: new Uri("untitled", "Untitled-1") };
  const plain = { ...doc("/work/clone/docs/p.txt", "See DOC-3 plain.\n"), languageId: "plaintext" };
  n.documents.push(untitled, plain);
  for (const other of [untitled, plain]) {
    await tokens(n, other);
    parseOf(n.md, other.text);
  }
  await settle();
  const synced = doc("/work/clone/docs/s.md", "See DOC-3 synced.\n");
  n.documents.push(synced);
  await tokens(n, synced);
  report.notSynced = sent(n);

  // ServerCancelled for the version held is asked again each time; for a version no longer held it is dropped,
  // writing nothing.
  const r = await up();
  const e = doc("/work/clone/docs/e.md", "See DOC-3 now.\n");
  r.documents.push(e);
  await tokens(r, e);
  const serverCancelled = () => Object.assign(new Error("a buffer changed"), { code: ServerCancelled });
  r.requests[0].reject(serverCancelled());
  await settle();
  r.requests[1].reject(serverCancelled());
  await settle();
  report.eachTime = sent(r);
  r.requests[r.requests.length - 1].resolve({ version: 1, ranges: [{ line: 0, start: 4, end: 9, refused: true }] });
  await settle();
  report.eachTimeKept = { commands: [...r.commands], parsed: parseOf(r.md, e.text) };
  const f = doc("/work/clone/docs/f.md", "And DOC-3.\n");
  r.documents.push(f);
  await tokens(r, f);
  edit(f, r, "And DOC-3!\n", { rangeOffset: 9, rangeLength: 1, text: "!" });
  const commands = r.commands.length;
  const asked = r.requests.length;
  r.requests[asked - 1].reject(serverCancelled());
  await settle();
  report.noLongerHeld = { requests: r.requests.length - asked, logged: [...r.logged], commands: r.commands.length - commands };

  // An answer whose spans are those the last parse of its text used runs no refresh; other spans for that text do.
  const g = await up();
  const t = doc("/work/clone/docs/g.md", "See DOC-3 now.\n");
  g.documents.push(t);
  const roundTrip = async () => {
    edit(t, g, "See DOC-3 now.!\n", { rangeOffset: 14, rangeLength: 0, text: "!" });
    edit(t, g, "See DOC-3 now.\n", { rangeOffset: 14, rangeLength: 1, text: "" });
    await tokens(g, t);
  };
  const DOC3 = [{ line: 0, start: 4, end: 9, refused: true }];
  await tokens(g, t);
  g.requests[0].resolve({ version: 1, ranges: DOC3 });
  await settle();
  const first = g.commands.length;
  const parsedFirst = parseOf(g.md, t.text);
  await roundTrip();
  g.requests[1].resolve({ version: 3, ranges: DOC3 });
  await settle();
  const same = g.commands.length - first;
  await roundTrip();
  g.requests[2].resolve({ version: 5, ranges: [{ line: 0, start: 0, end: 3, refused: true }] });
  await settle();
  report.refresh = { first, parsedFirst, same, other: g.commands.length - first - same, parsedOther: parseOf(g.md, t.text), asked: sent(g).length };

  // Carried through edits, at a change's edges: a span before the change is unchanged, a span whose end an insertion
  // reaches, or whose start a deletion reaches, is dropped.
  const c2 = await up();
  const edges = {
    before: [{ rangeOffset: 8, rangeLength: 0, text: "z" }, "x DOC-3 zy DOC-4\n"],
    reachesEnd: [{ rangeOffset: 7, rangeLength: 0, text: "z" }, "x DOC-3z y DOC-4\n"],
    reachesStart: [{ rangeOffset: 9, rangeLength: 1, text: "" }, "x DOC-3 yDOC-4\n"],
  };
  report.edges = {};
  for (const [index, [name, [change, text]]] of Object.entries(edges).entries()) {
    const h = doc(`/work/clone/docs/${name}.md`, "x DOC-3 y DOC-4\n");
    c2.documents.push(h);
    await tokens(c2, h);
    c2.requests[index].resolve({ version: 1, ranges: [{ line: 0, start: 2, end: 7, refused: true }, { line: 0, start: 10, end: 15, retired: true }] });
    await settle();
    edit(h, c2, text, change);
    report.edges[name] = parseOf(c2.md, h.text);
  }
  process.stdout.write(JSON.stringify(report));
})().catch((error) => { process.stderr.write(String(error && error.stack || error)); process.exit(1); });
"""


@pytest.fixture(scope="module")
def rule(tmp_path_factory) -> dict:
    scratch = tmp_path_factory.mktemp("rule")
    bin = _tessr_program(scratch / "bin").parent
    return run_harness(scratch, RULE, str(VSCODE / "extension.js"), str(bin))


A = {"uri": "file:///work/clone/docs/a.md", "cancelled": False}
B = {"uri": "file:///work/clone/docs/b.md", "cancelled": False}


@pytest.mark.reads_repository
def test_ac232_outside_a_clone_the_extension_is_active_with_no_server_and_its_plugin_changes_nothing(rule):
    """The Markdown extension activates every extension contributing a markdown-it plugin, in any window: there the
    server does not start, no terminal link provider is registered, the terminals are not declared, and a parse is
    the clean one alone, asking nothing."""
    assert rule["outside"] == {"started": 0, "providers": 0, "variables": {}, "parsed": [], "requests": 0}, \
        rule["outside"]


@pytest.mark.reads_repository
def test_ac232_activation_returns_the_plugin_before_the_server_s_start_settles(rule):
    """The Markdown extension waits on every plugin's activation before it parses any document: a start that never
    settles must not hold the preview."""
    expected = {"plugin": "function", "thenable": "undefined", "started": 1, "variables": {}}
    assert rule["beforeStart"] == expected, rule["beforeStart"]


@pytest.mark.reads_repository
def test_ac232_the_server_starts_once_where_the_manifest_s_event_would_have_activated_the_extension(rule):
    assert rule["started"] == {"started": 1, "providers": 1, "variables": {"TESSERA_TERMINAL_LINKS": "editor"}}, \
        rule["started"]
    assert rule["added"] == {"before": 0, "started": 1, "variables": {"TESSERA_TERMINAL_LINKS": "editor"}}, \
        rule["added"]
    assert rule["failing"] == {"started": 1, "variables": {}, "cleared": 2}, rule["failing"]


@pytest.mark.reads_repository
def test_ac222_a_folder_above_a_clone_declaring_tessera_starts_the_server_and_one_declaring_nothing_does_not(rule):
    """A window opened on a directory of several repositories: the manifest's glob, searched in the folder for one
    match with the workspace's default excludes, finds a clone declaring Tessera below it and starts the one server,
    which answers for each clone's documents (ADR-25.2.1); below a folder holding no such clone, no server starts."""
    assert rule["above"] == {
        "started": 1, "variables": {"TESSERA_TERMINAL_LINKS": "editor"},
        "searched": [{"folder": "/work", "glob": "**/.tessera/registries.toml", "max": 1}]}, rule["above"]
    assert rule["none"] == {"started": 0, "providers": 0, "variables": {}}, rule["none"]


@pytest.mark.reads_repository
def test_ac232_the_spans_are_asked_once_per_version_after_that_version_s_tokens(rule):
    """Two token answers and a render of one version ask once: a second request for one version would meet the
    server's newest-per-document rule and its own retry, which would answer each other ServerCancelled."""
    assert rule["once"] == [A], rule["once"]


@pytest.mark.reads_repository
def test_ac232_an_answer_for_another_version_keeps_nothing_and_refreshes_nothing(rule):
    assert rule["otherVersion"] == {"commands": [], "parsed": []}, rule["otherVersion"]


@pytest.mark.reads_repository
def test_ac232_a_newer_version_cancels_the_request_in_flight_and_is_asked_once_it_settles(rule):
    assert rule["inFlight"] == [A, A, {**B, "cancelled": True}], rule["inFlight"]
    assert rule["afterSettle"] == [B], rule["afterSettle"]


@pytest.mark.reads_repository
def test_ac232_the_answer_for_the_version_held_is_kept_under_its_text_refreshes_the_preview_and_is_placed(rule):
    assert rule["kept"] == {"commands": ["markdown.preview.refresh"], "parsed": [[[4, 9]]]}, rule["kept"]


@pytest.mark.reads_repository
def test_ac232_a_server_cancelled_answer_for_the_version_held_is_asked_again_and_a_failure_is_written(rule):
    assert rule["retried"] == [B], rule["retried"]
    assert rule["logged"] == ["tessr/previewSpans failed (file:///work/clone/docs/b.md): boom"], rule["logged"]
    assert rule["afterFailure"] == 5, rule["afterFailure"]


@pytest.mark.reads_repository
def test_ac232_the_kept_spans_are_carried_through_an_edit_as_the_editor_carries_its_tokens(rule):
    assert rule["answered"] == [[[2, 7], [10, 15]]], rule["answered"]
    assert rule["shifted"] == [[[3, 8], [11, 16]]], rule["shifted"]
    assert rule["touched"] == [[[10, 15]]], rule["touched"]


@pytest.mark.reads_repository
def test_ac232_close_cancels_the_request_in_flight_and_its_late_answer_refreshes_nothing(rule):
    assert rule["closed"] == {"cancelled": True, "refreshed": 0}, rule["closed"]


@pytest.mark.reads_repository
def test_ac232_a_text_a_preview_renders_with_no_answer_is_asked_at_that_render_once(rule):
    assert rule["atRender"] == [{"uri": "file:///work/clone/docs/d.md", "cancelled": False}], rule["atRender"]


@pytest.mark.reads_repository
def test_ac232_a_document_that_is_not_a_file_markdown_document_is_never_asked(rule):
    """An `untitled:` markdown document and a `file:` plaintext one, at their tokens and at a parse of their text, ask
    nothing; the `file:` markdown document after them is asked."""
    assert rule["notSynced"] == [{"uri": "file:///work/clone/docs/s.md", "cancelled": False}], rule["notSynced"]


@pytest.mark.reads_repository
def test_ac232_a_server_cancelled_answer_is_asked_again_each_time_while_its_version_is_held(rule):
    """Two ServerCancelled in a row ask twice more; the third answer is kept and placed."""
    assert rule["eachTime"] == [{"uri": "file:///work/clone/docs/e.md", "cancelled": False}] * 3, rule["eachTime"]
    assert rule["eachTimeKept"] == {"commands": ["markdown.preview.refresh"], "parsed": [[[4, 9]]]}, \
        rule["eachTimeKept"]


@pytest.mark.reads_repository
def test_ac232_a_server_cancelled_answer_for_a_version_no_longer_held_is_dropped_writing_nothing(rule):
    """The version asked is edited away (no tokens yet, so the request is not cancelled), then answered
    ServerCancelled: no request more, no line written, no refresh."""
    assert rule["noLongerHeld"] == {"requests": 0, "logged": [], "commands": 0}, rule["noLongerHeld"]


@pytest.mark.reads_repository
def test_ac232_an_answer_with_the_spans_the_last_parse_used_runs_no_refresh(rule):
    """The text asked again after an edit and its undo: the same spans as its last parse refresh nothing, other spans
    for that text refresh once and are placed at the next parse."""
    expected = {"first": 1, "parsedFirst": [[[4, 9]]], "same": 0, "other": 1, "parsedOther": [[[0, 3]]], "asked": 3}
    assert rule["refresh"] == expected, rule["refresh"]


@pytest.mark.reads_repository
def test_ac232_a_span_before_an_edit_is_unchanged_and_one_whose_edge_the_change_reaches_is_dropped(rule):
    """Spans [2, 7) and [10, 15): an insertion at 8 leaves the first unchanged and shifts the second; an insertion at
    the first's end, or a deletion ending at the second's start, drops that span."""
    assert rule["edges"] == {"before": [[[2, 7], [11, 16]]], "reachesEnd": [[[11, 16]]], "reachesStart": [[[2, 7]]]}, \
        rule["edges"]


# -- AC-229, the Claude Code mod: its manifest, and its kit tests run by `claude` ----------------------------------
# The mod's behaviour (how a reply's addresses are drawn) is proved by its own kit tests, in `editors/claude-code/tests`,
# against Claude Code's mocks of the host and a fake engine; only `claude plugin test` runs them. Here the suite runs
# that command and `claude plugin validate`, so a red kit test reddens the suite wherever `claude` is installed.

MOD = "editors/claude-code"
KIT = f"{MOD}/tests/citation-links.test.tsx"
KIT_SUMMARY = re.compile(r"^ (\d+) pass\n (\d+) fail$", re.MULTILINE)


def claude_cli() -> str:
    found = shutil.which("claude")
    if found is None:
        absent("claude", "AC-229's kit tests and manifest check run under Claude Code's `claude`, and none is on the PATH")
    return found


@pytest.mark.reads_repository
def test_ac229_the_mod_declares_mark_retired_beside_open_with():
    manifest = json.loads((REPO / MOD / ".claude-plugin/plugin.json").read_text("utf-8"))
    options = {name: (option["type"], option["default"]) for name, option in manifest["userConfig"].items()}
    assert options == {"openWith": ("string", ""), "markRetired": ("boolean", True)}, manifest["userConfig"]


@pytest.mark.reads_repository
def test_ac229_claude_plugin_validate_passes():
    run = subprocess.run([claude_cli(), "plugin", "validate", MOD], cwd=REPO, stdin=subprocess.DEVNULL,
                         capture_output=True, encoding="utf-8", timeout=300)
    assert run.returncode == 0 and "Validation passed" in run.stdout, f"exit {run.returncode}\n{run.stdout}{run.stderr}"


@pytest.mark.reads_repository
def test_ac229_the_mod_s_kit_tests_all_run_and_pass():
    """Every kit test the file declares ran, and none failed: a kit that loads no test, or skips one, is red here."""
    run = subprocess.run([claude_cli(), "plugin", "test", MOD], cwd=REPO, stdin=subprocess.DEVNULL,
                         capture_output=True, encoding="utf-8", timeout=300)
    shown = f"exit {run.returncode}\n{run.stdout}{run.stderr}"
    declared = len(re.findall(r"^test\(", (REPO / KIT).read_text("utf-8"), re.MULTILINE))
    assert declared > 0 and run.returncode == 0, shown
    assert [tuple(map(int, found)) for found in KIT_SUMMARY.findall(run.stdout + run.stderr)] == [(declared, 0)], shown


# -- The repository's marketplace: the plugin a session with no tessr installed adds ------------------------------------

CLOUD_PLUGIN = ".claude/plugins/tessera-cloud"
FIRST_DEVELOPMENT = "0.1.0.dev0"
"""The version before the first release (ADR-32.2.6): while the stated version is it with a local segment, the cloud
plugin builds tessr from the default branch, since PyPI holds no tessr to pin."""


def cloud_door(pinned: str) -> dict:
    """The cloud plugin's one MCP server for a plugin of version `pinned` (AC-588)."""
    source = "git+https://github.com/CodeRoasted/tessera@main" if pinned == FIRST_DEVELOPMENT else f"tessr=={pinned}"
    return {"tessera": {"command": "uvx", "args": ["--from", source, "tessr", "system", "mcp", "--client", "claude-code"]}}


@pytest.mark.reads_repository
def test_ac588_the_root_marketplace_lists_the_plugin_that_starts_the_door_by_uvx_pinned_to_the_last_release():
    """The marketplace at the repository's root (what `claude plugin marketplace add CodeRoasted/tessera` and
    claude.ai's Add marketplace read) lists one plugin, `tessera`, named as the plugin `tessr setup agents` writes, so
    that a machine holding both loads its own and leaves the synced one unloaded; its one MCP server starts tessr by
    uvx, MIT-0 like that plugin, and `claude plugin validate --strict` passes on both. Its version is the stated
    version without its local segment, the last release, and its server installs that release (AC-588)."""
    marketplace = json.loads((REPO / ".claude-plugin/marketplace.json").read_text("utf-8"))
    assert marketplace["plugins"] == [{"name": "tessera", "source": f"./{CLOUD_PLUGIN}"}], marketplace
    manifest = json.loads((REPO / CLOUD_PLUGIN / ".claude-plugin/plugin.json").read_text("utf-8"))
    version = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    pinned = version.partition("+")[0]
    assert (manifest["name"], manifest["version"], manifest["license"], manifest["mcpServers"]) == \
        ("tessera", pinned, "MIT-0", cloud_door(pinned)), \
        f"pyproject's version {version}, the manifest:\n{json.dumps(manifest, indent=1)}"
    assert sorted(path.relative_to(REPO / CLOUD_PLUGIN).as_posix() for path in (REPO / CLOUD_PLUGIN).rglob("*")
                  if path.is_file()) == [".claude-plugin/plugin.json", "LICENSE"], "a component the test does not read"
    assert (REPO / CLOUD_PLUGIN / "LICENSE").read_bytes() == (REPO / "LICENSES/MIT-0.txt").read_bytes(), \
        f"{CLOUD_PLUGIN}/LICENSE is not byte-identical to LICENSES/MIT-0.txt"
    for target in (".", CLOUD_PLUGIN):
        run = subprocess.run([claude_cli(), "plugin", "validate", "--strict", target], cwd=REPO,
                             stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=300)
        assert run.returncode == 0 and "Validation passed" in run.stdout, \
            f"claude plugin validate --strict {target}: exit {run.returncode}\n{run.stdout}{run.stderr}"


@pytest.mark.reads_repository
def test_ac588_the_tree_states_the_last_release_with_the_local_segment_unreleased_or_is_the_release_its_tag_marks():
    """Every commit but a release commit states `<B>+unreleased` (AC-588), and a release commit is the one its tag
    `v<version>` marks (AC-402): a tree stating any other version builds a wheel whose number PyPI may hold for other
    code, or, with another local segment, one the cloud plugin's pin was not read from."""
    version = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    public, plus, local = version.partition("+")
    if plus:
        assert local == "unreleased", f"pyproject.toml states {version}; expected {public}+unreleased"
        return
    head = run_bounded(["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=REPO, capture_output=True,
                       encoding="utf-8")
    tagged = run_bounded(["git", "rev-parse", "--verify", "--quiet", f"refs/tags/v{version}^{{commit}}"], cwd=REPO,
                         capture_output=True, encoding="utf-8")
    assert head.returncode == 0 and tagged.returncode == 0 and tagged.stdout == head.stdout, \
        f"pyproject.toml states {version}, a release, and the tag v{version} does not mark HEAD " \
        f"({head.stdout.strip()}); state {version}+unreleased, or the last release's version +unreleased"


def archived_tree(root: Path) -> Path:
    """`git archive` of the repository's HEAD, extracted into `root`: the tree with no `.git`, as the Action's download
    of a commit holds it."""
    archive = run_bounded(["git", "archive", "--format=tar", "HEAD"], cwd=REPO, capture_output=True)
    assert archive.returncode == 0, f"git archive exited {archive.returncode}: {archive.stderr.decode('utf-8', 'replace')}"
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(root, filter="data")
    assert not (root / ".git").exists(), f"{root} holds a .git"
    return root


def told_version(tessr: Path) -> str:
    told = run_bounded([str(tessr), "--version"], capture_output=True, encoding="utf-8",
                       env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"})
    assert (told.returncode, told.stderr) == (0, ""), f"{tessr} --version: exit {told.returncode}\n{told.stderr}"
    return told.stdout


@pytest.mark.reads_repository
def test_ac588_a_wheel_of_the_tree_with_no_git_states_the_version_of_a_wheel_of_its_clone(tmp_path, wheel):
    """One source of the version (AC-588, ADR-3.2): a wheel built from `git archive` of HEAD, a tree with no `.git`,
    states the version HEAD's `pyproject.toml` states, as the wheel built from the clone does, and `tessr --version`
    of each prints it."""
    stated = tomllib.loads(run_bounded(["git", "show", "HEAD:pyproject.toml"], cwd=REPO, capture_output=True,
                                       encoding="utf-8", check=True).stdout)["project"]["version"]
    archived = built_wheel(tmp_path / "archived-wheel", archived_tree(tmp_path / "archived"))
    for name, built in (("clone", wheel), ("archive", archived)):
        assert built.name.startswith(f"tessr-{stated}-"), f"the {name}'s wheel {built.name} does not state {stated}"
        installed_from(built, tmp_path / f"venv-{name}")
        printed = told_version(venv_executable(tmp_path / f"venv-{name}", "tessr"))
        assert printed.startswith(f"tessr {stated}, build "), f"the {name}'s wheel: {printed}"


@pytest.mark.reads_repository
def test_ac588_a_development_release_installs_by_its_exact_pin_with_no_pre_release_flag(tmp_path):
    """With an index holding only the wheel of `0.1.0.dev1`, `pip install tessr==0.1.0.dev1`, with no `--pre`,
    installs it, and its `tessr --version` prints that version and the build's digest (AC-588)."""
    tree = archived_tree(tmp_path / "tree")
    project = tree / "pyproject.toml"
    text = project.read_text("utf-8")
    stated = tomllib.loads(text)["project"]["version"]
    assert text.count(f'version = "{stated}"\n') == 1, f"{project} states its version otherwise"
    write_lf(project, text.replace(f'version = "{stated}"\n', 'version = "0.1.0.dev1"\n'))
    index = tmp_path / "index"
    built = built_wheel(index, tree)
    assert sorted(path.name for path in index.iterdir()) == [built.name] and built.name.startswith("tessr-0.1.0.dev1-"), \
        sorted(path.name for path in index.iterdir())
    venv = tmp_path / "venv"
    run_bounded([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    installed = run_bounded([sys.executable, "-m", "pip", "--python", str(venv_executable(venv, "python")), "install",
                             "--no-index", "--find-links", str(index), "--disable-pip-version-check", "tessr==0.1.0.dev1"],
                            capture_output=True, encoding="utf-8")
    assert installed.returncode == 0, f"pip install exited {installed.returncode}:\n{installed.stdout}{installed.stderr}"
    printed = told_version(venv_executable(venv, "tessr"))
    assert re.fullmatch(r"tessr 0\.1\.0\.dev1, build [0-9a-f]{12}\n", printed), printed


PYPI_README = "docs/pypi/README.md"
"""The long description PyPI shows for tessr (`[project] readme`): PyPI resolves no link relative to the repository
and shows the page of every release, so each link is absolute, to Tessera's repository, and it holds no image."""
REPOSITORY_URL = "https://github.com/CodeRoasted/tessera"
LINK_TARGETS = re.compile(r"\]\(\s*<?([^)\s>]*)|^\s{0,3}\[[^\]]+\]:\s*<?(\S*?)>?(?:\s|$)|<([a-z][a-z0-9+.-]*:[^>\s]*)>|"
                          r"\b(?:href|src)\s*=\s*[\"']?([^\"'\s>]*)", re.IGNORECASE | re.MULTILINE)
"""Every link target Markdown or HTML can write: an inline link or image, a reference definition, an autolink, an
`href` or `src` attribute."""
IMAGES = re.compile(r"!\[|<img\b|<picture\b|<svg\b", re.IGNORECASE)


def link_targets(text: str) -> list[str]:
    return [next(group for group in found.groups() if group is not None) for found in LINK_TARGETS.finditer(text)]


def test_link_targets_reads_every_form_of_link():
    """The reader `test_the_pypi_readme_links_only_to_the_repository_and_holds_no_image` relies on, on each form it
    must refuse."""
    text = ("[a](docs/a.md) [b]( <https://x.example/b> )\n[c]: ../c.md\n  [d]: <https://x.example/d> \"t\"\n"
            "<https://x.example/e> <a href=\"f.md\">f</a> <img src='g.png'>\n")
    assert link_targets(text) == ["docs/a.md", "https://x.example/b", "../c.md", "https://x.example/d",
                                  "https://x.example/e", "f.md", "g.png"], link_targets(text)
    assert all(IMAGES.search(image) for image in ("![x](y.png)", "<img src=y>", "<picture>", "<svg>"))


@pytest.mark.reads_repository
def test_the_pypi_readme_links_only_to_the_repository_and_holds_no_image():
    """`[project] readme` is `docs/pypi/README.md`, and that file's every link is absolute, at Tessera's repository,
    and it shows no image: PyPI resolves a relative link against nothing and serves no file of the repository."""
    project = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]
    assert project["readme"] == PYPI_README, project["readme"]
    text = (REPO / PYPI_README).read_text("utf-8")
    targets = link_targets(text)
    assert targets, f"{PYPI_README} links nothing; it links the full README, the user guide and LICENSE"
    outside = [target for target in targets
               if not (target == REPOSITORY_URL or target.startswith(f"{REPOSITORY_URL}/"))]
    assert not outside, f"{PYPI_README} links outside {REPOSITORY_URL}/ (a relative link breaks on PyPI): {outside}"
    images = [found.group(0) for found in IMAGES.finditer(text)]
    assert not images, f"{PYPI_README} shows an image, which PyPI cannot serve: {images}"


# -- CONTRIBUTING.md: the tests workflow fails, never skips, a test whose tool it installs --------------------------------

WORKFLOW = REPO / ".github/workflows/tests.yml"
VALIDATED = REPO / "tests/fixtures/validated-claude-code-version.json"


@pytest.mark.reads_repository
def test_the_tests_workflow_requires_every_tool_it_installs_and_runs_the_validated_claude_code():
    text = WORKFLOW.read_text("utf-8")
    required = re.findall(rf"^ +{REQUIRE}: (.+)$", text, re.MULTILINE)
    assert required == [" ".join(TOOLS)], required
    version = re.findall(r'^ +CLAUDE_CODE_VERSION: "([^"]+)"$', text, re.MULTILINE)
    assert version == [json.loads(VALIDATED.read_text("utf-8"))["claude_code"]], (version, VALIDATED.read_text("utf-8"))
    shared = re.compile(r"^  (MARKS|PYTHON|TESSERA_TESTS_REQUIRE|CLAUDE_CODE_VERSION|NODE_VERSION|NODE_OLD_VERSION|"
                        r"VSCODE_VERSION): (.+)$", re.MULTILINE)
    assert len(shared.findall(text)) == 7, shared.findall(text)
    for leg in ("windows", "macos"):
        other = (REPO / f".github/workflows/tests-{leg}.yml").read_text("utf-8")
        assert shared.findall(other) == shared.findall(text), f"the {leg} leg runs the Linux leg's selection and tool versions"
    pins = {line.split("==")[0] for line in (REPO / ".github/test-requirements.txt").read_text("utf-8").splitlines()
            if "==" in line and not line.startswith("#")}
    assert "pre-commit" in pins, sorted(pins)


MEASURE_PINS = REPO / ".github/measure-requirements.txt"
MEASURE_BUILD_PINS = REPO / ".github/measure-build-requirements.txt"
MEASURE_ONLY = frozenset({"claude_agent_sdk", "mcp"})
"""The packages `MEASURE_PINS` installs for AC-576's Agent SDK client, which only the measurement harness may load."""


def pinned_lines(text: str) -> list[str]:
    """The requirement lines of a pins file, each with its continuation lines joined, comments and blanks left out."""
    joined = re.sub(r" *\\\n *", " ", text)
    return [line.strip() for line in joined.splitlines() if line.strip() and not line.lstrip().startswith("#")]


@pytest.mark.reads_repository
def test_the_agent_sdk_client_is_pinned_apart_hashed_and_built_from_its_source():
    """The measurement harness's Agent SDK client is pinned in its own files, never in the product's dependencies or
    the test tools: every pin hashed, the SDK by its source distribution's hash alone, so a wheel of it, which
    bundles a Claude Code executable, is refused; its build backend's pins are the release build's, line for line."""
    lines = pinned_lines(MEASURE_PINS.read_text("utf-8"))
    assert all(" --hash=sha256:" in line for line in lines), [line for line in lines if "--hash" not in line]
    sdk = [line for line in lines if line.startswith("claude-agent-sdk==")]
    assert len(sdk) == 1 and sdk[0].count("--hash=") == 1, sdk
    release = (REPO / ".github/workflows/release.yml").read_text("utf-8")
    inline = re.search(r"build-requirements\.txt\" <<'EOF'\n(.*?)\n *EOF\n", release, re.DOTALL)
    release_pins = [line.strip() for line in inline.group(1).splitlines()]
    assert pinned_lines(MEASURE_BUILD_PINS.read_text("utf-8")) == release_pins, release_pins
    project = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]
    test_tools = pinned_lines((REPO / ".github/test-requirements.txt").read_text("utf-8"))
    for name in ("claude-agent-sdk", "mcp=="):
        assert not any(name in dependency for dependency in project["dependencies"]), project["dependencies"]
        assert not any(line.startswith(name) for line in test_tools), name


@pytest.mark.reads_repository
def test_neither_the_product_nor_the_suite_imports_the_agent_sdk_client():
    """No module of the product, the suite or the CI scripts imports the Agent SDK or the MCP SDK, and a module of
    tools/ imports them only inside a function: the suite imports the harness's modules, and runs with neither
    installed."""
    listed = run_bounded(["git", "ls-files", "-z", "--", "src", "tests", "ci", "tools"], cwd=REPO,
                         capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    found = []
    for name in [name for name in listed if name.endswith(".py") and not name.startswith("tests/fixtures/")]:
        tree = ast.parse((REPO / name).read_bytes(), name)
        top_level = {id(node) for node in tree.body}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                roots = {node.module.split(".")[0]}
            else:
                continue
            if roots & MEASURE_ONLY and (not name.startswith("tools/") or id(node) in top_level):
                found.append(f"{name}:{node.lineno}")
    assert found == [], found


@pytest.mark.parametrize("required, outcome", [("", pytest.skip.Exception), ("pre-commit claude", pytest.fail.Exception),
                                               ("pre-commit", pytest.skip.Exception), ("claude claud", pytest.fail.Exception)])
def test_a_missing_tool_skips_unless_the_environment_requires_it(monkeypatch, required, outcome):
    monkeypatch.setenv(REQUIRE, required)
    with pytest.raises(outcome) as raised:
        absent("claude", "no claude here")
    if required == "claude claud":
        assert str(raised.value) == f"{REQUIRE} names ['claud'], which no test requires; the tools are {list(TOOLS)}"
    elif outcome is pytest.fail.Exception:
        assert str(raised.value) == f"no claude here, and {REQUIRE} requires claude"
    else:
        assert str(raised.value) == "no claude here"


# -- AC-239, the licence copies ----------------------------------------------------------------------------------------

MIT0_TEXT = "LICENSES/MIT-0.txt"
MIT0_PLUGIN_COPY = ".claude/plugins/tessera/LICENSE"
MIT0_MANIFEST = ".claude/plugins/tessera/.claude-plugin/plugin.json"
MIT0_HEADER = "# SPDX-License-Identifier: MIT-0\n"
MIT0_NAMED = re.compile(r"(?:src|\.claude)/[\w./-]*[\w/]")
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
UNICODE_TEXT = "LICENSES/Unicode-3.0.txt"
DEAL_TEXT = "src/tessr/foundation/deal/LICENSE"
DEAL_NAMED = re.compile(r"src/[\w./-]*/")
EXPRESSION = "BUSL-1.1 AND MIT-0 AND Unicode-3.0 AND MIT"
UNICODE_NAMED = re.compile(r"src/[\w./-]*\w")


def mit0_named(licence: str) -> list[str]:
    """The paths the root `LICENSE`'s MIT-0 Files paragraph names, a directory with its trailing `/`: those of its
    items (a) and (b), item (c) being what `tessr setup agents` writes anywhere, which names no path."""
    start = licence.index("MIT-0 Files.")
    return MIT0_NAMED.findall(licence[start:licence.index("(c)", start)])


def unicode_named(licence: str) -> list[str]:
    """The paths the root `LICENSE`'s Unicode Data paragraph names: the files whose tables derive from Unicode's."""
    start = licence.index("Unicode Data.")
    return UNICODE_NAMED.findall(licence[start:licence.index("\n\n", start)])


def deal_named(licence: str) -> list[str]:
    """The directory the root `LICENSE`'s deal Files paragraph names."""
    start = licence.index("deal Files. ")
    return DEAL_NAMED.findall(licence[start:licence.index("\n\n", start)])


def licence_findings(root: Path, tracked: list[str]) -> list[str]:
    """AC-239 over a tree: `root` holds the files, `tracked` lists them relative to it."""
    findings = []
    licence = (root / "LICENSE").read_bytes()
    for path in tracked:
        if path.startswith("editors/") and PurePosixPath(path).name == "LICENSE" and (root / path).read_bytes() != licence:
            findings.append(f"{path}: not byte-identical to the root LICENSE")
    mit0 = (root / MIT0_TEXT).read_bytes()
    if not mit0.startswith(b"MIT No Attribution\n"):
        findings.append(f"{MIT0_TEXT}: its first line is not `MIT No Attribution`")
    if not (root / MIT0_PLUGIN_COPY).is_file() or (root / MIT0_PLUGIN_COPY).read_bytes() != mit0:
        findings.append(f"{MIT0_PLUGIN_COPY}: not byte-identical to {MIT0_TEXT}")
    named = mit0_named(licence.decode("utf-8"))
    if not named:
        findings.append("LICENSE: its MIT-0 Files paragraph names no path")
    for name in named:
        below = [path for path in tracked if path.startswith(name)] if name.endswith("/") else \
            [path for path in tracked if path == name]
        if not below:
            findings.append(f"LICENSE names {name} as an MIT-0 File, and the tree holds no such file")
        for path in below:
            text = (root / path).read_text("utf-8")
            if path.endswith(".py") and not text.startswith(MIT0_HEADER):
                findings.append(f"{path}: does not begin with {MIT0_HEADER.strip()!r}")
            if PurePosixPath(path).name == "SKILL.md":
                front = FRONT_MATTER.match(text)
                if not front or "license: MIT-0" not in front[1].splitlines():
                    findings.append(f"{path}: its front matter does not declare `license: MIT-0`")
            if path == MIT0_MANIFEST and json.loads(text).get("license") != "MIT-0":
                findings.append(f"{path}: does not declare `license` `MIT-0`")
    notice = (root / UNICODE_TEXT).read_text("utf-8") if (root / UNICODE_TEXT).is_file() else ""
    if not notice.startswith("UNICODE LICENSE V3\n"):
        findings.append(f"{UNICODE_TEXT}: its first line is not `UNICODE LICENSE V3`")
    carried = "".join(f"# {line}".rstrip() + "\n" for line in notice.splitlines())
    named = unicode_named(licence.decode("utf-8"))
    if not named:
        findings.append("LICENSE: its Unicode Data paragraph names no path")
    for name in named:
        if name not in tracked:
            findings.append(f"LICENSE names {name} as Unicode Data, and the tree holds no such file")
        elif carried not in (root / name).read_text("utf-8"):
            findings.append(f"{name}: does not carry the notice of {UNICODE_TEXT} byte for byte")
    named = deal_named(licence.decode("utf-8"))
    if named != [f"{PurePosixPath(DEAL_TEXT).parent}/"] or not [path for path in tracked if path.startswith(named[0])]:
        findings.append(f"LICENSE names {named} for its deal Files, not the directory of {DEAL_TEXT} and its files")
    notice = (root / DEAL_TEXT).read_text("utf-8") if (root / DEAL_TEXT).is_file() else ""
    if not notice.startswith("MIT License\n") or "\nCopyright (c) 2019 Gram <" not in notice:
        findings.append(f"{DEAL_TEXT}: not the MIT License with deal's copyright line")
    project = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]
    if project.get("license") != EXPRESSION or \
            project.get("license-files") != ["LICENSE", MIT0_TEXT, UNICODE_TEXT, DEAL_TEXT]:
        findings.append(f"pyproject.toml: license {project.get('license')!r}, license-files {project.get('license-files')!r}")
    return findings


def tracked_files(root: Path) -> list[str]:
    out = run_bounded(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode("utf-8")
    return sorted(path for path in out.split("\0") if path)


@pytest.mark.reads_repository
def test_ac239_every_licence_copy_is_the_licence_it_names():
    tracked = tracked_files(REPO)
    findings = licence_findings(REPO, tracked)
    assert findings == [], "AC-239:\n" + "\n".join(findings)
    named = mit0_named((REPO / "LICENSE").read_text("utf-8"))
    assert "src/tessr/registries/agents.py" in named and ".claude/plugins/" in named, named
    assert unicode_named((REPO / "LICENSE").read_text("utf-8")) == ["src/tessr/foundation/unicode15.py"]
    assert deal_named((REPO / "LICENSE").read_text("utf-8")) == ["src/tessr/foundation/deal/"]
    assert [path for path in tracked if path.startswith("editors/") and path.endswith("/LICENSE")] == \
        ["editors/claude-code/LICENSE", "editors/vscode/LICENSE"], "a copy the check would not see"


@pytest.mark.reads_repository
@pytest.mark.parametrize(("plant", "expected"), [
    ("editors/vscode/LICENSE", "editors/vscode/LICENSE: not byte-identical to the root LICENSE"),
    ("editors/claude-code/LICENSE", "editors/claude-code/LICENSE: not byte-identical to the root LICENSE"),
    (MIT0_PLUGIN_COPY, f"{MIT0_PLUGIN_COPY}: not byte-identical to {MIT0_TEXT}"),
    ("src/tessr/registries/agents.py", "src/tessr/registries/agents.py: does not begin with"),
    (".claude/skills/tessera-map/SKILL.md", ".claude/skills/tessera-map/SKILL.md: its front matter does not declare"),
    (MIT0_MANIFEST, f"{MIT0_MANIFEST}: does not declare `license` `MIT-0`"),
    (UNICODE_TEXT, "src/tessr/foundation/unicode15.py: does not carry the notice of"),
    ("src/tessr/foundation/unicode15.py", "src/tessr/foundation/unicode15.py: does not carry the notice of"),
    (DEAL_TEXT, f"{DEAL_TEXT}: not the MIT License with deal's copyright line"),
    ("pyproject.toml# AND Unicode-3.0", "pyproject.toml: license 'BUSL-1.1 AND MIT-0 AND MIT',"),
    ("pyproject.toml# AND MIT\"", "pyproject.toml: license 'BUSL-1.1 AND MIT-0 AND Unicode-3.0',"),
    (f'pyproject.toml#, "{UNICODE_TEXT}"', f"pyproject.toml: license {EXPRESSION!r}, license-files"),
    (f'pyproject.toml#, "{DEAL_TEXT}"', f"pyproject.toml: license {EXPRESSION!r}, license-files"),
])
def test_ac239_a_drifted_copy_or_a_missing_identifier_is_found(tmp_path, plant, expected):
    """Each file is copied from the repository and one is drifted: a licence copy by one byte, a named file by the loss
    of its identifier, the Unicode notice by one byte of its text or of the copy a named file carries, deal's notice
    by its copyright line, the package's licence metadata by the loss of a licence from its expression or of its text
    from its licence files."""
    tracked = tracked_files(REPO)
    licence = (REPO / "LICENSE").read_text("utf-8")
    kept = [path for path in tracked if path in ("LICENSE", MIT0_TEXT, UNICODE_TEXT, DEAL_TEXT, "pyproject.toml")
            or (path.startswith("editors/") and path.endswith("/LICENSE"))
            or any(path.startswith(name) for name in mit0_named(licence)) or path in unicode_named(licence)]
    for path in kept:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / path, tmp_path / path)
    assert licence_findings(tmp_path, kept) == []
    plant, _, drift = plant.partition("#")
    target = tmp_path / plant
    data = target.read_bytes()
    if drift:
        drifted = data.replace(drift.encode(), b'"' if drift.startswith(" AND MIT") else b"", 1)
    elif plant == DEAL_TEXT:
        drifted = data.replace(b"2019 Gram", b"2019", 1)
    elif plant in (UNICODE_TEXT, "src/tessr/foundation/unicode15.py"):
        drifted = data.replace(b"1991-2026 Unicode", b"1991-2025 Unicode", 1)
    elif plant.endswith("LICENSE"):
        drifted = data.replace(b"Licensor", b"Licenser", 1) if b"Licensor" in data else data.replace(b"MIT", b"MlT", 1)
    elif plant.endswith(".json"):
        drifted = data.replace(b'"license":"MIT-0"', b'"license":"MIT"', 1)
    else:
        drifted = data.replace(b"MIT-0", b"MIT", 1)
    assert drifted != data, f"the plant changed nothing in {plant}"
    target.write_bytes(drifted)
    found = licence_findings(tmp_path, kept)
    assert [line for line in found if line.startswith(expected)] and len(found) == 1, found


# -- tools/published_check.py, the check of a release once PyPI holds it, rehearsed before any upload -------------
# AC-588's release check judges the tagged commit before its upload; this one judges what the index then serves.
# Rehearsed from a copy of the tree under test that states `0.1.0.dev1` and whose cloud plugin pins it, against that
# copy's own wheel and no index. The check passes with a bound no runner misses; it fails naming the cold start when
# the bound is missed, and naming the manifest when the version asked is not the one pinned. Its scratch clone, its
# door's error answers and its wait for the index are judged on its functions.

RELEASE_VERSION = "0.1.0.dev1"
CLOUD_MANIFEST = ".claude/plugins/tessera-cloud/.claude-plugin/plugin.json"
PROJECT_SERVERS = ".mcp.json"


def find_uvx() -> str | None:
    beside = executable(Path(sys.executable).parent, "uvx")
    return str(beside) if beside.exists() else shutil.which("uvx")


requires_uvx = pytest.mark.skipif(find_uvx() is None, reason="uvx is not installed")


@pytest.fixture(scope="module")
def release_tree(tmp_path_factory) -> tuple[Path, Path]:
    """A clone-able copy of the tree under test's tracked files as its release commit would state them,
    `RELEASE_VERSION` in `pyproject.toml` and the cloud plugin and `.mcp.json` pinning it, committed; and a folder
    holding its wheel alone."""
    tree = tmp_path_factory.mktemp("release") / "tree"
    listed = run_bounded(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True).stdout
    for name in filter(None, listed.decode("utf-8").split("\0")):
        if (REPO / name).is_file():
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, tree / name)
    project = (tree / "pyproject.toml").read_text("utf-8")
    stated = next(line for line in project.splitlines() if line.startswith("version = "))
    write_lf(tree / "pyproject.toml", project.replace(stated, f'version = "{RELEASE_VERSION}"', 1))
    manifest = json.loads((tree / CLOUD_MANIFEST).read_text("utf-8"))
    manifest["version"] = RELEASE_VERSION
    manifest["mcpServers"]["tessera"]["args"][:2] = ["--from", f"tessr=={RELEASE_VERSION}"]
    write_lf(tree / CLOUD_MANIFEST, json.dumps(manifest, indent=2) + "\n")
    write_lf(tree / PROJECT_SERVERS, json.dumps({"mcpServers": manifest["mcpServers"]}, indent=2) + "\n")
    for argv in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "release"]):
        run_bounded(["git", *argv], cwd=tree, check=True, capture_output=True)
    wheels = tmp_path_factory.mktemp("wheels")
    built_wheel(wheels, tree)
    return tree, wheels


def published_check(tree: Path, wheels: Path, *argv: str) -> subprocess.CompletedProcess:
    return run_bounded([sys.executable, str(tree / "tools/published_check.py"), *argv, "--find-links", str(wheels),
                        "--uvx", find_uvx()], cwd=tree, capture_output=True, encoding="utf-8")


@pytest.mark.reads_repository
@requires_uvx
def test_the_published_check_passes_on_the_release_installed_and_its_door_started_from_its_wheel(release_tree):
    run = published_check(*release_tree, RELEASE_VERSION, "--limit-s", "60")
    assert run.returncode == 0, (run.returncode, run.stdout, run.stderr)
    lines = run.stdout.splitlines()
    assert lines[0] == f"published check: the cloud plugin and {PROJECT_SERVERS} pin tessr=={RELEASE_VERSION}", lines
    assert lines[1].startswith(f"published check: installed in a new environment: tessr {RELEASE_VERSION}, build "), lines
    assert lines[2].startswith("published check: the cloud plugin's door, cold (empty uv cache): tools/list answered in ")
    assert ", brief, " in lines[2] and lines[2].endswith(f"version {RELEASE_VERSION}"), lines
    assert lines[3].startswith("published check: the same, warm (uv cache filled, engine started again): ") and \
        lines[3].endswith(" s (measured, not judged)"), lines
    assert lines[4:] == [f"published check: tessr {RELEASE_VERSION} passes"], lines


@pytest.mark.reads_repository
@requires_uvx
def test_the_published_check_fails_a_cold_start_over_its_bound(release_tree):
    run = published_check(*release_tree, RELEASE_VERSION, "--limit-s", "0.001")
    assert run.returncode == 1, (run.returncode, run.stdout, run.stderr)
    assert run.stdout.splitlines()[-1].startswith("published check: failed: the cold start took ") and \
        "over the 0.00 s bound" in run.stdout, run.stdout


@pytest.mark.reads_repository
@requires_uvx
def test_the_published_check_fails_a_version_the_cloud_plugin_does_not_pin(release_tree):
    run = published_check(*release_tree, "0.1.0.dev2")
    assert run.returncode == 1, (run.returncode, run.stdout, run.stderr)
    assert run.stdout.strip() == (f"published check: failed: {CLOUD_MANIFEST} states version {RELEASE_VERSION} and runs uvx --from "
                                  f"tessr=={RELEASE_VERSION}, not uvx --from tessr==0.1.0.dev2: run this from a clone of the "
                                  "default branch once the release pull request has merged"), run.stdout


@pytest.mark.reads_repository
def test_the_published_check_fails_a_project_server_file_that_runs_another_server_than_the_cloud_plugin(tmp_path):
    """Step 1 reads `.mcp.json` beside the cloud plugin (ADR-12.2): a `tessera` server other than the plugin's fails
    the check, naming both, before anything is installed."""
    tree = tmp_path / "tree"
    for name in ("tools/published_check.py", CLOUD_MANIFEST):
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / name, tree / name)
    manifest = json.loads((tree / CLOUD_MANIFEST).read_text("utf-8"))
    pinned = manifest["version"]
    server = manifest["mcpServers"]["tessera"]
    other = {**server, "args": ["--from", "tessr==0.0.1", *server["args"][2:]]}
    write_lf(tree / PROJECT_SERVERS, json.dumps({"mcpServers": {"tessera": other}}, indent=2) + "\n")
    (tmp_path / "wheels").mkdir()
    run = run_bounded([sys.executable, str(tree / "tools/published_check.py"), pinned, "--find-links",
                       str(tmp_path / "wheels"), "--uvx", sys.executable], cwd=tree, capture_output=True,
                      encoding="utf-8")
    assert run.returncode == 1, (run.returncode, run.stdout, run.stderr)
    assert run.stdout.strip() == (f"published check: failed: {PROJECT_SERVERS} runs its tessera server as "
                                  f"{json.dumps(other, sort_keys=True)}, and {CLOUD_MANIFEST} as "
                                  f"{json.dumps(server, sort_keys=True)}: a release states the same server in both"), \
        run.stdout


def committed_check(root: Path) -> Path:
    """A repository at `root` holding, in one commit on `main`, the published check and the two files its first step
    reads, as this tree states them: what its scratch clone and its default branch are judged on. Not the release tree:
    cloned under a test's temporary folder, that tree's longest path passes Windows' 260 characters."""
    for name in ("tools/published_check.py", CLOUD_MANIFEST, PROJECT_SERVERS):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / name, root / name)
    for argv in (["init", "-q", "-b", "main"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "release"]):
        run_bounded(["git", *argv], cwd=root, check=True, capture_output=True)
    return root


@pytest.mark.reads_repository
def test_the_published_checks_scratch_clone_records_the_default_branch_from_a_detached_worktree(tmp_path,
                                                                                                 monkeypatch):
    """Run from a detached worktree of a clone, whose own clone would record a remote HEAD naming no branch, the
    scratch clone the door starts in holds the worktree's commit as a clone of the public repository does: the default
    branch checked out at it, its remote-tracking ref at it, and the remote's HEAD naming that branch. A release before
    the engine served a clone with no default branch refused that one."""
    tree = committed_check(tmp_path / "tree")
    public, detached, served = tmp_path / "public", tmp_path / "detached", tmp_path / "served"
    run_bounded(["git", "clone", "--quiet", str(tree), str(public)], check=True, capture_output=True)
    run_bounded(["git", "worktree", "add", "--quiet", "--detach", str(detached)], cwd=public, check=True,
                capture_output=True)
    commit = run_bounded(["git", "rev-parse", "HEAD"], cwd=detached, check=True, capture_output=True,
                         encoding="utf-8").stdout.strip()
    check = published_check_module()
    monkeypatch.setattr(check, "REPO", detached)
    assert check.default_branch() == "main"
    check.served_clone(served, "main")

    def git(*argv: str) -> str:
        return run_bounded(["git", *argv], cwd=served, check=True, capture_output=True,
                           encoding="utf-8").stdout.strip()

    assert git("symbolic-ref", "--short", "HEAD") == "main"
    assert git("symbolic-ref", "refs/remotes/origin/HEAD") == "refs/remotes/origin/main"
    assert git("rev-parse", "HEAD", "refs/remotes/origin/main").split() == [commit, commit]


@pytest.mark.reads_repository
def test_the_published_check_cannot_run_from_a_checkout_that_names_no_default_branch(tmp_path):
    """No remote HEAD and no branch checked out: the check names the default branch from neither and cannot run,
    before it installs anything."""
    checkout = committed_check(tmp_path / "checkout")
    run_bounded(["git", "checkout", "--quiet", "--detach"], cwd=checkout, check=True, capture_output=True)
    pinned = json.loads((checkout / CLOUD_MANIFEST).read_text("utf-8"))["version"]
    (tmp_path / "wheels").mkdir()
    run = run_bounded([sys.executable, str(checkout / "tools/published_check.py"), pinned, "--find-links",
                       str(tmp_path / "wheels"), "--uvx", sys.executable], cwd=checkout, capture_output=True,
                      encoding="utf-8")
    assert run.returncode == 2, (run.returncode, run.stdout, run.stderr)
    assert run.stdout.splitlines()[-1] == (
        "published check: cannot run: this checkout records no HEAD for origin and has no branch checked out, so the "
        "check cannot name the default branch: git remote set-head origin --auto"), run.stdout


@cache
def published_check_module():
    spec = importlib.util.spec_from_file_location("published_check", REPO / "tools/published_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REFUSING_SERVER = """import json, select, sys
sys.stdin.readline()
print(json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32000, "message": "tessr: error[E-CONFIG-SOURCE]",
      "data": {"error": [{"code": "E-CONFIG-SOURCE", "message": "no default branch", "next": "set it"}]}}}),
      flush=True)
select.select([sys.stdin], [], [], 20)
"""


@pytest.mark.runs_scripts
def test_the_published_check_reports_an_error_the_door_answers_with_its_code_and_message(tmp_path):
    """A door that answers `initialize` with an error and stays up (as a refused start does, until its input closes or
    20 s pass) fails the step at that answer, naming its JSON-RPC code and the engine's code, message and `next:`
    line, not as a server that ended before answering."""
    check = published_check_module()
    write_lf(tmp_path / "server.py", REFUSING_SERVER)
    with pytest.raises(check.Failed) as failed:
        check.door([sys.executable, "-I", str(tmp_path / "server.py")], tmp_path, check.clean_environment())
    assert str(failed.value) == (f"{sys.executable} -I {tmp_path / 'server.py'}: the server answered initialize "
                                 "with error -32000, E-CONFIG-SOURCE: no default branch; next: set it")


@pytest.mark.runs_scripts
def test_the_published_check_waits_for_the_index_to_serve_a_new_upload_and_says_so(capsys):
    """pip's and uv's words for a version the index does not serve yet are a lag: the step is tried again, each wait
    printed, until it passes or the wait is spent, and then it fails naming the wait and the last refusal."""
    check = published_check_module()
    for said in ("ERROR: No matching distribution found for tessr==9.9.9",
                 "Because there is no version of tessr==9.9.9 and you require tessr==9.9.9, we can conclude"):
        assert check.LAGGING.search(said), said
    tries = iter([check.Lagging("first"), check.Lagging("second"), "served"])

    def step():
        answer = next(tries)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert check.Waiting("9.9.9", 60.0, 0.0).tried(step) == "served"
    waited = capsys.readouterr().out.splitlines()
    assert len(waited) == 2 and all(line.startswith(
        "published check: the index does not serve tessr==9.9.9 yet; trying again in 0 s (") for line in waited), waited

    def lagging():
        raise check.Lagging("pip install tessr==9.9.9: exit 1: ERROR: No matching distribution found for tessr==9.9.9")

    with pytest.raises(check.Failed) as failed:
        check.Waiting("9.9.9", 0.0, 0.0).tried(lagging)
    assert not isinstance(failed.value, check.Lagging)
    assert str(failed.value).startswith("the index did not serve tessr==9.9.9 within 0 s: pip install tessr==9.9.9: "
                                        "exit 1: ERROR: No matching distribution found"), failed.value


@pytest.mark.reads_repository
def test_the_project_server_file_runs_the_door_as_the_cloud_plugin_runs_it():
    """ADR-12.2: Tessera's root `.mcp.json`, the server a hosted session starts beside the plugin, declares the one
    server `tessera`, the same command and arguments as the cloud plugin's, so its pin is the plugin's."""
    project = json.loads((REPO / PROJECT_SERVERS).read_text("utf-8"))
    manifest = json.loads((REPO / CLOUD_PLUGIN / ".claude-plugin/plugin.json").read_text("utf-8"))
    assert project == {"mcpServers": manifest["mcpServers"]}, (project, manifest["mcpServers"])
