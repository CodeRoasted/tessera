"""AC-580's container clauses and AC-570's reading clauses, the reader's half (ADR-30.2.3): `container.read_any` checks
a knowledge base file whole, before a byte of it is served. A zip that is not exactly its five members in order,
contiguous from byte 0, is refused `E-KB-MEMBER` naming what it found; a member's declared size is held to the load
bound before it is inflated, and inflating stops at the declared size; a member whose size or SHA-256 differs from the
manifest's is refused naming it; a first member other than `manifest.json`, or a format other than 3, `E-KB-FORMAT`;
a feature `requires` names that this build does not know, `E-KB-REQUIRES`; a key no feature covers is read past.

The zips here are written by `support.kb.raw_zip`, a writer of the zip records apart from the exporter's, so a test
states each byte the reader is handed, offsets and sizes that lie included."""

from __future__ import annotations

import hashlib
import json
import zlib

import pytest

from support.kb import canonical, manifest_with, public, raw_zip, unzipped
from tessr.foundation.errors import TesseraError
from tessr.kb import container
from tessr.kb.container import DEFAULT_MAX_LOAD_BYTES, MEMBERS, read_any as read

NAME = "public.kb.zip"


@pytest.fixture
def members(exporter) -> dict[str, bytes]:
    run = exporter.run(public("remove"), "public")
    assert run.code == 0, run.err
    return run.members()


def refusal(data: bytes, **kwargs) -> dict:
    with pytest.raises(TesseraError) as raised:
        read(data, NAME, **kwargs)
    return raised.value.to_json()


def test_the_exporters_file_reads_whole_with_both_identities(exporter):
    run = exporter.run(public("remove"), "public")
    data = run.file.read_bytes()
    held = read(data, NAME)
    assert list(held.members) == list(MEMBERS)
    assert held.members == unzipped(data)
    assert held.sha256 == hashlib.sha256(data).hexdigest()
    assert held.identity == hashlib.sha256(held.members["manifest.json"]).hexdigest() == hashlib.sha256(
        run.file.with_name("out.kb.manifest.json").read_bytes()).hexdigest()
    assert held.manifest_bytes == held.members["manifest.json"] and held.manifest == json.loads(held.manifest_bytes)
    assert DEFAULT_MAX_LOAD_BYTES == 256 * 1024 * 1024


def test_a_hand_written_zip_of_the_same_members_reads_the_same_members(members):
    for stored in (False, True):
        held = read(raw_zip(list(members.items()), stored=stored), NAME)
        assert held.members == members


@pytest.mark.parametrize(("build", "message", "found"), [
    (lambda m: b"\x00" * 16 + raw_zip(list(m.items())), "bytes stand before the zip's first member",
     "16 bytes before the first member"),
    (lambda m: raw_zip([*m.items(), ("extra.txt", b"more\n")]), "the file's members are not a knowledge base "
     "file's, in order", ", ".join(MEMBERS) + ", extra.txt"),
    (lambda m: raw_zip([*m.items(), ("text.md", m["text.md"])]), "the zip holds two members of one name",
     "two members named text.md"),
    (lambda m: raw_zip(list(m.items()), comment=b"hello"), "the zip carries an archive comment, which a knowledge "
     "base file never holds", "an archive comment of 5 bytes"),
    (lambda m: raw_zip(list(m.items()), gaps={1: b"JUNK"}), "the zip's members are not contiguous from byte 0",
     None),
    (lambda m: raw_zip(list(m.items()), before_cd=b"JUNKJUNK"), "bytes stand between the zip's members and its "
     "central directory", "8 bytes after the last member"),
    (lambda m: b"no zip at all", "the file is no zip archive", "no zip end record ending the file"),
    (lambda m: raw_zip([(n, d) for n, d in m.items() if n != "README.md"]), "the file's members are not a "
     "knowledge base file's, in order", None),
], ids=["16-bytes-before", "a-sixth-member", "two-text-md", "an-archive-comment", "a-gap-between-members",
        "bytes-before-the-central-directory", "no-zip", "a-member-missing"])
def test_ac580_a_container_that_is_not_exactly_its_members_is_refused_naming_what_it_found(members, build, message,
                                                                                          found):
    error = refusal(build(members))
    assert error["code"] == "E-KB-MEMBER" and error["location"] == NAME, error
    assert error["message"] == message, error
    if found is not None:
        assert error["found"] == found, error


def test_ac570_a_first_member_other_json_is_refused_e_kb_format_naming_it(members):
    error = refusal(raw_zip([("other.json", b"{}\n"), *[(n, d) for n, d in members.items() if n != "manifest.json"]]))
    assert (error["code"], error["found"]) == ("E-KB-FORMAT", "other.json"), error


@pytest.mark.parametrize("number", [2, 4])
def test_ac327_a_format_other_than_3_is_refused_naming_both_numbers(members, number):
    error = refusal(raw_zip(list(manifest_with(members, format=number).items())))
    assert (error["code"], error["expected"], error["found"]) == ("E-KB-FORMAT", "format 3", f"format {number}"), error


