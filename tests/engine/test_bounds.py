"""The engine's bounds, through the engine API: AC-95 (the count bound), AC-96 (the size bound) and the
`E-MCP-BOUND` clause of AC-97. The MCP door's half of AC-95 and AC-96 (every tool, through `tessr system mcp`) is
`tests/doors/test_mcp.py`.

Every bounded response is compared byte for byte with an oracle written here, independently of the engine: it
rebuilds the whole response for each candidate prefix and measures it less its stamp, where the engine computes the
size from per-unit lengths. `max_bytes` counts the response less its stamp (ADR-12.2): a clone's stamp is its
`coordinate` and `fetched`, and `clone` at a folder above it."""

from __future__ import annotations

import copy
import json

import pytest

from support.brief import brief_repo, row_table_repo, text
from support.finals import FinalAnswers
from support.serving import bringing, credential, serving_endpoint
from support.world import FORMS_REGISTRIES, clone_of, local_repo_with, write_lf

FILL = {
    "/v1/resolve": (),
    "/v1/cites": ("cites",),
    "/v1/citers": ("citers",),
    "/v1/check": ("errors",),
    "/v1/brief": ("cites", "cited_by", "coverage.equal_titles", "node.text", "coverage.case_variants"),
}
SIZES = (4096, 65536, 1048576)
STAMP = ("coordinate", "fetched", "knowledge_base", "across", "clone")
"""The fields `max_bytes` does not count (ADR-12.2), written here apart from the engine's list."""
CITERS = 250
VARIANTS = 1200


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def counted(value: dict) -> int:
    """The bytes `max_bytes` counts: the canonical JSON of the response less its stamp."""
    return len(canonical({key: item for key, item in value.items() if key not in STAMP}))


def post(world, repo, path: str, body: dict) -> tuple[int, bytes]:
    """One engine request, answered as raw bytes: the size bound is a bound on these bytes."""
    from tessr import API_VERSION, product_version
    from tessr.foundation.wire import build_digest

    info = serving_endpoint(world, repo)
    conn = FinalAnswers("127.0.0.1", info["port"], timeout=120)
    conn.request("POST", path, body=json.dumps(bringing(repo, body, world.variables())).encode("utf-8"), headers={
        **credential(info["key"], clone_of(repo), "POST", path), "X-Tessera-API": str(API_VERSION),
        "X-Tessera-Engine": product_version(), "X-Tessera-Build": build_digest(), "Content-Type": "application/json"})
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response.status, data


def answer(world, repo, path: str, body: dict) -> dict:
    status, data = post(world, repo, path, body)
    payload = json.loads(data)
    assert status == 200 and "error" not in payload, f"{path} {body}: status {status}, payload {payload}"
    return payload


def refusal(world, repo, path: str, body: dict) -> dict:
    status, data = post(world, repo, path, body)
    payload = json.loads(data)
    assert status == 422 and "error" in payload, f"{path} {body}: expected a refusal, got {status} {payload}"
    return payload["error"]


def bounds(max_results: int = 100, max_bytes: int = 65536) -> dict:
    return {"max_results": max_results, "max_bytes": max_bytes}


# -- the oracle ------------------------------------------------------------------------------------------------

def _get(payload: dict, field: str):
    head, _, rest = field.partition(".")
    return payload.get(head) if not rest else payload[head].get(rest)


def _set(payload: dict, field: str, value) -> None:
    head, _, rest = field.partition(".")
    if rest:
        payload[head][rest] = value
    else:
        payload[head] = value


def _assembler(path: str, unbounded: dict, max_results: int, max_bytes: int, offset: int):
    """The count cut of every bounded field of `path`, and the function that rebuilds the whole response, its
    truncation record included, for a count of kept units per field."""
    names = FILL[path]
    if path == "/v1/brief" and unbounded["node"]["table_header"] is not None:
        names = tuple(name for name in names if name != "node.text")
    cut = {}
    for name in names:
        value = _get(unbounded, name)
        if name == "node.text":
            pieces = value.split("\n")
            units = [piece + "\n" for piece in pieces[:-1]] + ([pieces[-1]] if pieces[-1] else [])
            assert "".join(units) == value
            cut[name] = (units, 0, len(value.encode("utf-8")))
            continue
        if name == "cited_by":
            flat = [(index, item) for index, group in enumerate(value) for item in group["citers"]]
        else:
            flat = value if isinstance(value, list) else []
        cut[name] = (flat[offset:offset + max_results], offset, len(flat))

    def assemble(kept: dict) -> dict:
        out = copy.deepcopy(unbounded)
        records = []
        for name in names:
            units, start, total = cut[name]
            taken = units[:kept[name]]
            if name == "node.text":
                kept_text = "".join(taken)
                _set(out, name, kept_text)
                if len(kept_text.encode("utf-8")) < total:
                    records.append({"field": name, "total_bytes": total,
                                    "returned_bytes": len(kept_text.encode("utf-8"))})
                continue
            if name == "cited_by":
                for index, group in enumerate(out["cited_by"]):
                    group["citers"] = [item for owner, item in taken if owner == index]
            elif isinstance(_get(out, name), list):
                _set(out, name, taken)
            if start + len(taken) < total:
                records.append({"field": name, "total": total, "offset": start, "returned": len(taken),
                                "next_offset": start + len(taken)})
        out["bounds"] = {"max_results": max_results, "max_bytes": max_bytes, "truncated": records}
        return out

    return names, cut, assemble


def emptied_size(path: str, unbounded: dict, max_results: int, max_bytes: int, offset: int = 0) -> int:
    """The byte size of the response with every bounded field emptied: the size `E-MCP-BOUND` names."""
    names, _, assemble = _assembler(path, unbounded, max_results, max_bytes, offset)
    return counted(assemble({name: 0 for name in names}))


def reference(path: str, unbounded: dict, max_results: int, max_bytes: int, offset: int = 0) -> dict | None:
    """The bound read literally: the count cut, then units added in fill order until the first one whose
    response, rebuilt whole with its truncation record and measured less its stamp, exceeds the bound. None means
    `E-MCP-BOUND`."""
    names, cut, assemble = _assembler(path, unbounded, max_results, max_bytes, offset)
    kept = {name: 0 for name in names}
    if counted(assemble(kept)) > max_bytes:
        return None
    for name in names:
        for _ in cut[name][0]:
            kept[name] += 1
            if counted(assemble(kept)) > max_bytes:
                kept[name] -= 1
                return assemble(kept)
    return assemble(kept)


def assert_bounded(world, repo, path: str, request: dict, max_results: int, max_bytes: int, offset: int = 0):
    """The bounded answer equals the oracle's bytes and, less its stamp, is at most `max_bytes`; returns it parsed (None
    when the engine refuses `E-MCP-BOUND`, which the oracle must also predict)."""
    unbounded = answer(world, repo, path, request)
    body = {**request, "bounds": bounds(max_results, max_bytes), **({"offset": offset} if offset else {})}
    expected = reference(path, unbounded, max_results, max_bytes, offset)
    status, data = post(world, repo, path, body)
    if expected is None:
        error = json.loads(data).get("error", {})
        assert status == 422 and error.get("code") == "E-MCP-BOUND", \
            f"{path} at {max_bytes} bytes: the oracle predicts E-MCP-BOUND, the engine answered {status} {data[:300]!r}"
        return None
    assert status == 200, f"{path} at {max_bytes} bytes: status {status}, {data[:500]!r}"
    assert counted(json.loads(data)) <= max_bytes, \
        f"{path}: {counted(json.loads(data))} bytes less the stamp, over the bound {max_bytes}"
    if data != canonical(expected):
        found = json.loads(data)
        raise AssertionError(f"{path} at R={max_results}, B={max_bytes}, offset={offset}: the engine's response "
                             f"({len(data)} bytes) differs from the oracle's ({len(canonical(expected))} bytes)\n"
                             f"engine truncated: {found.get('bounds')}\noracle truncated: {expected['bounds']}")
    return json.loads(data)


