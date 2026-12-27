"""The merge's criteria on AC-571's merge fixture (support/kbmerge.py), each merge run as `tessr kb merge` in a process
of its own over a knowledge folder that holds no git and no clone (ADR-38, the contract amended by #215):

- AC-571: every part's members and signature kept byte for byte, `ssh-keygen` verifying each part inside the merged
  file; one content identity whatever the order, folder, locale, hash seed or grouping of the inputs; the refusals of a
  part no pinned key verifies, of two parts of one scope or of one identity, of a scope a Citation writes naming
  another part than its target, of a rename naming no part and a `home` naming none; an `--out` inside the folder and
  no folder inside a clone; the rename keyed by the scope a part holds in a merged file; a trusted merged file;
- AC-572: each verified foreign Citation bound by identity and commit, `verified`, `verified-identical` or
  `foreign-changed` by the cited digest (`kb.cited.cited_digest`), a successor renamed since its mint and a successor
  whose state the Ledger ended included, a Citation of a retired Entry whose file the cited tip no longer holds bound
  as in its clone (AC-576, step 1), and a disagreement at one commit refused;
- AC-573: a namesake, a part left out, a withheld node, a cut node and two parts of one identity bind nothing;
- AC-575 and AC-580: a merged file whose part member changed, and a container that is not exactly its members, are
  refused by `tessr kb verify` and by the merge, which then writes nothing.

What a merged file answers through the engine (AC-574, AC-578 and the serving clauses of the others) is proved in
tests/engine/test_kbservice_merged.py."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pytest

from support.kb import raw_zip
from support.kbimport import cli, key, manifest_of
from support.kbmerge import LIB_URL, MergeFixture, merge_fixture
from support.kbrepos import LIB, foreign
from support.strangers import HOSTILE, ORDER, loose
from support.world import run_bounded, write_lf
from tessr.kb.archive import canonical, zipped
from tessr.kb.cited import cited_digest
from tessr.kb.merge import ACROSS, FOREIGN, INSIDE

PARTS = ("manifest.json", "README.md", "nodes.jsonl", "citations.jsonl", "text.md")
SIG = "manifest.json.sig"
SCOPE = "scoped"
"""The view fixture's scope, which its remote's name gives it."""


@pytest.fixture(scope="module")
def fx(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("merge")
    made = merge_fixture(root)
    try:
        yield made
    finally:
        made.box.stop()


@dataclass(frozen=True)
class Run:
    """One `tessr kb merge`: its process, and the file it was told to write."""

    done: subprocess.CompletedProcess
    out: Path

    @property
    def members(self) -> dict[str, bytes]:
        with zipfile.ZipFile(io.BytesIO(self.out.read_bytes())) as archive:
            return {info.filename: archive.read(info) for info in archive.infolist()}

    @property
    def names(self) -> list[str]:
        with zipfile.ZipFile(io.BytesIO(self.out.read_bytes())) as archive:
            return [info.filename for info in archive.infolist()]

    @property
    def merge(self) -> dict[str, Any]:
        return json.loads(self.members["merge.json"])["merge"]

    @property
    def bindings(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.members["bindings.jsonl"].splitlines()]

    def ok(self) -> "Run":
        assert self.done.returncode == 0 and self.done.stderr == "", (
            f"tessr kb merge: exit {self.done.returncode}\nstdout:\n{self.done.stdout}\nstderr:\n{self.done.stderr}")
        return self

    def refused(self, code: str) -> str:
        """The refusal's first line, after its code; the merge wrote no file."""
        assert self.done.returncode == 1 and self.done.stdout == "", (
            f"expected {code}, got exit {self.done.returncode}\nstdout:\n{self.done.stdout}\nstderr:\n{self.done.stderr}")
        assert self.done.stderr.startswith(f"tessr: error[{code}]: "), self.done.stderr
        assert not self.out.exists(), f"a refused merge wrote {self.out}"
        return self.done.stderr.split("\n")[0]


def merge(fx: MergeFixture, where: Path, names: tuple[str, ...], trust: str | None = None, *extra: str,
          env: dict[str, str] | None = None) -> Run:
    """`tessr kb merge <folder> --out <where>/merged.kb.zip [extra]` over a folder `where/kb` holding the files `names`
    with their signatures and `trust`, else the fixture's trust file."""
    folder = fx.folder(where / "kb", names, trust)
    out = where / "merged.kb.zip"
    return Run(cli(fx.box, where, "kb", "merge", str(folder), "--out", str(out), *extra, env=env), out)


