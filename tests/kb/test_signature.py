"""AC-583's last clause, the signature's half (ADR-30.2.7, ADR-38.2.2): Tessera verifies a part's SSH signature with
the standard library alone, and accepts exactly what `ssh-keygen -Y verify -n tessera-kb` accepts: over RFC 8032's
Ed25519 test vectors (section 7.1, `tests/fixtures/kb/rfc8032-7.1.txt`, copied from the RFC's text) and each vector
with one bit of its signature changed, and over signatures `ssh-keygen -Y sign` makes with a key generated in the
test's own temporary folder.

`ssh-keygen` is required: a desk without it fails these tests rather than skipping them, since the agreement with
OpenSSH is the clause."""

from __future__ import annotations

import base64
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from support.world import REPO, write_lf
from tessr.kb import signature as ed
from tessr.kb.signature import ed25519_verifies, fingerprint, public_key, verifies

VECTORS = REPO / "tests/fixtures/kb/rfc8032-7.1.txt"
HEX = re.compile(r"[0-9a-f]+")
LENGTH = re.compile(r"MESSAGE \(length (\d+) bytes?\):")


def vectors() -> list[tuple[str, bytes, bytes, bytes]]:
    """Each test of RFC 8032 section 7.1: its name, public key, message and signature, read from the RFC's text,
    page breaks skipped, each message's length checked against the length the RFC states."""
    tests = []
    for block in VECTORS.read_text("ascii").split("-----TEST ")[1:]:
        name, *lines = block.split("\n")
        fields: dict[str, str] = {}
        current = None
        stated = None
        for line in (line.strip() for line in lines):
            if line.endswith(":"):
                current = "MESSAGE" if line.startswith("MESSAGE") else line[:-1]
                fields[current] = ""
                if current == "MESSAGE":
                    stated = int(LENGTH.fullmatch(line).group(1))
            elif current is not None and HEX.fullmatch(line):
                fields[current] += line
        message = bytes.fromhex(fields["MESSAGE"])
        assert len(message) == stated, (name, len(message), stated)
        tests.append((name.strip(), bytes.fromhex(fields["PUBLIC KEY"]), message, bytes.fromhex(fields["SIGNATURE"])))
    return tests


VECTOR_LIST = vectors()


def test_the_fixture_holds_rfc_8032s_five_ed25519_tests():
    assert [name for name, *_ in VECTOR_LIST] == ["1", "2", "3", "1024", "SHA(abc)"], VECTOR_LIST
    assert len(VECTOR_LIST[3][2]) == 1023


@pytest.mark.parametrize(("name", "key", "message", "signature"), VECTOR_LIST, ids=[v[0] for v in VECTOR_LIST])
def test_ac583_each_rfc_8032_vector_verifies(name, key, message, signature):
    assert ed25519_verifies(key, message, signature), name


