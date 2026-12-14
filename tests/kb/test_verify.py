"""AC-327's verify clauses, AC-570's and AC-580's for `tessr kb verify`, and AC-583's trust clauses as `--trust` runs
them (ADR-30.2.8): `tessr kb verify <file>`, run in a process of its own in a folder that is no repository, prints the
file's SHA-256, equal to `sha256sum`'s, and its content identity; `--expect` refuses another digest `E-KB-EXPECT`
naming both; the file is refused as the one reader refuses it; with `--trust`, its signature beside it is verified
under that trust file and its publisher printed, or it is refused `E-KB-SIGNATURE`, `E-KB-TRUST` or `E-KB-STALE`."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.kb import manifest_with, public, raw_zip
from support.world import REPO, run_bounded, write_lf
from tessr.kb.container import MEMBERS


def verify(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "tessr", "kb", "verify", *argv], cwd=cwd, capture_output=True,
                          env={**os.environ, "PYTHONPATH": str(REPO / "src")}, timeout=120)


@pytest.fixture
def written(exporter, tmp_path):
    run = exporter.run(public("remove"), "public", out="public.kb.zip")
    assert run.code == 0, run.err
    return run


def refused(done: subprocess.CompletedProcess, code: str) -> str:
    assert done.returncode == 1 and done.stdout == b"", (done.returncode, done.stdout[:300], done.stderr)
    stderr = done.stderr.decode()
    assert stderr.startswith(f"tessr: error[{code}]: "), stderr
    return stderr


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="no sha256sum on this machine")
def test_ac327_verify_prints_the_files_sha256_equal_to_sha256sum_and_its_content_identity(written, tmp_path):
    done = verify(tmp_path, str(written.file))
    assert done.returncode == 0 and done.stderr == b"", done.stderr
    # Read on standard input: of a path holding a backslash, as Windows writes one, GNU sha256sum prints the digest
    # behind an escaping `\`.
    summed = run_bounded(["sha256sum"], input=written.file.read_bytes(), capture_output=True).stdout.split()[0].decode()
    identity = hashlib.sha256(written.members()["manifest.json"]).hexdigest()
    out = done.stdout.decode()
    assert f"  sha256     {summed}\n" in out and f"  identity   {identity}\n" in out, out
    assert "publisher" not in out, out
    as_json = json.loads(verify(tmp_path, str(written.file), "--json").stdout)
    stamp = written.manifest()["stamp"]
    assert as_json == {"file": str(written.file), "sha256": summed, "identity": identity, "format": 3,
                       "requires": written.manifest()["requires"], "commit": stamp["commit"],
                       "committed": stamp["committed"], "view": stamp["view"], "publisher": None}


def test_ac327_expect_the_files_digest_exits_0_and_any_other_exits_1_naming_both(written, tmp_path):
    digest = hashlib.sha256(written.file.read_bytes()).hexdigest()
    assert verify(tmp_path, str(written.file), "--expect", digest).returncode == 0
    other = "0" * 64
    stderr = refused(verify(tmp_path, str(written.file), "--expect", other), "E-KB-EXPECT")
    assert other in stderr and digest in stderr, stderr
    as_json = verify(tmp_path, str(written.file), "--expect", other, "--json")
    error = json.loads(as_json.stdout)["error"]
    assert (error["expected"], error["found"]) == (other, digest), error


def made(tmp_path: Path, data: bytes) -> str:
    target = tmp_path / "made.kb.zip"
    target.write_bytes(data)
    return str(target)


def test_ac327_one_byte_of_text_md_changed_exits_1_e_kb_member_naming_text_md(written, tmp_path):
    members = written.members()
    text = bytearray(members["text.md"])
    text[-2] ^= 0x01
    stderr = refused(verify(tmp_path, made(tmp_path, raw_zip(list({**members, "text.md": bytes(text)}.items())))),
                     "E-KB-MEMBER")
    assert "the member text.md's SHA-256 differs from the manifest's" in stderr, stderr


@pytest.mark.parametrize("number", [2, 4])
def test_ac327_a_format_of_2_or_4_is_refused_naming_both_numbers(written, tmp_path, number):
    stderr = refused(verify(tmp_path, made(tmp_path, raw_zip(list(manifest_with(written.members(), format=number)
                                                                  .items())))), "E-KB-FORMAT")
    assert "expected format 3" in stderr and f"found format {number}" in stderr, stderr


def test_ac570_requires_future_feature_other_json_first_and_an_unknown_key(written, tmp_path):
    members = written.members()
    manifest = json.loads(members["manifest.json"])
    future = manifest_with(members, requires=[*manifest["requires"], "future-feature"])
    stderr = refused(verify(tmp_path, made(tmp_path, raw_zip(list(future.items())))), "E-KB-REQUIRES")
    assert "found future-feature" in stderr, stderr
    other = raw_zip([("other.json", b"{}\n"), *[(n, d) for n, d in members.items() if n != "manifest.json"]])
    assert "found other.json" in refused(verify(tmp_path, made(tmp_path, other)), "E-KB-FORMAT")
    stamped = manifest_with(members, stamp={**manifest["stamp"], "x": "y"})
    assert verify(tmp_path, made(tmp_path, raw_zip(list(stamped.items())))).returncode == 0


@pytest.mark.parametrize(("build", "said"), [
    (lambda m: b"\x00" * 16 + raw_zip(list(m.items())), "16 bytes before the first member"),
    (lambda m: raw_zip([*m.items(), ("extra.txt", b"more\n")]), "extra.txt"),
    (lambda m: raw_zip([*m.items(), ("text.md", m["text.md"])]), "two members named text.md"),
    (lambda m: raw_zip(list(m.items()), comment=b"note"), "an archive comment of 4 bytes"),
], ids=["16-bytes-before", "extra-txt", "two-text-md", "comment"])
def test_ac580_verify_refuses_a_container_that_is_not_exactly_its_members(written, tmp_path, build, said):
    assert said in refused(verify(tmp_path, made(tmp_path, build(written.members()))), "E-KB-MEMBER")


def test_ac580_the_load_bound_on_the_command_and_in_the_trust_file_refuses_a_member_declared_larger(written,
                                                                                                    tmp_path):
    big = next(name for name in MEMBERS if len(written.members()[name]) > 1000)
    stderr = refused(verify(tmp_path, str(written.file), "--max-load-bytes", "1000"), "E-KB-MEMBER")
    assert f"the member {big} declares more bytes than the load bound" in stderr and "at most 1000 bytes" in stderr
    trust = tmp_path / "trust.toml"
    write_lf(trust, 'schema = 1\nmax_load_bytes = 1000\n[files."public.kb.zip"]\ntrusted = true\n')
    stderr = refused(verify(tmp_path, str(written.file), "--trust", str(trust)), "E-KB-MEMBER")
    assert "at most 1000 bytes" in stderr, stderr
    assert "E-CLI-USAGE" in refused(verify(tmp_path, str(written.file), "--max-load-bytes", "0"), "E-CLI-USAGE")


def keyed(folder: Path, name: str) -> tuple[Path, str]:
    path = folder / name
    run_bounded(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(path)], check=True,
                   capture_output=True)
    return path, (folder / f"{name}.pub").read_text("ascii").strip()


def signed_beside(file: Path, key: Path) -> Path:
    """The file's `.manifest.json`, which the export wrote beside it, signed as the publisher signs it."""
    manifest = file.with_name(file.name[:-len(".zip")] + ".manifest.json")
    assert manifest.read_bytes() == json.dumps(json.loads(manifest.read_bytes()), sort_keys=True,
                                               separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
    run_bounded(["ssh-keygen", "-Y", "sign", "-n", "tessera-kb", "-f", str(key), str(manifest)], check=True,
                   capture_output=True)
    return Path(f"{manifest}.sig")


def test_ac583_trust_names_the_publisher_whose_pinned_key_verifies_the_signature_beside_the_file(written, tmp_path):
    keys = tmp_path / "keys"
    keys.mkdir()
    app, app_line = keyed(keys, "app-key")
    _, lib_line = keyed(keys, "lib-key")
    sig = signed_beside(written.file, app)
    assert sig.name == "public.kb.manifest.json.sig"
    trust = tmp_path / "trust.toml"
    write_lf(trust, f'schema = 1\n[teams.lib]\nkey = "{lib_line}"\n[teams.app]\nkey = "{app_line}"\n')
    done = verify(tmp_path, str(written.file), "--trust", str(trust))
    assert done.returncode == 0, done.stderr
    assert "  publisher  app\n" in done.stdout.decode(), done.stdout
    assert json.loads(verify(tmp_path, str(written.file), "--trust", str(trust), "--json").stdout)["publisher"] == "app"
    write_lf(trust, f'schema = 1\n[teams.lib]\nkey = "{lib_line}"\n')
    assert "no key the trust file pins verifies" in refused(verify(tmp_path, str(written.file), "--trust",
                                                                   str(trust)), "E-KB-SIGNATURE")
    write_lf(trust, f'schema = 1\n[teams.app]\nkey = "{app_line}"\nscopes = ["other"]\n')
    assert "its scopes leave out" in refused(verify(tmp_path, str(written.file), "--trust", str(trust)),
                                             "E-KB-SIGNATURE")
    sig.unlink()
    write_lf(trust, f'schema = 1\n[teams.app]\nkey = "{app_line}"\n')
    assert "carries no signature" in refused(verify(tmp_path, str(written.file), "--trust", str(trust)),
                                             "E-KB-SIGNATURE")
    write_lf(trust, f'schema = 1\n[teams.app]\nkey = "{app_line}"\n[files."public.kb.zip"]\ntrusted = true\n')
    assert "  publisher  trusted\n" in verify(tmp_path, str(written.file), "--trust", str(trust)).stdout.decode()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "trust.toml").write_bytes(trust.read_bytes())
    refused(verify(tmp_path, str(written.file), "--trust", str(elsewhere / "trust.toml")), "E-KB-SIGNATURE")