def test_ac570_a_feature_this_build_does_not_know_is_refused_e_kb_requires_naming_it(members):
    manifest = json.loads(members["manifest.json"])
    error = refusal(raw_zip(list(manifest_with(members, requires=[*manifest["requires"], "future-feature"])
                                 .items())))
    assert (error["code"], error["found"]) == ("E-KB-REQUIRES", "future-feature"), error
    missing = manifest_with(members)
    stripped = json.loads(missing["manifest.json"])
    del stripped["requires"]
    error = refusal(raw_zip(list({**missing, "manifest.json": canonical(stripped)}.items())))
    assert (error["code"], error["found"]) == ("E-KB-REQUIRES", "null"), error


def test_ac570_a_key_no_feature_covers_is_read_past(members):
    nodes = members["nodes.jsonl"].splitlines(keepends=True)
    first = json.loads(nodes[0])
    first["x"] = 1
    changed = {**members, "nodes.jsonl": canonical(first) + b"".join(nodes[1:])}
    manifest = json.loads(changed["manifest.json"])
    stamp = {**manifest["stamp"], "x": "y"}
    held = read(raw_zip(list(manifest_with(changed, stamp=stamp).items())), NAME)
    assert held.manifest["stamp"]["x"] == "y" and b'"x":1' in held.members["nodes.jsonl"]


def test_ac327_one_byte_of_text_md_changed_is_refused_naming_text_md(members):
    text = bytearray(members["text.md"])
    text[0] ^= 0x20
    error = refusal(raw_zip(list({**members, "text.md": bytes(text)}.items())))
    assert (error["code"], error["message"]) == ("E-KB-MEMBER", "the member text.md's SHA-256 differs from the "
                                                                "manifest's"), error


def test_ac580_a_member_declared_past_the_bound_is_refused_before_it_is_inflated(members, monkeypatch):
    def no_inflating(*args, **kwargs):
        raise AssertionError("a member was inflated")

    monkeypatch.setattr(container.zlib, "decompressobj", no_inflating)
    error = refusal(raw_zip(list(members.items())), max_load_bytes=1000)
    big = next(name for name in MEMBERS if len(members[name]) > 1000)
    assert error["code"] == "E-KB-MEMBER", error
    assert error["message"] == f"the member {big} declares more bytes than the load bound, so it is not inflated"
    assert error["expected"] == "at most 1000 bytes" and error["found"] == f"{len(members[big])} bytes", error


def counting(monkeypatch) -> list[list[int]]:
    """For each inflater the reader makes, in order, every count of bytes it hands back."""
    produced: list[list[int]] = []
    real = zlib.decompressobj

    class Counted:
        def __init__(self, *args):
            self.inner = real(*args)
            self.counts: list[int] = []
            produced.append(self.counts)

        def decompress(self, data, max_length=0):
            assert max_length > 0, "an unbounded inflate"
            out = self.inner.decompress(data, max_length)
            self.counts.append(len(out))
            return out

        def __getattr__(self, name):
            return getattr(self.inner, name)

    monkeypatch.setattr(container.zlib, "decompressobj", Counted)
    return produced


def test_ac580_text_md_declared_1000_bytes_that_inflates_to_10_mb_never_inflates_past_its_declared_bytes(members,
                                                                                                       monkeypatch):
    bomb = b"A" * 10_000_000
    stated = {**members, "text.md": bomb}
    manifest = json.loads(manifest_with(stated)["manifest.json"])
    manifest["members"][-1]["bytes"] = 1000
    built = {**stated, "manifest.json": canonical(manifest)}
    produced = counting(monkeypatch)
    honest = refusal(raw_zip(list(built.items())))
    assert honest["message"] == "the member text.md's size in the zip differs from the manifest's", honest
    assert produced == [[len(built["manifest.json"])]], "only the manifest is inflated before the sizes are compared"
    produced.clear()
    lying = refusal(raw_zip(list(built.items()), sizes={"text.md": 1000}))
    assert lying["message"] == "the member text.md inflates past its declared size, so inflating stopped", lying
    assert len(produced) == 5 and sum(produced[-1]) == 1001, produced


def test_a_member_shorter_than_declared_or_with_another_crc_is_refused(members):
    shorter = refusal(raw_zip(list(members.items()), sizes={"text.md": len(members["text.md"]) + 5}))
    assert shorter["message"] == "the member text.md's size in the zip differs from the manifest's", shorter
    manifest = json.loads(members["manifest.json"])
    manifest["members"][-1]["bytes"] += 5
    built = {**members, "manifest.json": canonical(manifest)}
    error = refusal(raw_zip(list(built.items()), sizes={"text.md": len(members["text.md"]) + 5}))
    assert error["message"] == "the member text.md does not inflate to its declared size", error


def test_the_manifests_members_must_name_the_four_others_in_order(members):
    manifest = json.loads(members["manifest.json"])
    manifest["members"] = manifest["members"][::-1]
    error = refusal(raw_zip(list({**members, "manifest.json": canonical(manifest)}.items())))
    assert (error["code"], error["message"]) == ("E-KB-MEMBER", "the manifest's members are not the file's other "
                                                                "four, each with its length and SHA-256"), error


@pytest.mark.parametrize("member", ["manifest.json", "text.md"])
def test_a_member_whose_crc_32_is_not_the_zips_is_refused_though_its_digest_matches(members, member):
    error = refusal(raw_zip(list(members.items()), crcs={member: zlib.crc32(members[member]) ^ 1}))
    assert (error["code"], error["message"]) == ("E-KB-MEMBER", f"the member {member} does not match its CRC-32"), error
