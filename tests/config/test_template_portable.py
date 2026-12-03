"""AC-187: every name tessr admits is portable (UGD-16.1, ADR-4.2), the same rule on every OS: storage paths, S3
under case folding and NFC, template rule T5, mint, adoption and check's arm C2; the slug policy unchanged."""

from __future__ import annotations

import os

import pytest

from support.world import configured, local_repo_with

REF = "refs/tessera/alloc/dec"
CREATABLE_HERE = pytest.mark.skipif(os.name == "nt", reason="Windows cannot create the non-portable name")


def declaration(template: str | None = None, path: str = "docs/dec", extra: str = "") -> str:
    """The configuration, without its `[allocator]` table: `dec` at `path` under `template`, and `notes` at `extra`."""
    file_name = "" if template is None else f"file_name = '{template}'\n"
    registries = ('schema = 14\n\n[project]\nname = "portable"\n\n'
                  '[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n\n'
                  f'[registries.dec.storage]\nkind = "directory"\npath = "{path}"\n{file_name}')
    if extra:
        registries += ('\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n'
                       f'[registries.notes.storage]\nkind = "directory"\npath = "{extra}"\n')
    return registries


def committed(world, registries: str):
    repo = world.repo("repo")
    (repo / ".tessera").mkdir()
    (repo / ".tessera/registries.toml").write_bytes(configured(registries, "").encode("utf-8"))
    world.commit_all(repo, "configuration")
    return repo


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "error" in payload, f"expected a refusal, got exit {result.code}: {payload}"
    return payload["error"] if isinstance(payload["error"], list) else [payload["error"]]


@pytest.mark.parametrize("path", ["docs/con", "docs/a:b", "docs/dec.", "docs/dec "])
def test_ac187_a_storage_path_that_is_not_portable_is_refused(world, path):
    repo = committed(world, declaration(path=path))
    result = world.tessr(repo, "setup", "validate", "--json")
    found = [(error["code"], error["location"]) for error in errors_of(result)]
    assert result.code == 1 and found == [("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.dec.storage.path")], (
        f"storage path {path!r}: exit {result.code}, found {found}")
    message = errors_of(result)[0]["message"]
    assert "not an acceptable storage path" in message, message


def test_ac187_two_storage_paths_equal_under_case_folding_are_s3(world):
    repo = committed(world, declaration(path="docs/DEC", extra="docs/dec"))
    result = world.tessr(repo, "setup", "validate", "--json")
    errors = errors_of(result)
    found = [(error["code"], error["location"]) for error in errors]
    assert result.code == 1 and found == [("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.notes.storage.path")], found
    assert errors[0]["message"] == "storage paths overlap" and "under case folding and NFC" in errors[0]["found"], (
        errors[0])


@pytest.mark.parametrize("template", ["LPT{n}.md", "{n}-{title}?.md"])
def test_ac187_a_template_rendering_a_name_that_is_not_portable_breaks_t5(world, template):
    repo = committed(world, declaration(template))
    result = world.tessr(repo, "setup", "validate", "--json")
    errors = errors_of(result)
    found = [(error["code"], error["location"]) for error in errors]
    assert result.code == 1 and found == [("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.dec.storage.file_name")], found
    assert "(T5:" in errors[0]["message"], errors[0]["message"]


def numbered(world, template: str, files: dict[str, str]):
    return local_repo_with(world, files, declaration(template))


def test_ac187_a_title_rendering_a_device_name_is_refused_before_allocation(world):
    repo = numbered(world, "{n}/{title}.md", {f"docs/dec/{n}/first.md": f"# DEC-{n} — First\n" for n in (1, 2, 3)})
    before = world.git(repo, "rev-parse", REF)
    refused = world.tessr(repo, "mint", "dec", "Con", "--json")
    codes = [error["code"] for error in errors_of(refused)]
    assert refused.code == 1 and codes == ["E-MINT-TITLE"], f"exit {refused.code}: {refused.out}"
    assert world.git(repo, "rev-parse", REF) == before, "a refused title moved the ledger ref"
    minted = world.tessr(repo, "mint", "dec", "Console", "--json")
    assert minted.code == 0 and minted.json()["path"] == "docs/dec/4/console.md", minted.out