# -- fixtures ---------------------------------------------------------------------------------------------------

UNKNOWN = range(100, 250)


def citers_repo(world):
    """DEC-1 cited by 250 lines of notes.md; DEC-1 itself cites DEC-2, DEC-3 and 150 unknown addresses, so its
    cites hold 152 items and `check` refuses 150 citations."""
    target = ("# DEC-1 — Target\n\nIt follows DEC-2 and DEC-3.\n\n"
              + "".join(f"Also DEC-{number}.\n" for number in UNKNOWN) + "Again DEC-2.\n")
    files = {
        "docs/dec/DEC-1.md": target,
        "docs/dec/DEC-2.md": "# DEC-2 — Second\n\nSee DEC-1.\n",
        "docs/dec/DEC-3.md": "# DEC-3 — Third\n\nBody.\n",
        "notes.md": "".join(f"Line {index} cites DEC-1.\n" for index in range(1, CITERS + 1)),
    }
    return local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",))


# -- AC-95: the count bound -------------------------------------------------------------------------------------

def test_ac95_count_bound_citers(world):
    repo = citers_repo(world)
    request = {"address": "DEC-1"}
    full = answer(world, repo, "/v1/citers", request)["citers"]
    notes = [item for item in full if item["path"] == "notes.md"]
    assert len(notes) == CITERS, f"expected {CITERS} citers in notes.md, found {len(notes)}"
    first = assert_bounded(world, repo, "/v1/citers", request, 100, 1048576)
    total = len(full)
    assert first["citers"] == full[:100], "the first page must be the first 100 citers in canonical order"
    assert first["bounds"]["truncated"] == [{"field": "citers", "total": total, "offset": 0, "returned": 100,
                                             "next_offset": 100}], first["bounds"]
    pages = [first["citers"]]
    for offset in range(100, total, 100):
        page = assert_bounded(world, repo, "/v1/citers", request, 100, 1048576, offset)
        expected_count = min(100, total - offset)
        assert len(page["citers"]) == expected_count, f"offset {offset}: {len(page['citers'])} items, expected {expected_count}"
        last = offset + expected_count >= total
        records = [record for record in page["bounds"]["truncated"] if record["field"] == "citers"]
        assert records == ([] if last else [{"field": "citers", "total": total, "offset": offset, "returned": 100,
                                              "next_offset": offset + 100}]), f"offset {offset}: {records}"
        pages.append(page["citers"])
    assert [item for page in pages for item in page] == full, "the pages read over every offset must equal the full list"
    past = assert_bounded(world, repo, "/v1/citers", request, 100, 1048576, total + 5)
    assert past["citers"] == [] and past["bounds"]["truncated"] == [], past["bounds"]


def test_ac95_count_bound_250_citers_exactly(world):
    """AC-95's literal fixture: an address with exactly 250 citers."""
    files = {"docs/dec/DEC-1.md": "# DEC-1 — Target\n\nBody.\n",
             "notes.md": "".join(f"Line {index} cites DEC-1.\n" for index in range(1, 251))}
    repo = local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",))
    request = {"address": "DEC-1"}
    full = answer(world, repo, "/v1/citers", request)["citers"]
    assert len(full) == 250, f"expected 250 citers, found {len(full)}"
    first = assert_bounded(world, repo, "/v1/citers", request, 100, 1048576)
    assert first["bounds"]["truncated"] == [{"field": "citers", "total": 250, "offset": 0, "returned": 100,
                                             "next_offset": 100}], first["bounds"]
    last = assert_bounded(world, repo, "/v1/citers", request, 100, 1048576, 200)
    assert len(last["citers"]) == 50 and last["bounds"]["truncated"] == [], (len(last["citers"]), last["bounds"])
    middle = assert_bounded(world, repo, "/v1/citers", request, 100, 1048576, 100)
    assert first["citers"] + middle["citers"] + last["citers"] == full, "offsets 0, 100, 200 must read the full list"


def test_ac95_count_bound_cites_and_check(world):
    repo = citers_repo(world)
    cites = answer(world, repo, "/v1/cites", {"address": "DEC-1"})
    brief = answer(world, repo, "/v1/brief", {"term": "DEC-1", "tree": "worktree"})
    assert cites["cites"] == brief["cites"], "cites must be the brief's cites of the node"
    assert [item["address"] for item in cites["cites"]] == ["DEC-2", "DEC-3"] + [f"DEC-{n}" for n in UNKNOWN], \
        "cites are listed once each, in first-occurrence order"
    pages = []
    for offset in (0, 100):
        page = assert_bounded(world, repo, "/v1/cites", {"address": "DEC-1"}, 100, 1048576, offset)
        pages.extend(page["cites"])
    assert pages == cites["cites"], "the cites pages must read the full list"

    check = answer(world, repo, "/v1/check", {"tree": "worktree"})
    errors = check["errors"]
    assert len(errors) == len(UNKNOWN) and check["exit"] == 1, (len(errors), check["exit"])
    first = assert_bounded(world, repo, "/v1/check", {"tree": "worktree"}, 100, 1048576)
    assert first["errors"] == errors[:100] and first["exit"] == 1, "the verdict is the full one, the list is a page"
    assert first["bounds"]["truncated"] == [{"field": "errors", "total": len(errors), "offset": 0, "returned": 100,
                                             "next_offset": 100}], first["bounds"]
    rest = assert_bounded(world, repo, "/v1/check", {"tree": "worktree"}, 100, 1048576, 100)
    assert first["errors"] + rest["errors"] == errors and rest["bounds"]["truncated"] == [], rest["bounds"]


def test_ac95_the_errors_and_the_files_told_of_a_check_are_one_list(world):
    letters = "abcdefghijklmnopqrstuvwxyz"
    told = [f"docs/dec/notes-{first}{second}.md" for first in letters for second in letters][:90]
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nText.\n", **dict.fromkeys(told, "# Notes\n"),
                                   "notes.md": "".join(f"Line {line} cites DEC-{line}.\n" for line in range(100, 160))})
    whole = answer(world, repo, "/v1/check", {"tree": "worktree"})
    errors, files = whole["errors"], whole["unregistered"]
    assert (len(errors), [each["path"] for each in files]) == (60, told)

    def page(limits: dict, offset: int) -> dict:
        found = answer(world, repo, "/v1/check", {"tree": "worktree", "bounds": limits, **({"offset": offset} if offset else {})})
        assert counted(found) <= limits["max_bytes"] and found["exit"] == 1
        return found

    first, rest = (page(bounds(100, 1048576), offset) for offset in (0, 100))
    assert (first["errors"], first["unregistered"]) == (errors, files[:40])
    assert first["bounds"]["truncated"] == [{"field": "unregistered", "total": 150, "offset": 60, "returned": 40,
                                             "next_offset": 100}]
    assert (rest["errors"], rest.get("unregistered"), rest["bounds"]["truncated"]) == ([], files[40:], [])
    for count, record in ((40, {"field": "errors", "offset": 0, "returned": 40}),
                          (60, {"field": "unregistered", "offset": 60, "returned": 0})):
        cut = page(bounds(count, 1048576), 0)
        assert (cut["errors"], cut["unregistered"]) == (errors[:count], [])
        assert cut["bounds"]["truncated"] == [{**record, "total": 150, "next_offset": count}]
    for limits in (bounds(1, 1048576), bounds(25, 1048576), bounds(1000, 8192)):
        read, offset = [], 0
        while offset is not None:
            found = page(limits, offset)
            read += [*found["errors"], *found.get("unregistered", [])]
            records = found["bounds"]["truncated"]
            offset = records[0]["next_offset"] if records else None
            assert offset in (None, len(read)) and len(records) < 2, (limits, found["bounds"])
            assert not records or (records[0]["field"], records[0]["total"]) == \
                ("errors" if offset < 60 else "unregistered", 150), (limits, records)
        assert read == [*errors, *files], limits