@pytest.mark.parametrize("bit", range(512))
def test_ac583_each_vector_with_one_bit_of_its_signature_flipped_is_refused(bit):
    for name, key, message, signature in VECTOR_LIST:
        flipped = bytearray(signature)
        flipped[bit // 8] ^= 1 << bit % 8
        assert not ed25519_verifies(key, message, bytes(flipped)), (name, bit)


def test_a_vector_is_refused_under_another_message_or_another_key():
    _, key, message, signature = VECTOR_LIST[1]
    assert not ed25519_verifies(key, message + b"\x00", signature)
    assert not ed25519_verifies(VECTOR_LIST[2][1], message, signature)


def test_a_non_canonical_s_is_refused_though_it_verifies_modulo_l():
    """S + L verifies the same equation as S; RFC 8032 section 5.1.7 refuses S >= L, as OpenSSH does."""
    order = 2 ** 252 + 27742317777372353535851937790883648493
    for name, key, message, signature in VECTOR_LIST:
        s = int.from_bytes(signature[32:], "little") + order
        assert s < 2 ** 256, name
        assert not ed25519_verifies(key, message, signature[:32] + s.to_bytes(32, "little")), name


def test_a_key_or_an_r_that_encodes_no_point_is_refused():
    _, key, message, signature = VECTOR_LIST[0]
    past_p = (2 ** 255 - 19 + 1).to_bytes(32, "little")
    no_point = (2).to_bytes(32, "little")
    for bad in (past_p, no_point, key[:31]):
        assert not ed25519_verifies(bad, message, signature), bad.hex()
        assert not ed25519_verifies(key, message, bad + signature[32:]), bad.hex()


def test_a_key_encoded_with_y_past_p_is_refused_though_it_names_a_point_modulo_p():
    """The identity point, y = 1, written y = P + 1. Under the identity key [S]B - [k]A is [S]B whatever k is, so R =
    [7]B and S = 7 verify under the canonical bytes, and the bytes y = P + 1 are refused for their encoding alone."""
    message = b"tessera"
    for encoded, accepted in (((2 ** 255 - 19) + 1).to_bytes(32, "little"), False), ((1).to_bytes(32, "little"), True):
        r = ed._encoded(ed._times(7, ed.BASE))
        signature = r + (7).to_bytes(32, "little")
        assert ed25519_verifies(encoded, message, signature) is accepted, encoded.hex()


def keygen() -> str:
    found = shutil.which("ssh-keygen")
    assert found is not None, "ssh-keygen is not on PATH: these tests prove agreement with it, and do not skip"
    return found


def made_key(folder: Path, name: str) -> tuple[Path, str]:
    """An Ed25519 key generated in the test's own folder, no passphrase: its private file and its public line."""
    path = folder / name
    subprocess.run([keygen(), "-q", "-t", "ed25519", "-N", "", "-C", f"{name}-ci", "-f", str(path)], check=True,
                   capture_output=True)
    return path, (folder / f"{name}.pub").read_text("ascii")


def signed(key: Path, message: Path, namespace: str = "tessera-kb", hash_name: str | None = None) -> bytes:
    argv = [keygen(), "-Y", "sign", "-n", namespace, "-f", str(key)] + (["-O", f"hashalg={hash_name}"] if hash_name
                                                                       else []) + [str(message)]
    Path(f"{message}.sig").unlink(missing_ok=True)
    done = subprocess.run(argv, capture_output=True)
    assert done.returncode == 0, done.stderr
    return Path(f"{message}.sig").read_bytes()


def openssh_verifies(folder: Path, line: str, message: bytes, armored: bytes) -> bool:
    """`ssh-keygen -Y verify -n tessera-kb` of `armored` over `message`, the signer `ci` allowed with `line`."""
    allowed = folder / "allowed_signers"
    write_lf(allowed, f"ci {line}")
    signature = folder / "checked.sig"
    signature.write_bytes(armored)
    done = subprocess.run([keygen(), "-Y", "verify", "-f", str(allowed), "-I", "ci", "-n", "tessera-kb", "-s",
                           str(signature)], input=message, capture_output=True)
    return done.returncode == 0


@pytest.fixture
def made(tmp_path):
    key, line = made_key(tmp_path, "app-key")
    other, other_line = made_key(tmp_path, "lib-key")
    message = tmp_path / "public.kb.manifest.json"
    message.write_bytes(b'{"format":3,"members":[]}\n')
    return tmp_path, key, line, other, other_line, message


def test_ac583_ssh_keygen_and_tessera_agree_on_a_signature_and_on_each_refusal(made):
    folder, key, line, other, other_line, message = made
    data = message.read_bytes()
    good = signed(key, message)
    sha256_signed = signed(key, message, hash_name="sha256")
    wrong_namespace = signed(key, message, namespace="tessera-other")
    by_other = signed(other, message)
    pinned = public_key(line)
    cases = [
        ("good", pinned, line, data, good, True),
        ("good, sha256", pinned, line, data, sha256_signed, True),
        ("another namespace", pinned, line, data, wrong_namespace, False),
        ("another message", pinned, line, data + b" ", good, False),
        ("another key pinned", public_key(other_line), other_line, data, good, False),
        ("signed by another key", pinned, line, data, by_other, False),
    ]
    for name, key_bytes, key_line, checked, armored, accepted in cases:
        assert openssh_verifies(folder, key_line, checked, armored) is accepted, (name, "ssh-keygen")
        assert verifies(key_bytes, checked, armored) is accepted, (name, "tessera")


def test_ac583_each_bit_of_a_real_signature_flipped_is_refused_by_both(made):
    folder, key, line, _, _, message = made
    data = message.read_bytes()
    armored = signed(key, message)
    lines = armored.decode("ascii").strip().split("\n")
    blob = base64.b64decode("".join(lines[1:-1]))
    pinned = public_key(line)
    for at in (len(blob) - 64, len(blob) - 33, len(blob) - 32, len(blob) - 1):
        flipped = bytearray(blob)
        flipped[at] ^= 1
        encoded = base64.b64encode(bytes(flipped)).decode("ascii")
        rearmored = "\n".join([lines[0], *[encoded[i:i + 70] for i in range(0, len(encoded), 70)], lines[-1]])
        assert not verifies(pinned, data, rearmored.encode("ascii") + b"\n"), at
        assert not openssh_verifies(folder, line, data, rearmored.encode("ascii") + b"\n"), at


def test_ac583_a_signature_carrying_another_key_than_the_pinned_one_is_refused_by_both(made):
    """The signed blob does not hold the key: a signature by the pinned key whose SSHSIG names another key is refused,
    as ssh-keygen, which reads the key it carries, refuses it."""
    folder, key, line, _, other_line, message = made
    data = message.read_bytes()
    lines = signed(key, message).decode("ascii").strip().split("\n")
    blob = base64.b64decode("".join(lines[1:-1]))
    swapped = blob.replace(public_key(line), public_key(other_line), 1)
    assert swapped != blob
    encoded = base64.b64encode(swapped).decode("ascii")
    armored = "\n".join([lines[0], *[encoded[i:i + 70] for i in range(0, len(encoded), 70)], lines[-1]]) + "\n"
    assert not verifies(public_key(line), data, armored.encode("ascii"))
    assert not openssh_verifies(folder, line, data, armored.encode("ascii"))
    assert not openssh_verifies(folder, other_line, data, armored.encode("ascii"))


def test_malformed_armor_is_refused_never_raised(made):
    _, key, line, _, _, message = made
    pinned = public_key(line)
    good = signed(key, message)
    for bad in (b"", b"not armored", good.replace(b"SIGNATURE-----\n", b"SIGNATURE-----\n!!", 1), good[:60],
                "é".encode()):
        assert verifies(pinned, message.read_bytes(), bad) is False, bad[:40]


def test_public_key_reads_an_ed25519_line_and_refuses_any_other(made):
    folder, _, line, _, _, _ = made
    assert len(public_key(line)) == 32
    printed = subprocess.run([keygen(), "-l", "-E", "sha256", "-f", str(folder / "app-key.pub")], check=True,
                             capture_output=True, encoding="utf-8").stdout.split()[1]
    assert fingerprint(public_key(line)) == printed
    rsa = folder / "rsa"
    subprocess.run([keygen(), "-q", "-t", "rsa", "-b", "2048", "-N", "", "-f", str(rsa)], check=True,
                   capture_output=True)
    kind, blob, *_ = line.split()
    for bad, said in [((folder / "rsa.pub").read_text("utf-8"), "a key of type ssh-rsa, not ssh-ed25519"),
                      (f"ssh-ed25519 {(folder / 'rsa.pub').read_text("utf-8").split()[1]}", "a key of type ssh-rsa"),
                      ("ssh-ed25519", "no OpenSSH public key line"), ("ssh-ed25519 ***", "no base64"),
                      (f"ssh-ed25519 {base64.b64encode(base64.b64decode(blob)[:-1]).decode()}", "the bytes end early"),
                      (f"ssh-ed25519 {base64.b64encode(base64.b64decode(blob) + b'x').decode()}", "not 32 bytes")]:
        with pytest.raises(ValueError, match=re.escape(said)):
            public_key(bad)
