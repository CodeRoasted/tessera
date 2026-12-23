"""AC-44 default naming with no runtime inference, AC-45 `tessr setup detect`, and detect's refusals; AC-191, `init`
writes its configuration with LF and `detect` keeps a file's own line ending."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from support.world import EXAMPLE_REGISTRIES, write_lf

CONFIG = ".tessera/registries.toml"
DEC_LINE = 'path = "docs/dec"'
PADDED_LINE = 'file_name = "{n:04}-{title}.md"'


def local_repo(world, files: dict[str, str], name: str = "repo") -> Path:
    repo = world.repo(name)
    world.write_config(repo, remote="")
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "configuration and documents")
    return repo


def in_preset(files: dict[str, str]) -> dict[str, str]:
    """The fixture's `dec` documents where the shipped presets put their decision records: the presets declare
    the key `adr` at `docs/adr` with the prefix `ADR`, which only `init --preset` reads."""
    return {rel.replace("docs/dec/", "docs/adr/"): text.replace("DEC-", "ADR-") for rel, text in files.items()}


def snapshot(world, repo: Path) -> dict[str, object]:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def dec_rows(payload: dict) -> dict[str, bytes]:
    report = next(item for item in payload["registries"] if item["registry"] == "dec")
    return {row["path"]: json.dumps(row, sort_keys=True).encode("utf-8") for row in report["files"]}


def test_ac44_default_naming_and_no_runtime_inference(world):
    repo = local_repo(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "docs/dec/DEC-2.md": "# DEC-2 — Two\n"})
    assert world.tessr(repo, "setup", "converge").code == 0
    before = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert before.code == 0, before.out
    assert before.json()["diff"] == "", before.json()["diff"]
    write_lf(repo / "docs/dec/notes.md", "notes\n")
    write_lf(repo / "docs/dec/DEC-007.md", "# seven\n")
    after = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert after.code == 0 and after.json()["diff"] == "", after.out
    rows_before, rows_after = dec_rows(before.json()), dec_rows(after.json())
    for path, row in rows_before.items():
        assert rows_after[path] == row, f"{path}: row changed when unrelated files were added\n{row}\n{rows_after[path]}"
    outcomes = {path: json.loads(row)["outcome"] for path, row in rows_after.items() if path not in rows_before}
    assert outcomes == {"docs/dec/notes.md": "not-numbered", "docs/dec/DEC-007.md": "refused"}, outcomes
    minted = world.tessr(repo, "mint", "dec", "Three", "--json").json()
    assert (minted["id"], minted["path"]) == ("DEC-3", "docs/dec/DEC-3.md"), minted


AC45_FILES = {"docs/dec/0001-a.md": "# a\n", "docs/dec/0002-b.md": "# b\n", "docs/dec/0010-c.md": "# c\n"}


def test_ac45_detect_plan_apply(world):
    repo = local_repo(world, AC45_FILES)
    head = world.git(repo, "rev-parse", "HEAD")
    untouched = snapshot(world, repo)
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out
    diff = plan.json()["diff"]
    changed = [line for line in diff.splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    assert changed == [f"+{PADDED_LINE}"], diff
    assert diff.startswith(f"--- a/{CONFIG}\n+++ b/{CONFIG}\n"), diff
    assert snapshot(world, repo) == untouched, "--plan changed the working tree, the index or a ref"
    applied = world.tessr(repo, "setup", "detect", "--json")
    assert applied.code == 0 and applied.json()["diff"] == diff, applied.out
    expected = untouched["files"][CONFIG].decode("utf-8").replace(f"{DEC_LINE}\n", f"{DEC_LINE}\n{PADDED_LINE}\n", 1)
    assert (repo / CONFIG).read_text("utf-8") == expected
    after = snapshot(world, repo)
    assert {path: data for path, data in after["files"].items() if path != CONFIG} == {
        path: data for path, data in untouched["files"].items() if path != CONFIG}
    assert after["refs"] == untouched["refs"] and after["index"] == untouched["index"]
    assert world.git(repo, "rev-parse", "HEAD") == head, "--apply must not commit"
    again = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert again.code == 0 and again.json()["diff"] == "", again.out
    report = next(item for item in again.json()["registries"] if item["registry"] == "dec")
    assert [(row["path"], row["id"]) for row in report["files"]] == [
        ("docs/dec/0001-a.md", "DEC-1"), ("docs/dec/0002-b.md", "DEC-2"), ("docs/dec/0010-c.md", "DEC-10")]


def test_ac45_byte_identical_in_two_clones(world):
    remote = world.seeded_remote(extra=AC45_FILES)
    outputs = []
    for name in ("a/first", "elsewhere/deeper/second"):
        clone = world.clone(remote, name)
        outputs.append((world.tessr(clone, "setup", "detect", "--plan", "--json").out,
                        world.tessr(clone, "setup", "detect", "--plan").out))
    assert outputs[0] == outputs[1], f"detect output differs between clones:\n{outputs[0]}\n{outputs[1]}"
    assert "{n:04}-{title}.md" in outputs[0][1]


def test_ac45_init_drafts_the_same_file_name(world):
    repo = world.repo("fresh")
    for rel, text in in_preset(AC45_FILES).items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    init = world.tessr(repo, "init", "--defaults", "--preset", "decisions", "--json")
    assert init.code == 0, init.out
    declared = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    assert declared["registries"]["adr"]["storage"].get("file_name") == "{n:04}-{title}.md", declared


def test_ac43_init_refuses_a_name_the_drafted_template_refuses_at_its_path(world):
    # refs: AC-43
    """`ADR-012.md` under `{PREFIX}-{n}.md` is `E-FORM-NAME`: the draft that keeps that template names the file, and
    writes nothing."""
    repo = world.repo("padded")
    (repo / "docs/adr").mkdir(parents=True)
    for name in ("ADR-1", "ADR-2", "ADR-012"):
        write_lf(repo / f"docs/adr/{name}.md", f"# {name} — A decision\n")
    init = world.tessr(repo, "init", "--defaults", "--json")
    error = init.error()
    assert (init.code, error["code"], error["location"]) == (1, "E-FORM-NAME", "docs/adr/ADR-012.md"), init.out
    assert not (repo / CONFIG).exists(), "the refused draft wrote its configuration"


def test_detect_refuses_an_undeclared_registry(world):
    repo = local_repo(world, {})
    result = world.tessr(repo, "setup", "detect", "dec", "nope", "--plan", "--json")
    assert result.code == 1, result.out
    error = result.error()
    assert (error["code"], error["location"]) == ("E-MINT-REGISTRY", "nope"), error
    applied = world.tessr(repo, "setup", "detect", "--apply", "--json")
    assert applied.code == 1 and applied.error()["message"] == "--apply is no option of tessr setup detect", \
        f"setup detect writes without --apply, which it refuses (ADR-26.2.9): {applied.out}"


def test_detect_names_registries_and_keeps_others(world):
    repo = local_repo(world, {**AC45_FILES, "docs/wip/7-x.md": "# x\n"})
    only_wip = world.tessr(repo, "setup", "detect", "wip", "--plan", "--json").json()
    assert [item["registry"] for item in only_wip["registries"]] == ["wip"]
    changed = [line for line in only_wip["diff"].splitlines()
               if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    assert changed == ['+file_name = "{n}-{title}.md"'], changed


UNDERSCORE_LINE = 'file_name = "{n:04}_{title}.md"'


def test_ac45_a_declared_template_outside_the_list_is_kept(world):
    repo = world.repo("declared")
    world.write_config(repo, EXAMPLE_REGISTRIES.replace(f"{DEC_LINE}\n", f"{DEC_LINE}\n{UNDERSCORE_LINE}\n", 1),
                       remote="")
    for rel in ("docs/dec/0001_a.md", "docs/dec/0002_b.md"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, "# x\n")
    world.commit_all(repo, "a declared template that is not a challenger")
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0 and plan.json()["diff"] == "", plan.out
    report = next(item for item in plan.json()["registries"] if item["registry"] == "dec")
    assert report["template"] == "{n:04}_{title}.md", report
    write_lf(repo / "docs/dec/0003-c.md", "# c\n")
    again = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert again.code == 0 and again.json()["diff"] == "", (
        "{n:04}-{title}.md numbers 1 file and the incumbent 2: no zero-refusal challenger numbers more\n" + again.out)


def test_a_declared_template_is_kept_when_a_challenger_numbers_as_many_files(world):
    # refs: AC-45
    """No file name begins with a zero, so `{n}-{title}.md` numbers both files too, and no more than the declared one."""
    repo = world.repo("tied")
    world.write_config(repo, EXAMPLE_REGISTRIES.replace(f"{DEC_LINE}\n", f'{DEC_LINE}\nfile_name = "{{n:04}}-{{title}}.md"\n', 1),
                       remote="")
    (repo / "docs/dec").mkdir(parents=True)
    for name in ("1024-a.md", "2048-b.md"):
        write_lf(repo / "docs/dec" / name, "# x\n")
    world.commit_all(repo, "a declared template a challenger ties with")
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0 and plan.json()["diff"] == "", plan.out


def fetched_refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/remotes/", "refs/tessera/fetched/")


def test_ac45_neither_plan_nor_apply_fetches(world):
    remote = world.seeded_remote(extra=AC45_FILES)
    clone = world.clone(remote, "behind")
    assert world.tessr(clone, "setup", "converge").code == 0
    other = world.clone(remote, "ahead")
    assert world.tessr(other, "setup", "converge").code == 0
    assert world.tessr(other, "mint", "dec", "Ahead").code == 0, "the remote's dec ledger moves one commit ahead"
    world.commit_all(other, "the default branch moves one commit ahead")
    world.git(other, "push", "-q", "origin", "main")
    seen = fetched_refs(world, clone)
    ahead = world.remote_refs(remote, "refs/")
    for local, upstream in (("refs/remotes/origin/main", "refs/heads/main"),
                            ("refs/tessera/fetched/origin/dec", "refs/tessera/alloc/dec")):
        held = world.git(clone, "rev-parse", local)
        assert world.git(remote, "rev-parse", f"{upstream}~1") == held != ahead[upstream], \
            f"{upstream} is not one commit ahead of the clone's {local}"
    for flag in (("--plan",), ()):
        run = world.tessr(clone, "setup", "detect", *flag, "--json")
        assert run.code == 0, run.out
        assert fetched_refs(world, clone) == seen, f"detect {flag} fetched:\n{seen}\n---\n{fetched_refs(world, clone)}"


DESIGN_DOC = """# {title}