# -- AC-96: the size bound --------------------------------------------------------------------------------------

REQUESTS = [
    ("/v1/resolve", {"address": "DEC-1", "tree": "worktree"}),
    ("/v1/cites", {"address": "DEC-1"}),
    ("/v1/citers", {"address": "DEC-1"}),
    ("/v1/check", {"tree": "worktree"}),
    ("/v1/brief", {"term": "DEC-1", "tree": "worktree"}),
    ("/v1/brief", {"term": "DEC-2", "tree": "worktree"}),
]


@pytest.mark.parametrize("max_results", [1, 100, 1000])
def test_ac96_size_bound_every_endpoint(world, max_results):
    repo = citers_repo(world)
    for path, request in REQUESTS:
        for max_bytes in SIZES:
            assert_bounded(world, repo, path, request, max_results, max_bytes)


def test_ac96_size_bound_on_the_global_entrys_brief(world):
    repo = brief_repo(world, extended=True)
    for term in ("Ledger", "Engine", "LEX-3", "DEC-1", "NOTE-1.2"):
        for max_bytes in SIZES:
            assert_bounded(world, repo, "/v1/brief", {"term": term, "tree": "worktree"}, 100, max_bytes)


def test_ac96_long_node_text(world):
    """AC-96, the text cut and its greedy clause: an entry document whose text is 300 KiB, briefed at 65 536
    bytes, holds its cites and citers in full, `node.text` cut after a whole line, a record whose byte values
    are the measured lengths, and adding the next line exceeds the bound."""
    lines = ["# DEC-1 — Long\n", "\n", "It follows DEC-2.\n", "\n"]
    filler = 0
    while sum(len(line.encode("utf-8")) for line in lines) < 300 * 1024:
        filler += 1
        lines.append(f"Line {filler:05d} of a long decision, with some prose to fill it — é.\n")
    files = {"docs/dec/DEC-1.md": "".join(lines),
             "docs/dec/DEC-2.md": "# DEC-2 — Short\n\nSee DEC-1.\n",
             "notes.md": "Cites DEC-1.\n"}
    repo = local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",))
    request = {"term": "DEC-1", "tree": "worktree"}
    full = answer(world, repo, "/v1/brief", request)
    total = len(full["node"]["text"].encode("utf-8"))
    assert total >= 300 * 1024, f"the node's text is {total} bytes, expected at least 300 KiB"
    assert [item["address"] for item in full["cites"]] == ["DEC-2"], full["cites"]
    assert sorted(item["path"] for group in full["cited_by"] for item in group["citers"]) == \
        ["docs/dec/DEC-2.md", "notes.md"], full["cited_by"]
    found = assert_bounded(world, repo, "/v1/brief", request, 100, 65536)
    assert found["cites"] == full["cites"] and found["cited_by"] == full["cited_by"], \
        "the neighbours come before the text in fill order and fit in full"
    kept = found["node"]["text"]
    assert kept and full["node"]["text"].startswith(kept) and kept.endswith("\n"), "the text is cut after a whole line"
    assert found["bounds"]["truncated"] == [{"field": "node.text", "total_bytes": total,
                                             "returned_bytes": len(kept.encode("utf-8"))}], found["bounds"]
    assert found["coverage"]["case_variants"] is None, "a decision is not a global entry: it has no case variants"
    nxt = full["node"]["text"][len(kept):].split("\n", 1)[0] + "\n"
    longer = copy.deepcopy(found)
    longer["node"]["text"] = kept + nxt
    longer["bounds"]["truncated"][0]["returned_bytes"] += len(nxt.encode("utf-8"))
    assert counted(longer) > 65536, "adding the next line must exceed the bound"


def test_ac96_case_variants_cut_and_recorded(world):
    """AC-96, the case variants' cut and its greedy clause: a global entry with 1 200 case variants, briefed at 16 384
    bytes, has `coverage.case_variants` cut, a record whose `total`, `returned` and `next_offset` are the measured
    counts, and adding the next variant exceeds the bound. Case variants are the last field in fill order."""
    repo = brief_repo(world)
    request = {"term": "Ledger", "tree": "worktree"}
    already = len(answer(world, repo, "/v1/brief", request)["coverage"]["case_variants"])
    write_lf(repo / "docs/variants.md",
             "".join(f"The ledger, line {index}.\n" for index in range(1, VARIANTS - already + 1)))
    world.commit_all(repo, "many case variants")
    full = answer(world, repo, "/v1/brief", request)
    variants = full["coverage"]["case_variants"]
    assert len(variants) == VARIANTS, f"{len(variants)} case variants, expected {VARIANTS} ({already} in the fixture)"
    found = assert_bounded(world, repo, "/v1/brief", request, 1000, 16384)
    kept = found["coverage"]["case_variants"]
    assert 0 < len(kept) < 1000 and kept == variants[:len(kept)], len(kept)
    assert found["node"]["text"] == full["node"]["text"], "the row's text comes before its case variants"
    assert found["bounds"]["truncated"] == [{"field": "coverage.case_variants", "total": len(variants),
                                             "offset": 0, "returned": len(kept), "next_offset": len(kept)}], \
        found["bounds"]
    longer = copy.deepcopy(found)
    longer["coverage"]["case_variants"] = variants[:len(kept) + 1]
    longer["bounds"]["truncated"][0].update(returned=len(kept) + 1, next_offset=len(kept) + 1)
    assert counted(longer) > 16384, \
        f"adding variant {len(kept) + 1} gives {counted(longer)} bytes less the stamp, which fits in 16 384: the fill stopped early"
    for max_bytes in SIZES:
        assert_bounded(world, repo, "/v1/brief", request, 100, max_bytes)


def test_ac96_nothing_is_skipped_to_fit_a_later_unit(world):
    """The first unit that does not fit stops its field and every later one: a short citer that would fit is
    not kept after a long cite that does not."""
    long_title = "Long " + "title " * 600
    files = {"docs/dec/DEC-1.md": "# DEC-1 — Short\n\nIt follows DEC-3, then DEC-2.\n",
             "docs/dec/DEC-2.md": f"# DEC-2 — {long_title}\n\nBody.\n",
             "docs/dec/DEC-3.md": "# DEC-3 — Third\n\nBody.\n",
             "notes.md": "".join(f"Cites DEC-1, {index}.\n" for index in range(1, 6))}
    repo = local_repo_with(world, files, registries=FORMS_REGISTRIES, adopt=("docs/dec",))
    request = {"term": "DEC-1", "tree": "worktree"}
    full = answer(world, repo, "/v1/brief", request)
    found = assert_bounded(world, repo, "/v1/brief", request, 100, 4096)
    assert [item["address"] for item in found["cites"]] == ["DEC-3"], found["cites"]
    assert all(group["citers"] == [] for group in found["cited_by"]), found["cited_by"]
    assert found["node"]["text"] == "", "every field after the stopped one holds no unit"
    fields = [record["field"] for record in found["bounds"]["truncated"]]
    assert fields == ["cites", "cited_by", "node.text"], fields
    assert counted(full) > 4096