def parts_of(file: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(file) as archive:
        return {info.filename: archive.read(info) for info in archive.infolist()}


def signature_of(file: Path) -> bytes:
    return manifest_of(file).with_name(manifest_of(file).name + ".sig").read_bytes()


def rewritten(fx: MergeFixture, name: str, new: str, member: str, edit: Callable[[bytes], bytes],
              signer: str) -> Path:
    """A copy of the fixture's file `name`, its `member` edited by `edit` and its manifest rewritten to match, saved as
    `new` and signed by `signer`'s key, as a publisher who edits a file and signs it again would."""
    members = parts_of(fx.files[name])
    members[member] = edit(members[member])
    manifest = json.loads(members["manifest.json"])
    for item in manifest["members"]:
        item["bytes"], item["sha256"] = len(members[item["name"]]), hashlib.sha256(members[item["name"]]).hexdigest()
    members["manifest.json"] = canonical(manifest)
    file = fx.out / f"{new}.kb.zip"
    file.write_bytes(zipped(members))
    manifest_of(file).write_bytes(members["manifest.json"])
    fx.keys[signer].sign(manifest_of(file))
    fx.files[new] = file
    return file


def line_edit(address_key: str, address: str, change: Callable[[dict[str, Any]], None]) -> Callable[[bytes], bytes]:
    """An edit of the JSON lines whose `address_key` is `address`, each changed by `change`, written canonically."""
    def edit(data: bytes) -> bytes:
        out = []
        for raw in data.splitlines():
            line = json.loads(raw)
            if line.get(address_key) == address:
                change(line)
            out.append(canonical(line))
        return b"".join(out)
    return edit


# -- AC-571 ------------------------------------------------------------------------------------------------------


def test_ac571_a_merge_keeps_every_part_member_and_its_signature_byte_for_byte_and_ssh_keygen_verifies_each(fx,
                                                                                                         tmp_path):
    run = merge(fx, tmp_path, ("app", "lib")).ok()
    expected = ["merge.json", "README.md", "bindings.jsonl"]
    for scope in ("lib", SCOPE):
        expected += [f"parts/{scope}/{member}" for member in (*PARTS, SIG)]
    assert run.names == expected, f"the merged file's members, in order:\n{run.names}\nexpected:\n{expected}"
    for scope, name in (("lib", "lib"), (SCOPE, "app")):
        held = parts_of(fx.files[name])
        for member in PARTS:
            assert run.members[f"parts/{scope}/{member}"] == held[member], f"parts/{scope}/{member} differs from " \
                                                                         f"{name}.kb.zip's {member}"
        assert run.members[f"parts/{scope}/{SIG}"] == signature_of(fx.files[name]), f"{scope}'s signature changed"
        allowed = tmp_path / f"{scope}.allowed"
        write_lf(allowed, f"{name}@kb {fx.keys['lib' if name == 'lib' else 'app'].line}\n")
        signature = tmp_path / f"{scope}.sig"
        signature.write_bytes(run.members[f"parts/{scope}/{SIG}"])
        done = run_bounded(["ssh-keygen", "-Y", "verify", "-f", str(allowed), "-I", f"{name}@kb", "-n", "tessera-kb",
                            "-s", str(signature)], input=run.members[f"parts/{scope}/manifest.json"],
                           capture_output=True)
        assert done.returncode == 0, f"ssh-keygen -Y verify of parts/{scope}/manifest.json: {done.stderr!r}"


def test_ac571_the_merged_file_is_a_function_of_its_parts_whatever_their_order_folder_locale_or_hash_seed(fx,
                                                                                                        tmp_path):
    first = merge(fx, tmp_path / "one", ("app", "lib")).ok()
    second = merge(fx, tmp_path / "two", ("lib", "app"), None,
                   env={"LANG": "fr_FR.UTF-8", "LC_ALL": "C", "PYTHONHASHSEED": "12345", "TZ": "Pacific/Kiritimati"}
                   ).ok()
    assert first.out.read_bytes() == second.out.read_bytes(), "two merges of the same parts wrote two files"
    parts = first.merge["parts"]
    for item, name in zip(parts, ("lib", "app")):
        stamp = json.loads(parts_of(fx.files[name])["manifest.json"])["stamp"]
        assert item == {"scope": item["scope"], "exported_as": stamp["scope"],
                        "identity": hashlib.sha256(parts_of(fx.files[name])["manifest.json"]).hexdigest(),
                        "key": item["key"], "commit": stamp["commit"], "committed": stamp["committed"],
                        "repository": stamp["identity"]["repository"], "fingerprint": stamp["identity"]["fingerprint"],
                        "view": stamp["view"]["name"], "withholds": stamp["view"]["withholds"]}, item
    printed = run_bounded(["ssh-keygen", "-l", "-f", str(fx.keys["lib"].private) + ".pub"], capture_output=True,
                          encoding="utf-8").stdout.split()[1]
    assert parts[0]["key"] == printed, (parts[0]["key"], printed)
    verified = cli(fx.box, tmp_path, "kb", "verify", str(first.out), "--json")
    record = json.loads(verified.stdout)
    assert record["sha256"] == hashlib.sha256(first.out.read_bytes()).hexdigest() and \
        record["identity"] == hashlib.sha256(first.members["merge.json"]).hexdigest(), verified


@pytest.mark.parametrize("how", ["no signature", "a key no team pins", "lib-later's signature", "namespace other",
                                 "an RSA key"])
def test_ac571_a_part_no_pinned_key_verifies_is_refused_naming_it_and_no_file_is_written(fx, tmp_path, how):
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    signature = folder / "lib.kb.manifest.json.sig"
    manifest = tmp_path / "lib.kb.manifest.json"
    manifest.write_bytes(parts_of(fx.files["lib"])["manifest.json"])
    if how == "no signature":
        signature.unlink()
    elif how == "lib-later's signature":
        shutil.copy(manifest_of(fx.files["lib-later"]).with_name("lib-later.kb.manifest.json.sig"), signature)
    else:
        if how == "an RSA key":
            private = tmp_path / "rsa"
            run_bounded(["ssh-keygen", "-q", "-t", "rsa", "-b", "2048", "-N", "", "-f", str(private)],
                        capture_output=True)
        else:
            private = key(tmp_path / "keys", "stranger").private if how == "a key no team pins" \
                else fx.keys["lib"].private
        namespace = "other" if how == "namespace other" else "tessera-kb"
        done = run_bounded(["ssh-keygen", "-Y", "sign", "-f", str(private), "-n", namespace, str(manifest)],
                           capture_output=True)
        assert done.returncode == 0, done.stderr
        shutil.copy(manifest.with_name(manifest.name + ".sig"), signature)
    out = tmp_path / "merged.kb.zip"
    first = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).refused("E-KB-SIGNATURE")
    assert first.startswith("tessr: error[E-KB-SIGNATURE]: lib.kb.zip: "), first