Intro.

## 4 Forms

- D1. Two forms.

### 4.1 Registry form

- D2. A template, not a regex.

## 5 Adoption

- D3. In place.
"""
AC46_FILES = {
    **{f"docs/dec/{n:04}-decision-{n}.md": f"# Decision {n}\n\n## Context\n\n## Decision\n" for n in range(1, 6)},
    "docs/dec/README.md": "# Decision records\n\n- [DEC-1](0001-decision-1.md)\n",
    **{f"docs/design-notes/{name}.md": DESIGN_DOC.format(title=name.title()) for name in ("adoption", "forms", "ledger")},
}
DESIGN_NOTES_DECLARATION = {"kind": "markdown", "labels": [
    {"on": "heading", "shape": "number", "syntax": "{label} ", "required": True},
    {"on": "item", "shape": "code", "syntax": "{label}. "}]}
DESIGN_NOTES_REPORT = {"kind": "markdown", "labels": [
    {"on": "heading", "shape": "number", "syntax": "{label} ", "at": "start", "scope": "entry", "required": True},
    {"on": "item", "shape": "code", "syntax": "{label}. ", "at": "start", "scope": "entry", "required": False}]}


def test_ac46_detect_proposes_both_forms(world):
    repo = local_repo(world, AC46_FILES)
    untouched = snapshot(world, repo)
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert snapshot(world, repo) == untouched, "--plan wrote"
    reports = {item["registry"]: item for item in plan.json()["registries"]}
    dec, notes = reports["dec"], reports["design-notes"]
    assert (dec["file_name"], dec["exclude"], dec["document"]) == ("{n:04}-{title}.md", ["README.md"], None), dec
    assert notes["document"] == DESIGN_NOTES_REPORT, notes
    assert [(rule["on"], rule["matched"], rule["unmatched"]) for rule in notes["rules"]] == [
        ("heading", 9, 0), ("item", 9, 0)], notes["rules"]
    assert notes["dropped"] == 0, "the default form addresses no node the proposal would not"
    applied = world.tessr(repo, "setup", "detect", "--json")
    assert applied.code == 0 and applied.json()["diff"] == plan.json()["diff"]
    declared = tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))
    assert declared["registries"]["design-notes"]["document"] == DESIGN_NOTES_DECLARATION
    storage = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["dec"]["storage"]
    assert (storage["file_name"], storage["exclude"]) == ("{n:04}-{title}.md", ["README.md"]), storage
    assert world.tessr(repo, "setup", "detect", "--plan", "--json").json()["diff"] == ""
    fresh = world.repo("fresh")
    for rel, text in in_preset(AC46_FILES).items():
        (fresh / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(fresh / rel, text)
    assert world.tessr(fresh, "init", "--defaults", "--preset", "full").code == 0
    drafted = tomllib.loads((fresh / ".tessera/registries.toml").read_text("utf-8"))["registries"]
    assert drafted["design-notes"]["document"] == DESIGN_NOTES_DECLARATION
    drafted_storage = drafted["adr"]["storage"]
    assert drafted_storage == {**storage, "path": "docs/adr"}, drafted_storage


def test_ac46_detect_output_is_byte_identical_in_two_clones(world):
    remote = world.seeded_remote(extra=AC46_FILES)
    outputs = [world.tessr(world.clone(remote, name), "setup", "detect", "--plan", "--json").out
               for name in ("one", "nested/two")]
    assert outputs[0] == outputs[1]


# -- AC-191: the configuration files keep their own line ending --------------------------------------------------

def applied_configuration(world, name: str, ending: str) -> dict[str, bytes]:
    """AC-46's repository with its configuration file committed with `ending`, after `detect --apply`."""
    repo = local_repo(world, AC46_FILES, name=name)
    if ending != "\n":
        path = repo / CONFIG
        path.write_bytes(path.read_bytes().replace(b"\n", ending.encode("ascii")))
        world.commit_all(repo, "configuration with CR LF line ends")
    applied = world.tessr(repo, "setup", "detect", "--json")
    assert applied.code == 0 and applied.json()["written"] is True, applied.out
    return {CONFIG: (repo / CONFIG).read_bytes()}