def test_ac96_row_over_the_bound_is_refused(world):
    """AC-96, the row clause: a table row's line (`node.text`) and its table's header and delimiter rows
    (`node.table_header`) are not bounded, so a declaring row whose Meaning cell alone is 5 000 bytes,
    briefed at 4 096 bytes, is refused `E-MCP-BOUND` naming the size of its emptied response, which holds the row's
    line whole; emptying the line would fit, and is never done. At 65 536 bytes the same row answers with its line
    whole. The key cell is short here: the long-key case is AC-97's."""
    repo = brief_repo(world)
    meaning = "A definition " + "that runs on " * 383 + "and ends."
    assert len(meaning.encode("utf-8")) > 4096, len(meaning.encode("utf-8"))
    lexicon = text("docs/lexicon.md") + f"| Wide | {meaning} |\n"
    write_lf(repo / "docs/lexicon.md", lexicon)
    world.commit_all(repo, "a wide row")
    adopted = world.tessr(repo, "adopt", "docs/lexicon.md", "--json")
    assert adopted.code == 0, adopted.out
    request = {"term": "Wide", "tree": "worktree"}
    full = answer(world, repo, "/v1/brief", request)
    node = full["node"]
    assert node["title"] == "Wide", node["title"]
    assert "fields" not in node, f"node.fields is dropped (UG-4): {sorted(node)}"
    assert node["text"] == f"| Wide | {meaning} |\n", node["text"][:80]
    assert node["table_header"] == {"lines": [7, 8], "text": "| Term | Meaning |\n|---|---|\n"}, node["table_header"]
    assert reference("/v1/brief", full, 100, 4096) is None, \
        "the oracle must agree that the row's emptied response exceeds 4 096 bytes"
    size = emptied_size("/v1/brief", full, 100, 4096)
    assert size > 4096, size
    lineless = copy.deepcopy(full)
    lineless["node"]["text"] = ""
    assert counted({**lineless, "bounds": {**bounds(100, 4096), "truncated": []}}) <= 4096, \
        "without its line the emptied row fits 4 096 bytes: the line must be what exceeds the bound, so an engine " \
        "that bounded a table row's node.text would answer it emptied instead of refusing"
    error = refusal(world, repo, "/v1/brief", {**request, "bounds": bounds(100, 4096)})
    assert error["code"] == "E-MCP-BOUND", error
    assert error["location"] == "bounds.max_bytes" and error["expected"] == "at most 4096 bytes", error
    assert error["found"] == f"{size} bytes", f"the refusal names {error['found']!r}, the measured size is {size} bytes"
    whole = assert_bounded(world, repo, "/v1/brief", request, 100, 65536)
    assert (whole["node"]["text"], whole["node"]["table_header"]) == (node["text"], node["table_header"]), \
        "a table row's line and table header are never cut"
    assert all(record["field"] != "node.text" for record in whole["bounds"]["truncated"]), whole["bounds"]


# -- AC-97: E-MCP-BOUND -----------------------------------------------------------------------------------------

def test_ac97_long_key_cell_refuses_the_bound(world):
    """A text-keyed file registry's row whose key cell is 5 000 bytes: its brief at 4 096 bytes is refused
    `E-MCP-BOUND`, naming the size reached; at 65 536 bytes it answers whole."""
    repo = row_table_repo(world, b"\n")
    key = "K" * 5000
    data = (repo / "docs/lexicon.md").read_bytes()
    (repo / "docs/lexicon.md").write_bytes(data + f"\n| {key} | A term whose key cell is 5 000 bytes. | active |\n"
                                           .encode("utf-8"))
    world.commit_all(repo, "a long key")
    adopted = world.tessr(repo, "adopt", "docs/lexicon.md", "--json")
    assert adopted.code == 0, adopted.out
    [address] = [row["id"] for report in adopted.json()["registries"] for row in report["adopted"]]
    request = {"term": address, "tree": "worktree"}
    full = answer(world, repo, "/v1/brief", request)
    assert full["node"]["title"] == key, full["node"]["title"][:40]
    error = refusal(world, repo, "/v1/brief", {**request, "bounds": bounds(100, 4096)})
    assert error["code"] == "E-MCP-BOUND", error
    assert error["location"] == "bounds.max_bytes" and error["expected"] == "at most 4096 bytes", error
    emptied = reference("/v1/brief", full, 100, 4096)
    assert emptied is None, "the oracle must agree that the emptied response exceeds 4 096 bytes"
    size = int(error["found"].split()[0])
    assert size > 4096 + 5000, f"the refusal names the size reached: {error['found']}"
    assert answer(world, repo, "/v1/brief", {**request, "bounds": bounds(100, 65536)})["node"]["title"] == key


# -- the request's bounds (within the schema's ranges, else E-CLI-USAGE) ---------------------------------------

@pytest.mark.parametrize("path, extra, location", [
    ("/v1/citers", {"bounds": bounds(0, 65536)}, "bounds.max_results"),
    ("/v1/citers", {"bounds": bounds(1001, 65536)}, "bounds.max_results"),
    ("/v1/citers", {"bounds": bounds(100, 4095)}, "bounds.max_bytes"),
    ("/v1/citers", {"bounds": bounds(100, 1048577)}, "bounds.max_bytes"),
    ("/v1/citers", {"bounds": {"max_results": True, "max_bytes": 65536}}, "bounds.max_results"),
    ("/v1/citers", {"bounds": {"max_results": 100}}, "bounds"),
    ("/v1/citers", {"bounds": {**bounds(), "max_items": 1}}, "bounds"),
    ("/v1/citers", {"bounds": [100, 65536]}, "bounds"),
    ("/v1/citers", {"bounds": bounds(), "offset": -1}, "offset"),
    ("/v1/citers", {"bounds": bounds(), "offset": "1"}, "offset"),
    ("/v1/citers", {"offset": 100}, "offset"),
    ("/v1/brief", {"bounds": bounds(), "offset": 100}, "offset"),
    ("/v1/resolve", {"bounds": bounds(), "offset": 1}, "offset"),
    ("/v1/check", {"bounds": bounds(), "units": "utf-16"}, "units"),
    ("/v1/validate", {"bounds": bounds()}, "bounds"),
    ("/v1/complete", {"offset": 1}, "offset"),
])
def test_bounds_request_refused(world, path, extra, location):
    repo = citers_repo(world)
    request = {"/v1/citers": {"address": "DEC-1"}, "/v1/brief": {"term": "DEC-1"}, "/v1/resolve": {"address": "DEC-1"},
               "/v1/check": {"tree": "worktree"}, "/v1/validate": {}, "/v1/complete": {"path": "notes.md"}}[path]
    error = refusal(world, repo, path, {**request, **extra})
    assert (error["code"], error["location"]) == ("E-CLI-USAGE", location), error


def test_without_bounds_nothing_changes(world):
    """Without `bounds`, a response is the unbounded one; with bounds that cut nothing, it is that response plus a
    `bounds` object whose `truncated` is empty; and a bounded answer is the same bytes on every call."""
    repo = citers_repo(world)
    for path, request in REQUESTS:
        status, plain = post(world, repo, path, request)
        assert status == 200 and b'"bounds"' not in plain, f"{path}: an unbounded response carries no bounds"
        unbounded = json.loads(plain)
        status, data = post(world, repo, path, {**request, "bounds": bounds(1000, 1048576)})
        expected = {**unbounded, "bounds": {"max_results": 1000, "max_bytes": 1048576, "truncated": []}}
        assert status == 200 and data == canonical(expected), f"{path}: {data[:300]!r}"
        again = post(world, repo, path, {**request, "bounds": bounds(10, 4096)})
        assert again == post(world, repo, path, {**request, "bounds": bounds(10, 4096)}), \
            f"{path}: two identical bounded requests must answer the same bytes"