def test_ac571_two_parts_of_one_scope_and_identity_are_refused_until_renamed_and_both_kept_on_purpose(fx, tmp_path):
    line = merge(fx, tmp_path / "one", ("app", "lib", "lib-later")).refused("E-KB-MERGE")
    assert line.startswith("tessr: error[E-KB-MERGE]: lib-later.kb.zip, lib.kb.zip: two parts hold the scope lib, "
                           "and are of one identity"), line
    renamed = fx.trust('[files."lib-later.kb.zip"]\nscope = "later"\n')
    line = merge(fx, tmp_path / "two", ("app", "lib", "lib-later"), renamed).refused("E-KB-MERGE")
    assert "two parts are of one identity, the repository " + LIB_URL in line, line
    one_side = fx.trust('[files."lib-later.kb.zip"]\nscope = "later"\nsame_repository = true\n')
    line = merge(fx, tmp_path / "one-side", ("app", "lib", "lib-later"), one_side).refused("E-KB-MERGE")
    assert "two parts are of one identity" in line, line
    kept = fx.trust('[files."lib-later.kb.zip"]\nscope = "later"\nsame_repository = true\n'
                    '[files."lib.kb.zip"]\nsame_repository = true\n')
    merge(fx, tmp_path / "three", ("app", "lib", "lib-later"), kept).ok()


def test_ac571_a_namesake_the_citations_scope_names_is_refused_until_renamed_and_then_binds_nothing(fx, tmp_path):
    line = merge(fx, tmp_path / "one", ("app", "twin")).refused("E-KB-MERGE")
    twin = json.loads(parts_of(fx.files["twin"])["manifest.json"])["stamp"]["identity"]["fingerprint"]
    wanted = json.loads(parts_of(fx.files["app"])["manifest.json"])["stamp"]["scopes"][LIB]["identity"]
    assert f"the citation {foreign(LIB, 'DEC-1')} in ADR-1 writes the scope lib, which names the part of twin.kb.zip"\
        in line and f"expected the part of fingerprint {wanted}" in fx_stderr(fx, tmp_path / "one") \
        and twin in fx_stderr(fx, tmp_path / "one"), line
    run = merge(fx, tmp_path / "two", ("app", "twin"), fx.trust('[files."twin.kb.zip"]\nscope = "twin"\n')).ok()
    assert run.bindings and all((line["verdict"], line["reason"], line["target"], line["target_commit"])
                                == ("unverified", "no-part", None, None) for line in run.bindings), run.bindings
    url = fx.trust('[files."twin-url.kb.zip"]\nscope = "twin"\n')
    line = merge(fx, tmp_path / "three", ("lib", "twin-url"), url).refused("E-KB-MERGE")
    assert f"two parts are of one identity, the repository {LIB_URL}" in line, line


def fx_stderr(fx: MergeFixture, where: Path) -> str:
    """The whole refusal of the merge run again over `where/kb`: its expected and found as the diagnostic prints them."""
    return cli(fx.box, where, "kb", "merge", str(where / "kb"), "--out", str(where / "again.kb.zip")).stderr


@pytest.mark.parametrize(("extra", "code", "said"), [
    ('home = "nowhere"', "E-KB-MERGE", "the trust file's home names no part's scope"),
    ('[files."lib.kb.zip".parts.lib]\nscope = "other"', "E-KB-MERGE",
     "the trust file renames parts of a file that holds one repository's part"),
    ('[teams.empty]', "E-KB-TRUST", "teams.empty: the team pins no key"),
    ('colour = "blue"', "E-KB-TRUST", "colour: the trust file's schema declares no such key"),
    ('[files."lib.kb.zip"]\nscope = "No Scope"', "E-KB-TRUST", 'files.lib.kb.zip.scope: the rename is no scope'),
])
def test_ac571_a_trust_file_that_names_no_part_or_is_no_schema_refuses_the_merge(fx, tmp_path, extra, code, said):
    trust = fx.trust(extra) if not extra.startswith("[") else fx.trust() + extra + "\n"
    line = merge(fx, tmp_path, ("app", "lib"), trust).refused(code)
    assert said in line, line


def test_ac571_merging_three_parts_in_any_grouping_gives_one_content_identity_and_no_inner_home(fx, tmp_path):
    def inner(where: Path, names: tuple[str, ...], home: str | None = None) -> Path:
        run = merge(fx, where, names, fx.trust(f'home = "{home}"' if home else "")).ok()
        moved = where.parent / f"{where.name}.kb.zip"
        shutil.move(run.out, moved)
        return moved

    def outer(where: Path, file: Path, name: str) -> bytes:
        folder = fx.folder(where / "kb", (name,))
        shutil.copy(file, folder / file.name)
        out = where / "merged.kb.zip"
        Run(cli(fx.box, where, "kb", "merge", str(folder), "--out", str(out)), out).ok()
        return parts_of(out)["merge.json"]

    whole = merge(fx, tmp_path / "all", ("app", "lib", "team")).ok().members["merge.json"]
    grouped = [outer(tmp_path / "a2", inner(tmp_path / "a1", ("app", "lib"), "lib"), "team"),
               outer(tmp_path / "b2", inner(tmp_path / "b1", ("lib", "team")), "app"),
               outer(tmp_path / "c2", inner(tmp_path / "c1", ("app", "team")), "lib")]
    assert [hashlib.sha256(data).hexdigest() for data in grouped] == [hashlib.sha256(whole).hexdigest()] * 3, \
        "a grouping of the merges changed the content identity"
    assert json.loads(whole)["merge"]["home"] is None


def test_ac571_amended_an_out_inside_the_folder_is_refused_naming_both_paths(fx, tmp_path):
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    done = cli(fx.box, folder, "kb", "merge", str(folder))
    assert done.returncode == 1 and done.stderr.startswith("tessr: error[E-CLI-USAGE]: merged.kb.zip: the merged file "
                                                           "would be written inside the knowledge folder"), done.stderr
    assert folder.as_posix() in done.stderr and not (folder / "merged.kb.zip").exists(), done.stderr