def test_ac191_detect_writes_in_the_files_own_line_ending(world):
    lf = applied_configuration(world, "lf", "\n")
    crlf = applied_configuration(world, "crlf", "\r\n")
    for label, data in lf.items():
        assert b"\r" not in data, f"{label}: detect wrote a CR into an LF file"
        assert crlf[label] == data.replace(b"\n", b"\r\n"), (
            f"{label}: a CR LF file is not the LF file's bytes with CR LF line ends:\n{crlf[label]!r}\n{data!r}")


def test_ac191_init_writes_its_configuration_with_lf_only(world):
    repo = world.repo("fresh")
    for rel, text in in_preset(AC46_FILES).items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    assert world.tessr(repo, "init", "--defaults", "--preset", "full").code == 0
    data = (repo / CONFIG).read_bytes()
    assert b"\r" not in data and data.endswith(b"\n"), f"{CONFIG}: {data[:200]!r}"
    assert sorted(path.name for path in (repo / ".tessera").iterdir()) == ["registries.toml"], \
        f"init writes one configuration file: {sorted((repo / '.tessera').iterdir())}"


def declare_plan(world, files: dict[str, str], folder: str, prefix: str, name: str) -> dict:
    """`tessr setup declare <folder> --prefix <prefix> --plan --json` in a clone whose default branch holds `files`
    and no configuration."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    planned = world.tessr(world.clone(remote, name), "setup", "declare", folder, "--prefix", prefix, "--plan", "--json")
    assert planned.code == 0, planned.out + planned.err
    return planned.json()


@pytest.mark.parametrize("files, template, ids", [
    pytest.param({"keps/sig-node/24-quotas/README.md": "# KEP-24: Quotas\n", "keps/sig-node/24-quotas/kep.yaml": "x\n",
                  "keps/sig-node/753-sidecar/README.md": "# KEP-753: Sidecar containers\n",
                  "keps/sig-node/1287-resize/README.md": "# KEP-1287: Resize\n"},
                 "{n}-{title}/README.md", ["KEP-1287", "KEP-24", "KEP-753"], id="unpadded"),
    pytest.param({"keps/sig-node/0001-a/README.md": "# A\n", "keps/sig-node/0002-b/README.md": "# B\n",
                  "keps/sig-node/0010-c/README.md": "# C\n"},
                 "{n:04}-{title}/README.md", ["KEP-1", "KEP-2", "KEP-10"], id="padded"),
])
def test_ac45_one_folder_per_entry_is_proposed_its_readme_template(world, files, template, ids):
    """kubernetes/enhancements' layout (UGD-2.1): one folder per Entry, `<n>-<slug>/README.md`, rows in path order. The proposal is the
    folder candidate, which numbers every README.md, and its `exclude` leaves none of them out."""
    payload = declare_plan(world, files, "keps/sig-node", "KEP", "keps-" + template[1:3].strip(":}"))
    diff = payload["diff"]
    assert f'+file_name = "{template}"' in diff.splitlines(), diff
    assert "exclude" not in diff, diff
    report = next(item for item in payload["registries"] if item["registry"] == "sig-node")
    assert [row["id"] for row in report["files"]] == ids, json.dumps(report["files"], indent=1)