def test_cites_refusals(world):
    repo = citers_repo(world)
    assert refusal(world, repo, "/v1/cites", {"address": "DEC-9"})["code"] == "E-RESOLVE-UNKNOWN"
    assert refusal(world, repo, "/v1/cites", {"address": "not an address"})["code"] == "E-RESOLVE-ADDRESS"
    assert world.tessr(repo, "retire", "--now", "DEC-3", "--force", "--reason", "withdrawn").code == 0
    retired = answer(world, repo, "/v1/cites", {"address": "DEC-3"})
    assert retired["address"] == "DEC-3" and retired["cites"] == [], retired


def test_ac385_a_brief_offset_without_list_names_every_list(world):
    """AC-385 (ADR-26.2.24.5): the `offset` refusal of `/v1/brief` names every list `list` takes."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1\n\nBody.\n"}, FORMS_REGISTRIES, adopt=("docs/dec",))
    refused = refusal(world, repo, "/v1/brief", {"term": "DEC-1", "tree": "worktree", "offset": 1})
    assert (refused["code"], refused["next"]) == (
        "E-CLI-USAGE", "remove offset, or name the list it reads with list, one of coverage.case_variants, "
        "coverage.equal_titles, cites, cited_by, outside_policy, across.citers, across.bindings"), refused


# -- ADR-12.2: the bound counts the content, the stamp has the rest -----------------------------------------------

CEILING = 50_000
"""The bytes of a whole answer while its stamp fits (ADR-12.2): the stamp's share is `CEILING - max_bytes`."""
LONG = "".join(f"Line {index:03d} of a long decision, with some prose to fill it.\n" for index in range(400))
"""A node text of about 26 KB, 400 lines: cut at every bound below it."""
PART, OTHER, RENAMED = "lib", "app", "library"
"""The own Scope of the part answered, that of the part that cites it, and the name a trust file gives the part."""
KNOWLEDGE_BASE = {"parts": [{"scope": PART, "commit": "c" * 40, "date": "2026-12-18T00:00:00Z", "withholds": False,
                             "sha256": "a" * 64, "manifest": "b" * 64, "view": "all", "team": PART,
                             "repository": "https://example.invalid/acme/lib"}], "sha256": "d" * 64}
"""An import's `knowledge_base`, of the size one part's takes (about 580 bytes): no field of it is cut."""
CITED_FIELDS = ("path", "line", "title", "state", "registry")


def a_brief(text: str = LONG, cites: int = 3, foreign: int = 0) -> dict:
    """A brief's content as a clone and a file served alone write it, its Addresses bare, one of them `WORD-1`, of a
    prefix the part does not declare, which no source scopes; with `foreign` items of `cites` for foreign Citations
    of `OTHER`, their cited node's fields as a clone fills them."""
    return {"address": "DEC-1", "engine_version": "0.0.0",
            "resolved": {"address": "DEC-1", "argument": "DEC-1", "by": "address", "row": None},
            "node": {"address": "DEC-1", "title": "Long", "table_header": None, "text": text},
            "cites": [{"address": f"DEC-{number}", "title": f"Cited {number}"} for number in range(2, 2 + cites)]
            + [foreign_cited(number) for number in range(foreign)],
            "cited_by": [{"registry": "dec", "citers": [{"path": "notes.md", "line": 1, "address": "DEC-9"},
                                                         {"path": "docs/lexicon.md", "line": 5, "address": "WORD-1"}]}],
            "coverage": {"equal_titles": [], "case_variants": None}}


def foreign_cited(number: int, filled: bool = True) -> dict:
    """An item of `cites` for a foreign Citation of `OTHER`'s `ADR-<number>`: filled as a clone writes it, or with
    its cited node's fields `null`, as an import holds it."""
    fields = {"path": f"docs/adr/ADR-{number:03d}-a-decision-of-the-other-part.md", "line": 1,
              "title": f"A decision of the other part, number {number}", "state": "bound",
              "registry": f"{OTHER}::adr"} if filled else dict.fromkeys(CITED_FIELDS)
    return {"address": f"{OTHER}::ADR-{number}", "scope": OTHER, "verdict": "verified", **fields}


def foreign_citer(number: int) -> dict:
    return {"scope": OTHER, "address": f"{OTHER}::ADR-{number}", "cites": f"{PART}::DEC-1", "verdict": "verified"}


def imported(content: dict) -> dict:
    """`content` as a file holds it: each foreign item of `cites` with its cited node's fields `null`."""
    return {**content, "cites": [{**item, **dict.fromkeys(CITED_FIELDS)} if "scope" in item else item
                                 for item in content["cites"]]}


def scoped_in(value, name: str):
    """`value` with each bare Address of the part under `address` or `id` scoped by `name`, as a merge serves it."""
    if isinstance(value, dict):
        return {key: f"{name}::{item}" if key in ("address", "id", "argument") and isinstance(item, str)
                and item.startswith("DEC-") else scoped_in(item, name) for key, item in value.items()}
    if isinstance(value, list):
        return [scoped_in(item, name) for item in value]
    return value


def measured(answer: dict) -> int:
    """The bytes `max_bytes` counts (ADR-12.2)."""
    return len(canonical(measured_form(answer)))


def measured_form(answer: dict) -> dict:
    """The content `max_bytes` counts (ADR-12.2), written here apart from the engine: the answer less its stamp, each
    Address of the part as its own Scope writes it, a foreign item's cited node's fields `null`, and no record of the
    items a clone could not fill."""
    def own(value):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if key in ("address", "id", "argument") and isinstance(item, str):
                    item = f"{PART}::{item}" if item.startswith("DEC-") else \
                        f"{PART}::{item[len(RENAMED) + 2:]}" if item.startswith(f"{RENAMED}::") else item
                    out[key] = item
                else:
                    out[key] = own(item)
            return out
        if isinstance(value, list):
            return [own(item) for item in value]
        return value
    content = own({key: value for key, value in answer.items() if key not in STAMP})
    content["cites"] = [{**item, **{key: None for key in CITED_FIELDS if key in item}} if "scope" in item else item
                        for item in content.get("cites", [])]
    content["bounds"] = {**content["bounds"], "truncated": [record for record in content["bounds"]["truncated"]
                                                            if record["field"] != "cites.cited"]}
    return content


def stamped(content: dict, source: str, citers: int = 0, knowledge_base: dict | None = None) -> dict:
    """`content` as `source` answers it: a clone (`coordinate`, `fetched`), the clone at a folder above it (and
    `clone`), one file imported (and `knowledge_base`, its foreign items' cited fields `null`), or a part merged with
    another, under its own Scope or `RENAMED` (and `across`, its Addresses scoped)."""
    out = {**content, "coordinate": "e" * 40}
    if source in ("clone", "folder"):
        out["fetched"] = None
    if source == "folder":
        out["clone"] = PART
    if source in ("import", "merged", "renamed"):
        out = {**imported(out), "knowledge_base": KNOWLEDGE_BASE if knowledge_base is None else knowledge_base}
    if source in ("merged", "renamed"):
        out = {**scoped_in(out, PART if source == "merged" else RENAMED),
               "across": {"citers": [foreign_citer(number) for number in range(citers)], "bindings": [], "also": []}}
    return out