def test_ac583_a_trust_file_with_an_undeclared_key_or_an_rsa_line_refuses_e_kb_trust_naming_the_line(written,
                                                                                                     tmp_path):
    trust = tmp_path / "trust.toml"
    write_lf(trust, 'schema = 1\n\n[teams.app]\nkey = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQ app"\n')
    stderr = refused(verify(tmp_path, str(written.file), "--trust", str(trust)), "E-KB-TRUST")
    assert stderr.startswith(f"tessr: error[E-KB-TRUST]: {trust}:4: teams.app.key"), stderr


def test_ac580_not_before_after_the_files_commit_date_refuses_e_kb_stale_naming_both_dates(written, tmp_path):
    committed = written.manifest()["stamp"]["committed"]
    trust = tmp_path / "trust.toml"
    write_lf(trust, 'schema = 1\nnot_before = "2999-01-01"\n[files."public.kb.zip"]\ntrusted = true\n')
    stderr = refused(verify(tmp_path, str(written.file), "--trust", str(trust)), "E-KB-STALE")
    assert "2999-01-01" in stderr and committed in stderr, stderr
    write_lf(trust, f'schema = 1\nnot_before = "{committed[:10]}"\n[files."public.kb.zip"]\ntrusted = true\n')
    assert verify(tmp_path, str(written.file), "--trust", str(trust)).returncode == 0
