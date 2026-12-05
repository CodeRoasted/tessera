"""The build digest (UG-21.1, amended; ADR-19): computed over the whole `tessr` package directory, never over the
directory of the module that computes it; AC-311, the digest is its definition on a tree of every case its walk skips
or orders; and AC-186, a checkout of this repository holds its commit's bytes, so one commit has one build digest
whatever the clone's `core.autocrlf`."""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from support.world import LONG_PATHS, REPO, package_copy, run_bounded, write_lf

PROBE = "from tessr.foundation.wire import build_digest; print(build_digest())"


ATTRIBUTES = ["* text=auto eol=lf", "tests/fixtures/** -text", "",
              "# tessera:begin (registry files whose rows git merges by union)", "/docs/lexicon.md merge=union",
              "/src/tessr/manual/words.md merge=union", "# tessera:end"]
"""The root `.gitattributes`, line by line: the line endings, then the block `tessr setup converge` writes for the
Global registry's files (ADR-26.2.18). A directory whose data files git must keep verbatim declares their `-text` in its
own `.gitattributes`, so the root file names no path the public half's cut leaves out (ADR-33.2.10)."""
CR_FREE = ("src", "ci", "tools", "tests", "action.yml")


def digest_of(root) -> str:
    return subprocess.run([sys.executable, "-c", PROBE], env={**os.environ, "PYTHONPATH": str(root)},
                          capture_output=True, encoding="utf-8", check=True, timeout=60).stdout.strip()


def git(cwd: Path, *args: str, autocrlf: str = "false", stdin: bytes = b"") -> bytes:
    proc = run_bounded(["git", "-c", f"core.autocrlf={autocrlf}", *args], cwd=cwd, capture_output=True, input=stdin)
    assert proc.returncode == 0, (f"git {' '.join(args)} in {cwd} (autocrlf {autocrlf}): exit {proc.returncode}: "
                                  f"{proc.stderr.decode('utf-8', 'replace')}")
    return proc.stdout


@pytest.fixture(scope="module")
def checkouts(tmp_path_factory) -> dict[str, Path]:
    """Two clones of this repository's HEAD, one checked out with `core.autocrlf=true` (the Windows installer's
    default), one with `core.autocrlf=false`; each with `core.longpaths` (`LONG_PATHS`)."""
    root = tmp_path_factory.mktemp("checkouts")
    clones = {}
    for autocrlf in ("true", "false"):
        path = root / f"autocrlf-{autocrlf}"
        git(root, "clone", "-q", "--no-local", *LONG_PATHS, str(REPO), str(path), autocrlf=autocrlf)
        clones[autocrlf] = path
    return clones


@pytest.mark.reads_repository
def test_ac186_the_attributes_are_exactly_the_declared_lines(checkouts):
    held = (checkouts["true"] / ".gitattributes").read_bytes()
    assert held == ("\n".join(ATTRIBUTES) + "\n").encode("ascii"), (
        f"HEAD's .gitattributes holds {held!r}, expected the lines {ATTRIBUTES}")


@pytest.mark.reads_repository
def test_ac186_an_autocrlf_checkout_holds_its_commits_bytes(checkouts):
    clone = checkouts["true"]
    status = git(clone, "status", "--porcelain", "--no-renames", autocrlf="true")
    assert status == b"", f"git status of the autocrlf=true clone is not empty: {status!r}"
    tracked = [path for path in git(clone, "ls-files", "-z", "--", *CR_FREE).decode("utf-8").split("\0") if path]
    with_cr = [path for path in tracked if b"\r" in (clone / path).read_bytes()]
    assert tracked and not with_cr, f"{len(with_cr)} of {len(tracked)} files of {CR_FREE} hold a CR byte: {with_cr[:20]}"
    attrs = git(clone, "check-attr", "-z", "--stdin", "text", stdin=git(clone, "ls-files", "-z")).split(b"\0")
    verbatim = [attrs[index].decode("utf-8") for index in range(0, len(attrs) - 2, 3) if attrs[index + 2] == b"unset"]
    assert verbatim, "no tracked file lies below a -text pattern"
    differ = [path for path in verbatim if (clone / path).read_bytes() != git(clone, "cat-file", "blob", f"HEAD:{path}")]
    assert not differ, f"{len(differ)} of {len(verbatim)} files below a -text pattern differ from their blob: {differ[:20]}"


@pytest.mark.reads_repository
def test_ac186_one_commit_has_one_build_digest_whatever_the_checkout(checkouts):
    digests = {autocrlf: digest_of(clone / "src") for autocrlf, clone in checkouts.items()}
    assert digests["true"] == digests["false"], f"build digest by core.autocrlf: {digests}"