def bounded(payload: dict, max_bytes: int, max_results: int = 100, listed: str | None = None,
            offset: int = 0) -> dict:
    """`payload` bounded as its source measures it: a merged answer by the names its parts are served under, any
    other by the part's own Scope, which declares the prefix `DEC`."""
    from tessr.engine import bounds as bounding

    measure = bounding.Measure(names={PART: PART, RENAMED: PART}) if "across" in payload else \
        bounding.Measure(PART, {"DEC"}.__contains__, {PART: PART})
    return bounding.bound("/v1/brief", copy.deepcopy(payload),
                          bounding.Bounds(max_results, max_bytes, offset, listed), measure)


def stamp_of(answer: dict) -> int:
    """The bytes the stamp adds to the answer."""
    return len(canonical(answer)) - counted(answer)


def contents(answers: dict[str, dict]) -> dict[str, dict]:
    return {source: {key: value for key, value in answer.items() if key not in STAMP}
            for source, answer in answers.items()}


SOURCES = ("clone", "folder", "import", "merged", "renamed")


@pytest.mark.parametrize("max_bytes, copies", [(4096, 1), (16384, 1), (48000, 3)])
def test_ac574_a_clone_a_file_and_the_file_merged_cut_one_answer_at_the_same_unit(max_bytes, copies):
    """ADR-12.2: one answer from a clone, the clone at a folder above it, one imported file, that file merged under its
    own Scope and merged under the name a trust file gives it is cut at the same unit: equal in the measured form, each
    Address as the part's own Scope writes it and a foreign item's cited fields `null`, with equal Truncation records,
    at most `max_bytes` so measured, and the next line would not fit. Measured as served, the merge's scoped Addresses,
    the clone's cited fields or the import's `knowledge_base` would each move the cut."""
    text = LONG * copies
    content = a_brief(text, foreign=3)
    answers = {source: bounded(stamped(content, source), max_bytes) for source in SOURCES}
    forms = {source: measured_form(answer) for source, answer in answers.items()}
    assert all(form == forms["import"] for form in forms.values()), {
        source: answer["bounds"]["truncated"] for source, answer in answers.items()}
    kept = answers["clone"]["node"]["text"]
    assert kept and text.startswith(kept) and len(kept) < len(text), len(kept)
    assert all(measured(answer) <= max_bytes for answer in answers.values()), {
        source: measured(answer) for source, answer in answers.items()}
    longer = copy.deepcopy(answers["merged"])
    line = text[len(kept):].split("\n", 1)[0] + "\n"
    longer["node"]["text"] = kept + line
    longer["bounds"]["truncated"][0]["returned_bytes"] += len(line.encode("utf-8"))
    assert measured(longer) > max_bytes, f"the line after the cut fits in {max_bytes} bytes: the fill stopped early"
    assert answers["merged"]["across"]["truncated"] == [], answers["merged"]["across"]
    assert answers["clone"]["cites"] == content["cites"], "the clone fills every foreign item it keeps"
    assert answers["renamed"]["address"] == f"{RENAMED}::DEC-1" and answers["merged"]["address"] == f"{PART}::DEC-1"


@pytest.mark.parametrize("max_bytes", [4096, 16384])
def test_ac574_an_answer_that_fits_its_bound_exactly_fits_it_from_every_source(max_bytes):
    """ADR-12.2: bounded at exactly the measured size of the clone's cut answer, every source keeps the same units, the
    last line included: a byte counted differently by any of them, an Address scoped, renamed or left bare, the
    echoed argument, a foreign item's cited fields, would cut that line from it."""
    content = a_brief(LONG, foreign=3)
    exact = measured(bounded(stamped(content, "clone"), max_bytes))
    answers = {source: bounded(stamped(content, source), exact) for source in SOURCES}
    forms = {source: measured_form(answer) for source, answer in answers.items()}
    assert all(len(canonical(form)) == exact for form in forms.values()), {
        source: len(canonical(form)) for source, form in forms.items()}
    assert all(form == forms["clone"] for form in forms.values()), {
        source: answer["bounds"]["truncated"] for source, answer in answers.items()}


def test_a_clone_fills_its_foreign_items_in_fill_order_and_stops_at_the_first_that_does_not_fit():
    """ADR-12.2: the fill stops at the first foreign item that does not fit; a later, smaller item that would fit
    stays `null` too, and the record counts the items and the none filled."""
    content = a_brief(LONG * 3, foreign=20)
    first = next(index for index, item in enumerate(content["cites"]) if "scope" in item)
    content["cites"][first]["title"] = "A title too long to fit " + "x" * 3000
    clone = bounded(stamped(content, "clone"), 48000)
    foreign = [item for item in clone["cites"] if "scope" in item]
    assert all(all(item[key] is None for key in CITED_FIELDS) for item in foreign), foreign[:2]
    assert clone["bounds"]["truncated"][-1] == {"field": "cites.cited", "total": len(foreign), "returned": 0}, \
        clone["bounds"]["truncated"]
    second = copy.deepcopy(clone)
    second["cites"][first + 1] = content["cites"][first + 1]
    assert len(canonical(second)) <= CEILING, "the second item would fit alone: the case does not test the stop"


def test_a_clone_fills_a_foreign_item_that_brings_its_answer_to_exactly_50_000_bytes():
    """The 50 000 bytes are inclusive: the first item left `null` at the default bound, its title shortened so that
    filling it brings the answer to exactly 50 000 bytes, is filled."""
    content = a_brief(LONG * 3, foreign=20)
    for item in content["cites"]:
        if "scope" in item:
            item["title"] += " " + "y" * 300
    clone = bounded(stamped(content, "clone"), 48000)
    record = clone["bounds"]["truncated"][-1]
    assert record["field"] == "cites.cited" and 0 < record["returned"] < record["total"], record
    index = [index for index, item in enumerate(clone["cites"]) if "scope" in item][record["returned"]]
    filled = copy.deepcopy(clone)
    filled["cites"][index] = content["cites"][index]
    filled["bounds"]["truncated"][-1]["returned"] += 1
    over = len(canonical(filled)) - CEILING
    assert 0 < over < 300, over
    content["cites"][index]["title"] = content["cites"][index]["title"][:-over]
    exact = bounded(stamped(content, "clone"), 48000)
    assert exact["cites"][index] == content["cites"][index] and len(canonical(exact)) == CEILING, (
        exact["cites"][index]["title"], len(canonical(exact)))


def test_a_clone_that_fills_every_foreign_item_writes_no_fill_record_and_its_record_does_not_grow_with_the_items():
    """ADR-12.2: the fill record is a Truncation record of the usual form: absent when every foreign item is filled,
    and of one size whatever the number of items left `null`, so the fill's account holds it before it starts. Its
    `total` counts the foreign items the answer holds after the cut."""
    content = a_brief(LONG, foreign=3)
    whole = bounded(stamped(content, "clone"), 4096)
    assert whole["cites"] == content["cites"] and all(record["field"] != "cites.cited"
                                                      for record in whole["bounds"]["truncated"]), whole["bounds"]
    sizes = set()
    for foreign in (20, 90):
        answer = bounded(stamped(a_brief(LONG * 3, foreign=foreign), "clone"), 49900)
        kept = sum(1 for item in answer["cites"] if "scope" in item)
        record = answer["bounds"]["truncated"][-1]
        assert record == {"field": "cites.cited", "total": kept, "returned": 0}, (record, kept)
        sizes.add(len(canonical({key: value for key, value in record.items() if key != "total"})))
    assert len(sizes) == 1, sizes