def test_ac571_amended_no_folder_inside_a_clone_is_refused_e_kb_in_clone_and_tessr_kb_dir_is_read_outside(fx,
                                                                                                         tmp_path):
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    clone = fx.box.root / "scoped"
    done = cli(fx.box, clone, "kb", "merge", "--out", str(tmp_path / "x.kb.zip"), env={"TESSR_KB_DIR": str(folder)})
    assert done.returncode == 1 and done.stderr.startswith("tessr: error[E-KB-IN-CLONE]: "), done.stderr
    assert "next: name the knowledge folder: tessr kb merge <folder>" in done.stderr, done.stderr
    outside = tmp_path / "outside"
    outside.mkdir()
    out = tmp_path / "found.kb.zip"
    Run(cli(fx.box, outside, "kb", "merge", "--out", str(out), env={"TESSR_KB_DIR": str(folder)}), out).ok()


def inner_lib(fx: MergeFixture, where: Path) -> Path:
    """`lib` and `lib-later`, the second renamed `later`, both kept as one repository, merged into `inner.kb.zip`."""
    trust = fx.trust('[files."lib-later.kb.zip"]\nscope = "later"\nsame_repository = true\n'
                     '[files."lib.kb.zip"]\nsame_repository = true\n')
    run = merge(fx, where, ("lib", "lib-later"), trust).ok()
    moved = where / "inner.kb.zip"
    shutil.move(run.out, moved)
    return moved


def test_ac571_amended_a_merged_files_part_is_renamed_by_the_scope_it_holds_there(fx, tmp_path):
    inner = inner_lib(fx, tmp_path / "inner")
    folder = fx.folder(tmp_path / "kb", ("app",))
    shutil.copy(inner, folder / inner.name)
    out = tmp_path / "merged.kb.zip"
    line = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).refused("E-KB-MERGE")
    assert "two parts hold the scope lib, and are of one identity" in line, line
    write_lf(folder / "trust.toml", fx.trust(
        '[files."inner.kb.zip".parts.later]\nscope = "later"\nsame_repository = true\n'
        '[files."inner.kb.zip".parts.lib]\nsame_repository = true\n'))
    run = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).ok()
    assert [part["scope"] for part in run.merge["parts"]] == ["later", "lib", SCOPE], run.merge["parts"]
    write_lf(folder / "trust.toml", fx.trust('[files."inner.kb.zip".parts.lib-later]\nscope = "x"\n'))
    out.unlink()
    line = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).refused("E-KB-MERGE")
    assert "the trust file renames a part the merged file does not hold" in line, line


@pytest.mark.parametrize("text", [HOSTILE[0], HOSTILE[3], ORDER], ids=["words", "expansion", "order"])
def test_ac571_amended_no_word_of_the_scope_that_a_merged_files_record_gives_a_part_is_a_word_of_a_next(fx, tmp_path, text):
    # refs: AC-571, ADR-26.2.24.14
    """The record is whatever its maker wrote: a scope there is a text with no `/`, and its parts are kept in that order."""
    with zipfile.ZipFile(inner_lib(fx, tmp_path / "inner")) as held:
        members = {name: held.read(name) for name in held.namelist()}
    record = json.loads(members.pop("merge.json"))
    named = {part["scope"]: f"{text} {at}" for at, part in enumerate(record["merge"]["parts"])}

    def renamed(name: str) -> str:
        top, _, rest = name.partition("/")
        scope, _, member = rest.partition("/")
        return f"{top}/{named[scope]}/{member}" if top == "parts" else name

    for part in record["merge"]["parts"]:
        part["scope"] = named[part["scope"]]
    for item in record["members"]:
        item["name"] = renamed(item["name"])
    folder = fx.folder(tmp_path / "kb", ("app",))
    (folder / "inner.kb.zip").write_bytes(zipped({"merge.json": canonical(record), **{renamed(name): data for name, data in members.items()}}))
    out = tmp_path / "merged.kb.zip"
    run = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out)
    run.refused("E-KB-MERGE")
    step = run.done.stderr.partition("next: ")[2].rstrip("\n")
    assert step.startswith("rename one in the trust file: ") and not loose(step), run.done.stderr


def test_ac571_amended_a_trusted_merged_file_reads_every_part_unsigned_keeping_each_signature_member(fx, tmp_path):
    inner = inner_lib(fx, tmp_path / "inner")
    folder = tmp_path / "kb"
    folder.mkdir()
    shutil.copy(inner, folder / inner.name)
    write_lf(folder / "trust.toml",
        'schema = 1\n[files."inner.kb.zip"]\ntrusted = true\n[files."inner.kb.zip".parts.later]\nscope = "later"\n'
        'same_repository = true\n[files."inner.kb.zip".parts.lib]\nsame_repository = true\n')
    out = tmp_path / "merged.kb.zip"
    run = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).ok()
    held = parts_of(inner)
    assert [part["key"] for part in run.merge["parts"]] == [None, None], run.merge["parts"]
    for scope in ("later", "lib"):
        assert run.members[f"parts/{scope}/{SIG}"] == held[f"parts/{scope}/{SIG}"], scope
    trusted = json.loads(cli(fx.box, tmp_path, "kb", "verify", str(folder / inner.name), "--json", "--trust",
                             str(folder / "trust.toml")).stdout)
    bare = json.loads(cli(fx.box, tmp_path, "kb", "verify", str(folder / inner.name), "--json").stdout)
    assert sorted(trusted) == ["file", "format", "home", "identity", "merger_version", "parts", "sha256"], trusted
    assert [sorted(part) for part in trusted["parts"]] == [sorted(["scope", "exported_as", "identity", "commit",
                                                                   "committed", "view", "withholds",
                                                                   "publisher"])] * 2, trusted
    assert [part["publisher"] for part in trusted["parts"]] == ["trusted", "trusted"], trusted
    assert [part["publisher"] for part in bare["parts"]] == [None, None], bare
    assert [(part["scope"], part["exported_as"]) for part in bare["parts"]] == [("later", "lib"), ("lib", "lib")]
    write_lf(folder / "trust.toml", fx.trust(
        '[files."inner.kb.zip"]\ntrusted = true\n[files."inner.kb.zip".parts.later]\nscope = "later"\n'
        'same_repository = true\n[files."inner.kb.zip".parts.lib]\nsame_repository = true\n'))
    out.unlink()
    pinned = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).ok()
    assert [part["key"] for part in pinned.merge["parts"]] == [None, None], \
        f"a trusted merged file's parts were read signed though lib's key is pinned: {pinned.merge['parts']}"


