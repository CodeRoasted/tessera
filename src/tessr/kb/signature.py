"""The signature of a knowledge base file's part (ADR-30.2.7, ADR-38.2.2): an SSH signature of the namespace
`tessera-kb` over the bytes of its `manifest.json`, made by `ssh-keygen -Y sign` with an Ed25519 key, verified against
the key a trust file pins as `ssh-keygen -Y verify` verifies it. Standard library alone: the OpenSSH public key line,
the SSHSIG format (OpenSSH's PROTOCOL.sshsig), and Ed25519 as RFC 8032 states it.

Ed25519 is verified as OpenSSH's own code verifies it: S below the group order L, the key and R decoded as canonical
points, and the encoding of [S]B - [k]A equal to R's bytes. Nothing here signs, and nothing here holds a secret."""

from __future__ import annotations

import base64
import binascii
import hashlib

NAMESPACE = b"tessera-kb"
KEY_TYPE = b"ssh-ed25519"
MAGIC = b"SSHSIG"
VERSION = 1
HASHES = {b"sha256": hashlib.sha256, b"sha512": hashlib.sha512}
BEGIN = "-----BEGIN SSH SIGNATURE-----"
END = "-----END SSH SIGNATURE-----"

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT_MINUS_ONE = pow(2, (P - 1) // 4, P)
Point = tuple[int, int, int, int]
"""A point in extended coordinates (X, Y, Z, T), x = X/Z, y = Y/Z, x·y = T/Z."""


def _add(one: Point, two: Point) -> Point:
    x1, y1, z1, t1 = one
    x2, y2, z2, t2 = two
    a = (y1 - x1) * (y2 - x2) % P
    b = (y1 + x1) * (y2 + x2) % P
    c = 2 * t1 * t2 * D % P
    d = 2 * z1 * z2 % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % P, g * h % P, f * g % P, e * h % P


def _times(scalar: int, point: Point) -> Point:
    out: Point = (0, 1, 1, 0)
    while scalar:
        if scalar & 1:
            out = _add(out, point)
        point = _add(point, point)
        scalar >>= 1
    return out


def _encoded(point: Point) -> bytes:
    x, y, z, _ = point
    inverse = pow(z, P - 2, P)
    x, y = x * inverse % P, y * inverse % P
    return (y | (x & 1) << 255).to_bytes(32, "little")


def _decoded(data: bytes) -> Point | None:
    """The point `data` encodes (RFC 8032 section 5.1.3), None for 32 bytes that encode none or encode y past P."""
    if len(data) != 32:
        return None
    number = int.from_bytes(data, "little")
    sign, y = number >> 255, number & (1 << 255) - 1
    if y >= P:
        return None
    square = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if square == 0:
        if sign:
            return None
        return 0, y, 1, 0
    x = pow(square, (P + 3) // 8, P)
    if x * x % P != square:
        x = x * ROOT_MINUS_ONE % P
    if x * x % P != square:
        return None
    if x & 1 != sign:
        x = P - x
    return x, y, 1, x * y % P


def _point(data: bytes) -> Point:
    point = _decoded(data)
    if point is None:
        raise ValueError(f"{data.hex()} encodes no point")
    return point


BASE = _point((4 * pow(5, P - 2, P) % P).to_bytes(32, "little"))
"""The base point B: y = 4/5, x positive (RFC 8032 section 5.1)."""


def ed25519_verifies(key: bytes, message: bytes, signature: bytes) -> bool:
    """Whether `signature` is `key`'s Ed25519 signature of `message` (RFC 8032 section 5.1.7)."""
    if len(key) != 32 or len(signature) != 64:
        return False
    point = _decoded(key)
    if point is None or _decoded(signature[:32]) is None:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= L:
        return False
    k = int.from_bytes(hashlib.sha512(signature[:32] + key + message).digest(), "little") % L
    x, y, z, t = point
    return _encoded(_add(_times(s, BASE), _times(k, (P - x, y, z, P - t)))) == signature[:32]


class _Reader:
    """A cursor over SSH wire bytes: a `string` is a 4-byte big-endian length, then that many bytes."""

    def __init__(self, data: bytes):
        self.data = data
        self.at = 0

    def take(self, count: int) -> bytes:
        if self.at + count > len(self.data):
            raise ValueError("the bytes end early")
        taken = self.data[self.at:self.at + count]
        self.at += count
        return taken

    def string(self) -> bytes:
        return self.take(int.from_bytes(self.take(4), "big"))

    def ended(self) -> bool:
        return self.at == len(self.data)


def _string(data: bytes) -> bytes:
    return len(data).to_bytes(4, "big") + data


def _key_of(blob: bytes) -> bytes:
    """The 32 bytes of an Ed25519 public key's wire blob, ValueError for any other blob."""
    reader = _Reader(blob)
    kind = reader.string()
    if kind != KEY_TYPE:
        raise ValueError(f"a key of type {kind.decode('ascii', 'replace')}, not ssh-ed25519")
    key = reader.string()
    if len(key) != 32 or not reader.ended():
        raise ValueError("an ssh-ed25519 key blob whose key is not 32 bytes")
    return key


def public_key(line: str) -> bytes:
    """The 32 bytes of an OpenSSH Ed25519 public key line, `ssh-ed25519 <base64> [comment]`; ValueError naming why for
    any other line: another key type, a blob that is not the line's type, or no base64."""
    parts = line.split()
    if len(parts) < 2:
        raise ValueError("no OpenSSH public key line: a key type, then its base64 blob")
    if parts[0] != KEY_TYPE.decode():
        raise ValueError(f"a key of type {parts[0]}, not ssh-ed25519")
    try:
        blob = base64.b64decode(parts[1], validate=True)
    except binascii.Error:
        raise ValueError("a key blob that is no base64") from None
    return _key_of(blob)


def fingerprint(key: bytes) -> str:
    """The key's fingerprint as `ssh-keygen -l` prints it: `SHA256:` then the unpadded base64 of the SHA-256 of its
    wire blob."""
    digest = hashlib.sha256(_string(KEY_TYPE) + _string(key)).digest()
    return "SHA256:" + base64.b64encode(digest).decode("ascii").rstrip("=")


def _unarmored(armored: bytes) -> bytes:
    lines = [line.rstrip("\r") for line in armored.decode("ascii").strip().split("\n")]
    if len(lines) < 3 or lines[0] != BEGIN or lines[-1] != END:
        raise ValueError("no armored SSH signature")
    return base64.b64decode("".join(lines[1:-1]), validate=True)


def verifies(key: bytes, message: bytes, armored: bytes) -> bool:
    """Whether `armored`, an armored SSH signature, is a signature of `message` in the namespace `tessera-kb` by
    `key`, the 32 bytes of the pinned Ed25519 key: magic, version 1, the key it carries equal to `key`, the namespace,
    a hash of sha256 or sha512, an ssh-ed25519 signature, and Ed25519 verifying the signed blob. False for anything
    else, malformed bytes included."""
    try:
        reader = _Reader(_unarmored(armored))
        if reader.take(len(MAGIC)) != MAGIC or int.from_bytes(reader.take(4), "big") != VERSION:
            return False
        carried = _key_of(reader.string())
        namespace, reserved, hash_name, signed = reader.string(), reader.string(), reader.string(), reader.string()
        if not reader.ended() or carried != key or namespace != NAMESPACE or hash_name not in HASHES:
            return False
        inner = _Reader(signed)
        if inner.string() != KEY_TYPE:
            return False
        raw = inner.string()
        if not inner.ended():
            return False
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return False
    blob = MAGIC + _string(namespace) + _string(reserved) + _string(hash_name) + \
        _string(HASHES[hash_name](message).digest())
    return ed25519_verifies(key, blob, raw)