def test_ac574_an_answer_its_clone_holds_whole_at_the_default_bound_is_whole_over_an_import():
    """The case measured on 2026-12-18: a brief of about 47 800 bytes whole in its clone, at the default 48 000 bytes,
    is whole over one imported file and over that file merged, whose stamp adds about 600 bytes; the answer is then
    at most 50 000 bytes."""
    text = LONG * 2 + LONG[:900]
    answers = {source: bounded(stamped(a_brief(text), source), 48000) for source in ("clone", "import", "merged")}
    assert all(answer["bounds"]["truncated"] == [] and answer["node"]["text"] == text for answer in answers.values()), \
        {source: answer["bounds"]["truncated"] for source, answer in answers.items()}
    assert 47000 < measured(answers["clone"]) <= 48000 < counted(answers["clone"]) + len(canonical(KNOWLEDGE_BASE)), \
        "counted whole, the import's stamp must pass the bound the clone's answer keeps"
    assert all(len(canonical(answer)) <= CEILING for answer in answers.values()), \
        {source: len(canonical(answer)) for source, answer in answers.items()}


def test_ac574_a_clone_fills_its_foreign_items_after_the_cut_while_its_answer_stays_within_50_000_bytes():
    """ADR-12.2: the cut counts a foreign item's cited fields `null`; then the clone fills them, item by item, while its
    answer stays at most 50 000 bytes. The first item that does not fit and every later one keep them `null`, and a
    Truncation record counts the items and those filled; the import's answer is the clone's in the measured form, and
    holds no such record."""
    content = a_brief(LONG * 3, foreign=40)
    clone = bounded(stamped(content, "clone"), 48000)
    file = bounded(stamped(content, "import"), 48000)
    assert measured_form(clone) == measured_form(file)
    assert all(record["field"] != "cites.cited" for record in file["bounds"]["truncated"]), file["bounds"]
    foreign = [index for index, item in enumerate(clone["cites"]) if "scope" in item]
    filled = [index for index in foreign if clone["cites"][index] == content["cites"][index]]
    assert 0 < len(filled) < len(foreign) and filled == foreign[:len(filled)], (len(filled), len(foreign))
    left = [clone["cites"][index] for index in foreign[len(filled):]]
    assert all(all(item[key] is None for key in CITED_FIELDS) for item in left), left[:1]
    record = clone["bounds"]["truncated"][-1]
    assert record == {"field": "cites.cited", "total": len(foreign), "returned": len(filled)}, record
    assert len(canonical(clone)) <= CEILING, len(canonical(clone))
    longer = copy.deepcopy(clone)
    longer["cites"][foreign[len(filled)]] = content["cites"][foreign[len(filled)]]
    longer["bounds"]["truncated"][-1]["returned"] += 1
    assert len(canonical(longer)) > CEILING, "the next item fits within 50 000 bytes: the fill stopped early"


def test_the_measured_form_counts_a_hits_registry_as_its_parts_own_scope_writes_it():
    """ADR-12.2: each `find` hit's `registry` is counted `<scope>::<key>` in every source: bare in a clone or a file
    served alone, under the part's own Scope; scoped by the name a merge serves the part under, under that part's own
    Scope. The answer's own `registry` and every other field are counted as written."""
    from tessr.engine import bounds as bounding

    answer = {"registry": "dec", "hits": [{"registry": "dec", "address": "DEC-1", "text": "registry"}]}
    alone = bounding.Measure(PART, {"DEC"}.__contains__, {PART: PART}).of(answer)
    merged = bounding.Measure(names={RENAMED: PART}).of(
        {"registry": "dec", "hits": [{"registry": f"{RENAMED}::dec", "address": f"{RENAMED}::DEC-1",
                                      "text": "registry"}]})
    expected = {"registry": "dec", "hits": [{"registry": f"{PART}::dec", "address": f"{PART}::DEC-1",
                                             "text": "registry"}]}
    assert (alone, merged) == (expected, expected), (alone, merged)
    assert bounding.BARE.of(answer) == answer, bounding.BARE.of(answer)


def test_a_find_answer_bare_and_its_hits_scoped_cut_at_the_same_hit():
    """ADR-36.2.1, ADR-12.2: one `find` answer as a part's file served alone writes it, each hit's `registry` bare, and
    as a merge writes it, scoped, keeps the same hits under the same `max_bytes`: the scoped key's bytes were counted
    by the fit in both."""
    from tessr.engine import bounds as bounding, service

    def answer(scope: str | None) -> dict:
        key = "dec" if scope is None else f"{scope}::dec"
        number = "DEC-{}" if scope is None else f"{scope}::DEC-{{}}"
        hits = [{"registry": key, "address": number.format(index), "text": "x" * 300} for index in range(40)]
        return {"registry": "dec", "hits": hits, "bounds": {"max_results": 100, "max_bytes": 50000, "truncated": []}}

    outer = {"max_results": 100, "max_bytes": 4096}
    alone = service.fitted_find(answer(None), outer, bounding.Measure(PART, {"DEC"}.__contains__, {PART: PART}))
    merged = service.fitted_find(answer(RENAMED), outer, bounding.Measure(names={RENAMED: PART}))
    assert 0 < len(alone["hits"]) < 40, len(alone["hits"])
    assert (len(merged["hits"]), merged["bounds"]) == (len(alone["hits"]), alone["bounds"]), (
        len(merged["hits"]), len(alone["hits"]))


def test_a_repository_with_no_scope_measures_its_addresses_bare():
    """ADR-12.2: a repository that declares no Scope counts its Addresses as it writes them, bare, so it keeps more
    than the same answer measured under a Scope."""
    from tessr.engine import bounds as bounding

    payload = stamped(a_brief(LONG, cites=60), "clone")
    bare = bounding.bound("/v1/brief", copy.deepcopy(payload), bounding.Bounds(100, 8192, 0), bounding.BARE)
    scoped = bounded(payload, 8192)
    assert counted(bare) <= 8192 < measured(bare), (counted(bare), measured(bare))
    assert len(bare["node"]["text"]) > len(scoped["node"]["text"]), (len(bare["node"]["text"]),
                                                                    len(scoped["node"]["text"]))


@pytest.mark.parametrize("max_bytes", [50000, 65536])
def test_ac574_with_max_bytes_of_50_000_or_more_across_is_cut_by_max_results_alone(max_bytes):
    """ADR-12.2: `max_bytes` of 50 000 or more leaves the stamp no share; `across` holds every unit `max_results` keeps,
    never emptied for want of bytes."""
    answer = bounded(stamped(a_brief(), "merged", citers=400), max_bytes)
    assert len(answer["across"]["citers"]) == 100 and answer["across"]["truncated"] == [
        {"field": "across.citers", "total": 400, "offset": 0, "returned": 100, "next_offset": 100}], answer["across"]
    whole = bounded(stamped(a_brief(), "merged", citers=400), max_bytes, max_results=1000)
    assert len(whole["across"]["citers"]) == 400 and whole["across"]["truncated"] == [], whole["across"]["truncated"]