def test_ac571_a_single_file_marked_trusted_merges_unsigned_with_no_key_and_no_signature_member(fx, tmp_path):
    folder = tmp_path / "kb"
    folder.mkdir()
    shutil.copy(fx.files["team"], folder / "team.kb.zip")
    write_lf(folder / "trust.toml", 'schema = 1\n[files."team.kb.zip"]\ntrusted = true\n')
    out = tmp_path / "merged.kb.zip"
    run = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).ok()
    assert run.merge["parts"][0]["key"] is None and f"parts/team/{SIG}" not in run.names, run.names


# -- AC-572 ------------------------------------------------------------------------------------------------------


def lines_by(run: Run) -> list[tuple[str, str, str]]:
    return [(line["root"], line["to"] or "", line["verdict"]) for line in run.bindings]


def test_ac572_each_verified_citation_binds_verified_at_the_cited_commit(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib")).ok()
    lib = fx.commits["lib"]
    assert [(line["root"], line["to"], line["verdict"], line["target"], line["cited_commit"], line["target_commit"],
             line["part"], line["scope"], line["reason"]) for line in run.bindings] == [
        ("ADR-1", "DEC-1", "verified", "lib", lib, lib, SCOPE, LIB, None),
        ("ADR-1", "DEC-2", "verified", "lib", lib, lib, SCOPE, LIB, None),
        ("ADR-2", "DEC-1", "verified", "lib", lib, lib, SCOPE, LIB, None)], run.bindings
    record = json.loads(cli(fx.box, tmp_path, "kb", "merge", str(tmp_path / "kb"), "--out",
                            str(tmp_path / "again.kb.zip"), "--json").stdout)
    assert record["bindings"] == {"verified": 3, "verified-identical": 0, "foreign-changed": 0, "unverified": 0,
                                  "absent": 0} and sorted(record) == ["bindings", "file", "identity", "parts",
                                                                      "sha256"], record


def test_ac572_at_another_commit_an_unchanged_node_binds_identical_and_a_rewritten_one_is_changed(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib-later")).ok()
    later, lib = fx.commits["lib-later"], fx.commits["lib"]
    assert [(line["to"], line["verdict"], line["target"], line["cited_commit"], line["target_commit"])
            for line in run.bindings] == [("DEC-1", "verified-identical", "lib", lib, later),
                                          (None, "foreign-changed", None, lib, later),
                                          ("DEC-1", "verified-identical", "lib", lib, later)], run.bindings


def test_ac572_a_node_retired_since_with_its_text_unchanged_is_changed(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib-retired")).ok()
    assert [(line["root"], line["verdict"]) for line in run.bindings if line["within"] != [145, 155]] == [
        ("ADR-1", "foreign-changed"), ("ADR-2", "foreign-changed")], run.bindings


def test_ac572_the_digest_decides_and_two_files_disagreeing_about_one_commit_refuse(fx, tmp_path):
    def changed(line: dict[str, Any]) -> None:
        if line["to"] == "DEC-1" and line["root"] == "ADR-2":
            line["cited"] = "0" * 64
    rewritten(fx, "app", "app-recited", "citations.jsonl", line_edit("scope", LIB, changed), "app")
    run = merge(fx, tmp_path / "later", ("app-recited", "lib-later")).ok()
    assert [(line["root"], line["to"], line["verdict"]) for line in run.bindings] == [
        ("ADR-1", "DEC-1", "verified-identical"), ("ADR-1", None, "foreign-changed"),
        ("ADR-2", None, "foreign-changed")], run.bindings
    line = merge(fx, tmp_path / "exact", ("app-recited", "lib")).refused("E-KB-MERGE")
    assert line.startswith("tessr: error[E-KB-MERGE]: app-recited.kb.zip, lib.kb.zip: app-recited.kb.zip and "
                           f"lib.kb.zip disagree about the commit {fx.commits['lib']}"), line


def test_ac572_cited_is_the_digest_of_the_node_a_brief_of_it_gives_in_its_repository(fx):
    lib = fx.box.root / "lib-clone"
    brief = json.loads(fx.box.tessr(lib, "brief", "DEC-2", "--tree", fx.commits["lib"], "--json").stdout)
    cited = [json.loads(line)["cited"] for line in parts_of(fx.files["app"])["citations.jsonl"].splitlines()
             if json.loads(line).get("to") == "DEC-2"]
    node = brief["node"]
    held = {"names": [], "state": "active", "superseded_by": None, "text": node["text"]}
    digest = hashlib.sha256(json.dumps(held, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                            .encode("utf-8")).hexdigest()
    assert cited == [digest] == [cited_digest([], node)], (cited, digest, node)


def test_ac572_a_successor_renamed_since_its_mint_leaves_the_cited_node_identical(fx, tmp_path):
    exact = merge(fx, tmp_path / "exact", ("app-chain", "lib")).ok()
    later = merge(fx, tmp_path / "later", ("app-chain", "lib-later")).ok()
    chain = [line for line in exact.bindings if line["to"] == "DEC-3"]
    assert [line["verdict"] for line in chain] == ["verified"], exact.bindings
    assert [line["verdict"] for line in later.bindings if line["within"] == chain[0]["within"]] == \
        ["verified-identical"], later.bindings
    titles = {name: json.loads(next(line for line in parts_of(fx.files[name])["nodes.jsonl"].splitlines()
                                    if json.loads(line)["address"] == "DEC-3"))["superseded_by"][0]["title"]
              for name in ("lib", "lib-later")}
    assert titles == {"lib": "New rule", "lib-later": "Newer rule"}, f"the successor was not renamed: {titles}"


def test_ac572_a_citation_of_a_retired_entry_whose_document_the_cited_tip_no_longer_holds_binds_as_in_its_clone(
        fx, tmp_path):
    """AC-572, as AC-576's step 1 asks it: `lib`'s `DEC-5` is retired and its file removed at the tip `app-gone`
    fetched, and `lib-gone` is exported there under `history = true`, so its line holds the text read from history.
    The Citation binds in the merge as the citing clone judges it: `verified`, its target `DEC-5` in `lib`."""
    cited = [json.loads(line) for line in parts_of(fx.files["app-gone"])["citations.jsonl"].splitlines()
             if json.loads(line).get("to") == "DEC-5"]
    assert [(line["scope"], line["verdict"]) for line in cited] == [(LIB, "verified")], (
        f"the citing clone's export does not judge {foreign(LIB, 'DEC-5')} verified: {cited}")
    gone = next(json.loads(line) for line in parts_of(fx.files["lib-gone"])["nodes.jsonl"].splitlines()
                if json.loads(line)["address"] == "DEC-5")
    assert gone["state"] == "retired" and gone.get("text_from") is not None, (
        f"lib-gone's DEC-5 is not the retired line whose text history gave: {gone}")
    run = merge(fx, tmp_path, ("app-gone", "lib-gone"))
    assert run.done.returncode == 0, (
        f"tessr kb merge of app-gone and lib-gone: exit {run.done.returncode}\n{run.done.stderr}")
    lines = [(line["to"], line["verdict"], line["target"], line["cited_commit"], line["target_commit"])
             for line in run.bindings if line["within"] == cited[0]["within"] and line["root"] == cited[0]["root"]]
    gone_commit = fx.commits["lib-gone"]
    assert lines == [("DEC-5", "verified", LIB, gone_commit, gone_commit)], run.bindings


@pytest.mark.parametrize(("state", "verdict"), [("followed", "verified-identical"), ("relinked", "verified-identical"),
                                                ("retired", "foreign-changed"), ("released", "foreign-changed")])
def test_ac572_a_successors_state_the_ledger_ends_changes_the_digest_and_where_its_file_is_found_does_not(
        fx, tmp_path, state, verdict):
    def hop(line: dict[str, Any]) -> None:
        line["superseded_by"] = [{**line["superseded_by"][0], "state": state}]
    rewritten(fx, "lib-later", f"lib-hop-{state}", "nodes.jsonl", line_edit("address", "DEC-3", hop), "lib")
    run = merge(fx, tmp_path, ("app-chain", f"lib-hop-{state}")).ok()
    chain = [line for line in run.bindings if line["root"] == "ADR-2" and line["within"][0] > 90]
    assert [line["verdict"] for line in chain] == [verdict], run.bindings


# -- AC-573 ------------------------------------------------------------------------------------------------------


def test_ac573_a_part_left_out_binds_nothing(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "team")).ok()
    assert [(line["verdict"], line["reason"]) for line in run.bindings] == [("unverified", "no-part")] * 3


def test_ac573_a_node_the_target_withholds_is_absent(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib-withheld")).ok()
    assert lines_by(run) == [("ADR-1", "", "absent"), ("ADR-1", "DEC-2", "verified"), ("ADR-2", "", "absent")]
    assert all(line["target_commit"] == fx.commits["lib"] and line["target"] is None
               for line in run.bindings if line["verdict"] == "absent"), run.bindings


def test_ac573_a_node_the_target_cut_is_not_comparable_never_changed(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib-cut")).ok()
    dec_1 = [(line["verdict"], line["reason"]) for line in run.bindings if line["within"] != [145, 155]]
    assert dec_1 == [("unverified", "not-comparable")] * 2, run.bindings


def test_ac573_two_parts_of_one_identity_bind_neither_unless_one_alone_is_at_the_cited_commit(fx, tmp_path):
    apart = ('[files."lib-later.kb.zip"]\nscope = "later"\nsame_repository = true\n'
             '[files."lib-other.kb.zip"]\nscope = "other"\nsame_repository = true\n')
    run = merge(fx, tmp_path / "two", ("app", "lib-later", "lib-other"), fx.trust(apart)).ok()
    assert [(line["verdict"], line["reason"]) for line in run.bindings] == [("unverified", "ambiguous")] * 3
    three = fx.trust(apart + '[files."lib.kb.zip"]\nsame_repository = true\n')
    run = merge(fx, tmp_path / "three", ("app", "lib", "lib-later", "lib-other"), three).ok()
    assert [(line["verdict"], line["target"]) for line in run.bindings] == [("verified", "lib")] * 3


def test_a_scope_whose_repository_had_no_fingerprint_at_the_export_is_refused_naming_the_fingerprint_to_create(fx,
                                                                                                            tmp_path):
    """The citing part was exported before the cited repository had a fingerprint: its stamp names none for the scope,
    so its citations have no target. The refusal says so, and its `next:` names the fix, the fingerprint created and
    fetched and the citing part exported again, never a rename, which would leave the citations bound to nothing."""
    def unfingerprinted(data: bytes) -> bytes:
        manifest = json.loads(data)
        manifest["stamp"]["scopes"][LIB]["identity"] = None
        return canonical(manifest)
    rewritten(fx, "app", "app-unfingerprinted", "manifest.json", unfingerprinted, "app")
    line = merge(fx, tmp_path, ("app-unfingerprinted", "lib")).refused("E-KB-MERGE")
    stderr = fx_stderr(fx, tmp_path)
    assert f"the citation {foreign(LIB, 'DEC-1')} in ADR-1 writes the scope lib, whose repository had no fingerprint " \
           "when app-unfingerprinted.kb.zip was exported" in line, stderr
    assert "expected the part of fingerprint None" not in stderr and "rename" not in stderr, stderr
    view = json.loads(parts_of(fx.files["app"])["manifest.json"])["stamp"]["view"]["name"]
    assert "next: create the fingerprint in the repository of lib.kb.zip: tessr system identity; then, in the " \
           "repository of app-unfingerprinted.kb.zip, fetch it: tessr system fetch; then export that part again: " \
           f"tessr kb export {view} --policy <its policy file>\n" in stderr, stderr


def test_a_trust_file_key_written_as_a_stem_refuses_the_merge_and_one_naming_no_file_changes_nothing(fx, tmp_path):
    """KBG-2.1: `[files."<file>.kb.zip"]` is the file's full name. Its stem is refused `E-KB-TRUST` at its line, naming
    the file; a full name the folder does not hold changes no byte of the merged file."""
    stem = fx.trust('[files."lib"]\ntrusted = true\n')
    run = merge(fx, tmp_path / "stem", ("app", "lib"), stem)
    line = run.refused("E-KB-TRUST")
    trust = (tmp_path / "stem" / "kb" / "trust.toml").as_posix()
    assert line.startswith(f"tessr: error[E-KB-TRUST]: {trust}:2: files.lib: a file "
                           "is named by its full name, which ends .kb.zip"), line
    assert 'next: write [files."lib.kb.zip"] in its place' in run.done.stderr, run.done.stderr
    plain = merge(fx, tmp_path / "plain", ("app", "lib")).ok()
    gone = merge(fx, tmp_path / "gone", ("app", "lib"), fx.trust('[files."gone.kb.zip"]\ntrusted = true\n')).ok()
    assert gone.out.read_bytes() == plain.out.read_bytes()


def test_contract_215_point_8_a_refused_line_binds_nothing_and_its_scope_still_names_its_target(fx, tmp_path):
    run = merge(fx, tmp_path / "lib", ("app-broken", "lib")).ok()
    refused = [json.loads(line) for line in parts_of(fx.files["app-broken"])["citations.jsonl"].splitlines()
               if json.loads(line).get("verdict") == "refused"]
    assert [line["span"] for line in refused] == [foreign(LIB, "DEC-99")], refused
    assert len(run.bindings) == 3 and all(line["verdict"] == "verified" for line in run.bindings), run.bindings
    line = merge(fx, tmp_path / "twin", ("app-broken", "twin")).refused("E-KB-MERGE")
    assert "writes the scope lib, which names the part of twin.kb.zip" in line, line

    def unverified(line: dict[str, Any]) -> None:
        if line["verdict"] == "verified":
            line["verdict"], line["cited"] = "unverified", None
    rewritten(fx, "app-broken", "app-unjudged", "citations.jsonl", line_edit("scope", LIB, unverified), "app")
    run = merge(fx, tmp_path / "unjudged", ("app-unjudged", "lib")).ok()
    assert run.bindings == [], run.bindings
    line = merge(fx, tmp_path / "unjudged-twin", ("app-unjudged", "twin")).refused("E-KB-MERGE")
    assert "writes the scope lib, which names the part of twin.kb.zip" in line, line


# -- AC-575, AC-580 ----------------------------------------------------------------------------------------------


def test_ac575_a_part_member_changed_inside_a_merged_file_is_refused_by_verify_and_by_a_merge(fx, tmp_path):
    run = merge(fx, tmp_path / "made", ("app", "lib")).ok()
    members = run.members
    members["parts/lib/text.md"] = members["parts/lib/text.md"].replace(b"Shared", b"Sharee", 1)
    broken = tmp_path / "broken.kb.zip"
    broken.write_bytes(zipped(members))
    done = cli(fx.box, tmp_path, "kb", "verify", str(broken))
    assert done.returncode == 1 and done.stderr.startswith(
        f"tessr: error[E-KB-MEMBER]: {broken}: the member parts/lib/text.md's SHA-256 differs from merge.json's"), \
        done.stderr
    folder = fx.folder(tmp_path / "kb", ("team",))
    shutil.copy(broken, folder / broken.name)
    out = tmp_path / "merged.kb.zip"
    line = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).refused("E-KB-MEMBER")
    assert line.startswith("tessr: error[E-KB-MEMBER]: broken.kb.zip: the member parts/lib/text.md"), line


@pytest.mark.parametrize(("build", "said"), [
    (lambda m, last: b"\0" * 16 + raw_zip(list(m.items())), "bytes stand before the zip's first member"),
    (lambda m, last: raw_zip([*m.items(), ("extra.txt", b"more\n")]), "the file's members are not "),
    (lambda m, last: raw_zip([*m.items(), (last, m[last])]), "the zip holds two members of one name"),
    (lambda m, last: raw_zip(list(m.items()), comment=b"hello"), "the zip carries an archive comment"),
], ids=["16-bytes-before", "a-sixth-member", "a-member-twice", "an-archive-comment"])
@pytest.mark.parametrize("form", ["single", "merged"])
def test_ac580_a_container_that_is_not_exactly_its_members_refuses_the_merge(fx, tmp_path, build, said, form):
    """AC-580's containers, built by hand from one repository's file and from a merged file, each its last member
    doubled for the case of two members of one name."""
    folder = fx.folder(tmp_path / "kb", ("app", "lib") if form == "single" else ("app",))
    if form == "merged":
        members = merge(fx, tmp_path / "made", ("lib", "team")).ok().members
        target = folder / "inner.kb.zip"
    else:
        members = parts_of(fx.files["lib"])
        target = folder / "lib.kb.zip"
    target.write_bytes(build(members, list(members)[-1]))
    out = tmp_path / "merged.kb.zip"
    line = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(out)), out).refused("E-KB-MEMBER")
    assert line.startswith(f"tessr: error[E-KB-MEMBER]: {target.name}: {said}"), line


def test_ac580_a_part_older_than_not_before_refuses_the_merge_naming_it(fx, tmp_path):
    line = merge(fx, tmp_path, ("app", "lib"), fx.trust('not_before = "2027-01-01"')).refused("E-KB-STALE")
    assert line.startswith("tessr: error[E-KB-STALE]: app.kb.zip: "), line


# -- ADR-38.2.7, ADR-30.2.3: the merged file read with no tool -------------------------------------------------------


def test_ac579_the_merged_readme_lists_each_part_and_each_binding_and_text_prints_it_then_each_part(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib-later")).ok()
    readme = run.members["README.md"].decode("utf-8")
    later, lib = fx.commits["lib-later"], fx.commits["lib"]
    assert f"| lib | lib-clone | {later} |" in readme and f"| {SCOPE} | {SCOPE} |" in readme, readme
    assert f"| {SCOPE} | ADR-1 | {foreign(LIB, 'DEC-2')} | foreign-changed | {lib} | {later} |" in readme, readme
    assert ACROSS in readme and FOREIGN in readme and INSIDE in readme, readme
    done = cli(fx.box, tmp_path, "kb", "text", str(run.out))
    members = run.members
    expected = members["README.md"] + b"".join(members[f"parts/{scope}/README.md"] + members[f"parts/{scope}/text.md"]
                                               for scope in ("lib", SCOPE))
    assert done.returncode == 0 and done.stdout.encode("utf-8") == expected, done.stderr


def test_the_merged_readme_names_the_home_scope_when_the_trust_file_sets_one(fx, tmp_path):
    run = merge(fx, tmp_path, ("app", "lib"), fx.trust('home = "lib"')).ok()
    assert "This file names a home scope, `lib`" in run.members["README.md"].decode("utf-8")
    assert run.merge["home"] == "lib"


def test_the_engines_import_serves_a_merged_file_as_its_parts_beside_the_file_next_to_it(fx, tmp_path):
    """A merge of merged files is the merge of their parts (ADR-38.2.1): the engine's import, which runs this merge,
    serves the merged file's two parts beside the third file's, and its content identity is the one `tessr kb merge`
    prints of the same folder."""
    from tessr.engine.kbservice import KnowledgeService

    run = merge(fx, tmp_path / "made", ("app", "lib")).ok()
    folder = fx.folder(tmp_path / "kb", ("team",))
    shutil.copy(run.out, folder / "merged.kb.zip")
    service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path / "cache"), "HOME": str(tmp_path / "cache")})
    service.load()
    served = service.knowledge_base()
    assert served["refused"] == [], served
    assert [part["scope"] for part in served["parts"]] == ["lib", SCOPE, "team"], served
    again = Run(cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(tmp_path / "again.kb.zip"), "--json"),
                tmp_path / "again.kb.zip").ok()
    assert served["identity"] == json.loads(again.done.stdout)["identity"], served