@pytest.mark.reads_repository
def test_ac186_renormalizing_a_fresh_clone_stages_nothing(checkouts):
    clone = checkouts["false"]
    git(clone, "add", "--renormalize", ".")
    staged = git(clone, "diff", "--cached", "--name-only", "--no-renames")
    assert staged == b"", f"git add --renormalize . staged: {staged.decode('utf-8', 'replace')}"


@pytest.mark.parametrize("edited", ["doors/cli.py", "engine/engine.py", "config/presets/full/registries.toml",
                                    "config/schema/tessera-config-*.json", "foundation/wire.py", "__init__.py"])
def test_editing_any_file_of_the_package_changes_the_build_digest(tmp_path, edited):
    source = package_copy(tmp_path)
    copy = source / "tessr"
    before = digest_of(source)
    target = next(copy.glob(edited))
    target.write_bytes(target.read_bytes() + b"\n")
    after = digest_of(source)
    assert after != before, f"appending a newline to tessr/{edited} left the build digest at {before}"


def test_a_bytecode_cache_leaves_the_build_digest_unchanged(tmp_path):
    source = package_copy(tmp_path)
    copy = source / "tessr"
    before = digest_of(source)
    (copy / "doors/__pycache__").mkdir(exist_ok=True)
    (copy / "doors/__pycache__/planted.cpython-312.pyc").write_bytes(b"not source")
    assert digest_of(source) == before, "a file below __pycache__/ changed the build digest"


# -- AC-311 the build digest, taken by its definition -------------------------------------------------------

def defined_digest(source: Path) -> str:
    """AC-311's definition, computed here by another walk than the package's: the SHA-256 of `<version> NUL`, the
    version `pyproject.toml` beside `source` states, then of `<relative path> NUL <byte length> NUL <bytes>` for every
    regular file of `source/tessr` outside `__pycache__/` and not a symbolic link, a directory that is a symbolic link
    entered by no path, sorted by relative POSIX path as UTF-8 bytes."""
    version = tomllib.loads((source.parent / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    package = source / "tessr"
    files = []
    for directory, subdirectories, names in os.walk(package, followlinks=False):
        subdirectories[:] = [name for name in subdirectories if name != "__pycache__"]
        for name in names:
            path = Path(directory) / name
            if name != "__pycache__" and stat.S_ISREG(os.lstat(path).st_mode):
                files.append((path.relative_to(package).as_posix().encode("utf-8", "surrogateescape"), path))
    digest = hashlib.sha256(version.encode("utf-8") + b"\0")
    for relative, path in sorted(files):
        data = path.read_bytes()
        digest.update(relative + b"\0" + str(len(data)).encode("ascii") + b"\0" + data)
    return digest.hexdigest()


def test_ac311_the_digest_is_its_definition_on_a_tree_of_every_case_the_walk_skips_or_orders(tmp_path):
    """AC-311: a nested directory, beside a file and a directory whose names sort before `/` in bytes and after it
    in a walk that descends first (`nested-file.txt`, `nested.d/`); `__pycache__` at two depths, one a file; a
    symbolic link to a file and one to a directory; an empty file; a file named with `é`."""
    source = package_copy(tmp_path)
    package = source / "tessr"
    (package / "nested/deeper").mkdir(parents=True)
    write_lf(package / "nested/deeper/leaf.txt", "leaf\n")
    write_lf(package / "nested/one.py", "one\n")
    write_lf(package / "nested-file.txt", "beside\n")
    (package / "nested.d").mkdir()
    write_lf(package / "nested.d/inner.txt", "inner\n")
    (package / "__pycache__").mkdir(exist_ok=True)
    (package / "__pycache__/top.cpython-312.pyc").write_bytes(b"top")
    (package / "nested/deeper/__pycache__").mkdir()
    (package / "nested/deeper/__pycache__/deep.cpython-312.pyc").write_bytes(b"deep")
    (package / "nested/__pycache__").write_bytes(b"a file named __pycache__")
    (package / "empty").write_bytes(b"")
    write_lf(package / "café.txt", "é\n")
    try:
        os.symlink(package / "nested/one.py", package / "link-to-file.py")
        os.symlink(package / "nested", package / "link-to-directory", target_is_directory=True)
    except OSError as refused:
        pytest.skip(f"this account cannot make a symbolic link here: {refused}")
    expected = defined_digest(source)
    found = digest_of(source)
    assert found == expected, (f"package_digest is {found}, its definition computes {expected} over "
                               f"{sorted(path.relative_to(package).as_posix() for path in package.rglob('*'))}")