def test_ac187_a_locator_equal_to_a_tracked_path_under_folding_is_refused_before_allocation(world):
    files = {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Entry\n" for n in (1, 2, 3)}
    repo = numbered(world, "{PREFIX}-{n}.md", {**files, "docs/dec/dec-4.md": "# Draft\n"})
    before = world.git(repo, "rev-parse", REF)
    refused = world.tessr(repo, "mint", "dec", "Fourth", "--json")
    errors = errors_of(refused)
    assert refused.code == 1 and [error["code"] for error in errors] == ["E-MINT-EXISTS"], refused.out
    assert errors[0]["location"] == "docs/dec/DEC-4.md" and "docs/dec/dec-4.md" in errors[0]["found"], errors[0]
    assert world.git(repo, "rev-parse", REF) == before, "a refused mint moved the ledger ref"
    assert sorted(os.listdir(repo / "docs/dec")) == ["DEC-1.md", "DEC-2.md", "DEC-3.md", "dec-4.md"], (
        f"a refused mint wrote a file: {sorted(os.listdir(repo / 'docs/dec'))}")


@CREATABLE_HERE
def test_ac187_a_tracked_path_under_folding_is_named_before_a_file_at_the_entry_path(world):
    """Where a disk keeps `DEC-4.md` and `dec-4.md` apart, the entry path's own untracked file and a tracked file equal
    to it under case folding stand side by side: `mint` and `mint --plan` both name the tracked one, the refusal a
    case-folding disk gives, where the tracked file is also found at the entry path itself."""
    files = {f"docs/dec/DEC-{n}.md": f"# DEC-{n} — Entry\n" for n in (1, 2, 3)}
    repo = numbered(world, "{PREFIX}-{n}.md", {**files, "docs/dec/dec-4.md": "# Draft\n"})
    (repo / "docs/dec/DEC-4.md").write_bytes(b"# Untracked\n")
    before = world.git(repo, "rev-parse", REF)
    for argv in (("mint", "dec", "Fourth", "--json"), ("mint", "dec", "Fourth", "--plan", "--json")):
        refused = world.tessr(repo, *argv)
        errors = errors_of(refused)
        assert refused.code == 1 and [error["code"] for error in errors] == ["E-MINT-EXISTS"], (
            f"tessr {' '.join(argv)}: {refused.out}")
        assert errors[0]["location"] == "docs/dec/DEC-4.md" and errors[0]["found"] == "docs/dec/dec-4.md", (
            f"tessr {' '.join(argv)}: {errors[0]}")
    assert world.git(repo, "rev-parse", REF) == before, "a refused mint moved the ledger ref"


@CREATABLE_HERE
def test_ac187_adopt_refuses_a_candidate_that_is_not_portable(world):
    repo = numbered(world, "{n}-{title}/README.md", {"docs/dec/1-first/README.md": "# DEC-1 — First\n"})
    candidate = repo / "docs/dec/7-aux./README.md"
    candidate.parent.mkdir()
    candidate.write_bytes(b"# Auxiliary\n")
    for argv in (("adopt", "docs/dec/7-aux./README.md", "--json"),
                 ("adopt", "docs/dec/7-aux./README.md", "--plan", "--json")):
        result = world.tessr(repo, *argv)
        found = [(error["code"], error["location"]) for error in errors_of(result)]
        assert result.code == 1 and found == [("E-FORM-PORTABLE", "docs/dec/7-aux./README.md")], (
            f"tessr {' '.join(argv)}: exit {result.code}, found {found}")


@CREATABLE_HERE
def test_ac187_check_refuses_a_bound_entry_that_is_not_portable_until_it_moves(world):
    repo = numbered(world, "{n}/{title}.md", {"docs/dec/7/note.md": "# DEC-7 — Note\n\n## Con\n\nThe console.\n"})
    world.git(repo, "mv", "docs/dec/7/note.md", "docs/dec/7/nul.md")
    world.commit_all(repo, "rename to a device name")
    refused = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    found = [(error["code"], error["location"]) for error in refused.json()["errors"]]
    assert refused.code == 1 and ("E-FORM-PORTABLE", "docs/dec/7/nul.md") in found, f"exit {refused.code}: {found}"
    world.git(repo, "mv", "docs/dec/7/nul.md", "docs/dec/7/null.md")
    world.commit_all(repo, "rename to a portable name")
    passed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert passed.code == 0, f"exit {passed.code}: {passed.out}"
    resolved = world.tessr(repo, "resolve", "DEC-7", "--tree", "HEAD", "--json").json()
    assert resolved["path"] == "docs/dec/7/null.md" and resolved["state"] in ("bound", "followed"), resolved


def test_ac187_a_heading_keeps_its_slug_address(world):
    repo = numbered(world, "{PREFIX}-{n}.md", {"docs/dec/DEC-1.md": "# DEC-1 — Devices\n\n## Con\n\nThe console.\n"})
    result = world.tessr(repo, "resolve", "DEC-1.con", "--json")
    assert result.code == 0 and result.json()["address"] == "DEC-1.con", f"exit {result.code}: {result.out}"