def test_ac572_a_sections_digest_reads_its_bytes_inside_its_roots_text_and_a_global_nodes_its_names():
    """The target side of the cited digest, `merge.Lines`, on a part built by hand: a section's served text is its
    `within` slice of its root's text in `text.md`, its state its own and its successor its root's; a node of a
    Global registry adds its names, any other none."""
    from tessr.kb.container import Piece
    from tessr.kb.merge import Lines

    text = b"<!-- head -->\n# DEC-1 \xe2\x80\x94 Rule\n\n## 1. Scope\n\nThe section.\n"
    start = text.index(b"# DEC-1")
    root_text = text[start:]
    within = [root_text.index(b"## 1."), len(root_text)]
    successor = [{"address": "DEC-2", "title": "New", "state": "bound"}]
    lines = [{"address": "DEC-1", "parent": None, "registry": "dec", "state": "retired", "whole": True,
              "text_at": start, "text_bytes": len(root_text), "superseded_by": successor},
             {"address": "DEC-1.1", "parent": "DEC-1", "registry": "dec", "state": "active", "whole": True,
              "within": within},
             {"address": "NAME-1", "parent": None, "registry": "names", "state": "active", "whole": True,
              "text_at": None, "names": ["Ledger", "Book"]}]
    manifest = {"registries": [{"registry": "dec"}, {"registry": "names", "global": True}]}
    piece = Piece(None, manifest, b"", {"nodes.jsonl": b"".join(canonical(line) for line in lines),
                                        "text.md": text}, "0" * 64, None)
    read = Lines(piece)
    section = root_text[within[0]:within[1]].decode("utf-8")
    assert read.digest("DEC-1.1") == cited_digest([], {"state": "active", "text": section,
                                                       "superseded_by": successor}), section
    assert read.digest("DEC-1") == cited_digest([], {"state": "retired", "text": root_text.decode("utf-8"),
                                                     "superseded_by": successor})
    assert read.digest("NAME-1") == cited_digest(["Ledger", "Book"], {"state": "active", "text": ""})


def test_adr38_2_3_at_the_cited_commit_the_commit_binds_a_node_not_whole_with_no_digest_compared(fx, tmp_path):
    """At the exact commit a node the target's view cut still binds `verified`: the commit names its tree, and the
    digest, compared only for a whole node, has nothing to compare."""
    def cut(line: dict[str, Any]) -> None:
        line["whole"] = False
    rewritten(fx, "lib", "lib-cut-exact", "nodes.jsonl", line_edit("address", "DEC-1", cut), "lib")
    run = merge(fx, tmp_path, ("app", "lib-cut-exact")).ok()
    assert [(line["to"], line["verdict"], line["target_commit"]) for line in run.bindings] == [
        ("DEC-1", "verified", fx.commits["lib"]), ("DEC-2", "verified", fx.commits["lib"]),
        ("DEC-1", "verified", fx.commits["lib"])], run.bindings