def test_ac574_with_the_default_bound_across_is_cut_by_bytes_to_the_stamps_share():
    """ADR-12.2: at the default 48 000 bytes the stamp has 2 000; 400 foreign citers do not fit there, so
    `across.citers` is cut by bytes, with its own record, where the next citer would pass the share, and the answer is
    at most 50 000 bytes; the content, whole, is not cut."""
    answer = bounded(stamped(a_brief(), "merged", citers=400), 48000)
    assert answer["bounds"]["truncated"] == [], answer["bounds"]
    citers = answer["across"]["citers"]
    assert 0 < len(citers) < 400, len(citers)
    assert answer["across"]["truncated"] == [{"field": "across.citers", "total": 400, "offset": 0,
                                              "returned": len(citers), "next_offset": len(citers)}], answer["across"]
    assert stamp_of(answer) <= CEILING - 48000 and len(canonical(answer)) <= CEILING, \
        (stamp_of(answer), len(canonical(answer)))
    longer = copy.deepcopy(answer)
    longer["across"]["citers"].append(foreign_citer(len(citers)))
    longer["across"]["truncated"][0].update(returned=len(citers) + 1, next_offset=len(citers) + 1)
    assert stamp_of(longer) > CEILING - 48000, "the next citer fits in the stamp's share: the fill stopped early"
    whole = bounded(stamped(a_brief(), "merged", citers=10), 48000)
    assert len(whole["across"]["citers"]) == 10 and whole["across"]["truncated"] == [], whole["across"]


def test_ac574_across_is_cut_by_count_too_and_read_from_list_in_the_stamps_share():
    """`across.citers` is cut by `max_results` as the content's lists are; read through `list` from an offset, it is
    the answer's one list, cut in the stamp's share, and the content's own lists are left whole; with `list` naming one
    of the content's lists, the offset is that list's, and `across` is read from its start."""
    answer = bounded(stamped(a_brief(), "merged", citers=5), 48000, max_results=2)
    assert answer["across"]["truncated"] == [{"field": "across.citers", "total": 5, "offset": 0, "returned": 2,
                                              "next_offset": 2}], answer["across"]
    paged = bounded(stamped(a_brief(), "merged", citers=400), 48000, listed="across.citers", offset=10)
    citers = paged["across"]["citers"]
    assert citers and citers[0] == foreign_citer(10), citers[:1]
    assert paged["bounds"]["truncated"] == [] and paged["node"]["text"] == LONG, paged["bounds"]
    assert paged["across"]["truncated"][0]["next_offset"] == 10 + len(citers), paged["across"]
    assert stamp_of(paged) <= CEILING - 48000, stamp_of(paged)
    listed = bounded(stamped(a_brief(), "merged", citers=400), 48000, listed="cites", offset=1)
    assert listed["cites"] == scoped_in(a_brief()["cites"][1:], PART), listed["cites"]
    assert stamp_of(listed) <= CEILING - 48000 and listed["across"]["citers"][0] == foreign_citer(0) and \
        listed["across"]["truncated"][0]["offset"] == 0, listed["across"]


def test_ac574_a_stamp_past_its_share_is_never_cut_but_in_across_and_is_never_refused():
    """The stamp's fields but `across` are never cut: a `knowledge_base` larger than the share empties `across`, with
    its record, and the answer is served, its content cut as a clone's; a stamp counts for no `E-MCP-BOUND`."""
    wide = {"parts": [{**KNOWLEDGE_BASE["parts"][0], "scope": f"part{index}"} for index in range(5)],
            "sha256": "d" * 64}
    answer = bounded(stamped(a_brief(), "merged", citers=3, knowledge_base=wide), 48000)
    assert answer["knowledge_base"] == wide and answer["across"]["citers"] == [], answer["across"]
    assert answer["across"]["truncated"] == [{"field": "across.citers", "total": 3, "offset": 0, "returned": 0,
                                              "next_offset": 0}], answer["across"]
    assert stamp_of(answer) > CEILING - 48000, stamp_of(answer)
    clone = bounded(stamped(a_brief(), "clone"), 4096)
    over = bounded(stamped(a_brief(), "merged", citers=3, knowledge_base=wide), 4096)
    assert measured_form(over) == measured_form(clone)
    small = a_brief(text="Short.\n", cites=0)
    padded = {"parts": [], "padding": "x" * 5000}
    served = bounded(stamped(small, "import", knowledge_base=padded), 4096)
    assert measured(served) < 4096 < len(canonical(served)), "the stamp must pass the bound the content keeps"
    assert served["bounds"]["truncated"] == [] and served["knowledge_base"] == padded, served["bounds"]


def test_e_mcp_bound_names_the_size_less_the_stamp():
    """`E-MCP-BOUND` names the size of the emptied answer less its stamp, in the measured form: a table row whose line
    passes the bound."""
    from tessr.foundation.errors import TesseraError

    row = {**a_brief(text="| Wide | " + "cell " * 1000 + "|\n", cites=0),
           "cited_by": [{"registry": "dec", "citers": []}]}
    row["node"] = {**row["node"], "table_header": {"lines": [1, 2], "text": "| Term | Meaning |\n|---|---|\n"}}
    payload = stamped(row, "import")
    with pytest.raises(TesseraError) as raised:
        bounded(payload, 4096)
    emptied = {**row, "bounds": {"max_results": 100, "max_bytes": 4096, "truncated": []}}
    assert raised.value.to_json()["found"] == f"{measured(emptied)} bytes", raised.value.to_json()


def test_an_answer_whose_emptied_content_is_exactly_max_bytes_is_served():
    """The bound is inclusive: emptied content of exactly `max_bytes` bytes is served, one byte more is refused."""
    from tessr.foundation.errors import TesseraError

    row = {**a_brief(text="| Wide | cell |\n", cites=0), "cited_by": [{"registry": "dec", "citers": []}]}
    row["node"] = {**row["node"], "table_header": {"lines": [1, 2], "text": "| Term | Meaning |\n|---|---|\n"}}
    emptied = {**row, "bounds": {"max_results": 100, "max_bytes": 4096, "truncated": []}}
    row["node"]["title"] += "x" * (4096 - measured(emptied))
    served = bounded(stamped(row, "import"), 4096)
    assert measured(served) == 4096 and served["bounds"]["truncated"] == [], counted(served)
    row["node"]["title"] += "x"
    with pytest.raises(TesseraError) as raised:
        bounded(stamped(row, "import"), 4096)
    assert raised.value.to_json()["found"] == "4097 bytes", raised.value.to_json()


def test_finds_outer_bound_counts_the_answer_less_its_stamp(monkeypatch):
    """`find` bounds its own answer by the door's `max_bytes` as the engine bounds the rest (ADR-12.2): its last hits
    are left out until the answer less its stamp fits, so a `knowledge_base` of 2 000 bytes leaves out no hit a clone
    keeps."""
    from tessr.citations import find as finder
    from tessr.engine import bounds as bounding, service

    hits = [{"address": f"DEC-{number}", "text": "x" * 480} for number in range(12)]
    monkeypatch.setattr(finder, "parsed", lambda *_: finder.Query(row={"registry": "dec"}))
    monkeypatch.setattr(finder, "find", lambda query, source, rows: {
        "hits": hits[:query.max_results], "bounds": {"max_results": query.max_results, "max_bytes": 12000,
                                                     "truncated": []}})
    rows = [{"registry": "dec"}]

    def found(stamp: dict) -> dict:
        return service.find_answer({"bounds": {"max_results": 100, "max_bytes": 4096}}, [], "", None,
                                   lambda: rows, lambda: stamp, None, bounding.BARE)

    clone = found({"coordinate": "e" * 40, "fetched": None})
    imported = found({"coordinate": "e" * 40, "knowledge_base": {"padding": "x" * 2000}})
    assert 0 < len(clone["hits"]) < 12 and counted(clone) <= 4096, (len(clone["hits"]), counted(clone))
    assert imported["hits"] == clone["hits"] and imported["bounds"] == clone["bounds"], \
        (len(imported["hits"]), len(clone["hits"]))
