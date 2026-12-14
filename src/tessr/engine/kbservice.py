"""The engine's service over a knowledge folder (ADR-30.2.6, 2.7): what `Service` is over a clone, for the rows an
imported Knowledge base serves. It reads no git, starts no process, fetches nothing and writes nothing but its import
cache; the folder is never written.

- **Imported at start.** Every `*.kb.zip` of the folder, in the order of their names' bytes, is checked whole
  (`container.read`), held to the trust file's `not_before` and verified against its pinned keys (`trust.publisher`).
  A file refused is left out and named, with its code, in every answer's `knowledge_base.refused`. The import runs
  beside the first requests: the door's admission and the engine's own state answer without it, every other row
  waits for it.
- **One part.** A folder of one file is served as a merge of one part. This build does not serve a merge (ADR-38.2.4
  to 2.6 are not built): with two or more admitted files it serves none of them and names each `E-KB-MERGE`, so no
  answer looks whole, and a merged file, which `tessr kb merge` writes, is refused `E-KB-MERGE` by the reader of one
  repository's file (`container.read`).
- **The cache** holds what the import built under one key, the SHA-256 over the engine's build, the trust file's bytes
  and each file's name and SHA-256 in name order. With the key unchanged a start loads it instead of inflating,
  verifying and parsing again. It holds no state: deleting it changes no answer.
- **Read-only.** Every row but those `SERVED` names is refused `E-KB-READONLY` before anything runs.
- **Every answer is stamped with its parts** (`knowledge_base`), its `coordinate` the part's commit.

A trust file that cannot be read as one refuses every row that reads the base, `E-KB-TRUST`: nothing is served."""

from __future__ import annotations

import hashlib
import marshal
import os
import sys
import threading
from pathlib import Path
from typing import Any, Callable

from ..citations import brief as briefing, hints, navigation
from ..config.config import McpPolicy
from ..foundation.errors import TesseraError, fail, operand
from ..foundation.runtime import Runtime, read_bytes, write_atomic
from .. import product_version
from ..foundation.wire import build_digest, canonical_json
from ..kb import container, kbfolder as folders, trust as trusting
from ..kb.verify import signature_path
from .connections import capacity
from .imported import Imported, Part, absent_registry, part as read_part
from .kbfind import Found
from .kbtrust import mcp_policy
from .service import brief_shaped, brief_usage, find_answer

SERVED = frozenset({("GET", "/v1/status"), ("GET", "/v1/kinds"), ("POST", "/v1/list"), ("POST", "/v1/registry"),
                    ("POST", "/v1/resolve"), ("POST", "/v1/cites"), ("POST", "/v1/citers"), ("POST", "/v1/brief"),
                    ("POST", "/v1/hint"), ("POST", "/v1/find"), ("POST", "/v1/session"), ("GET", "/v1/door"), ("POST", "/v1/door/admit"),
                    ("GET", "/v1/engine"), ("POST", "/v1/kb/import"), ("POST", "/v1/door"), ("POST", "/v1/shutdown")})
"""The rows an engine over a knowledge folder serves (ADR-30.2.6); every other row of the endpoint table is refused
`E-KB-READONLY`."""
CHECK = ("POST", "/v1/check")
MODE = "knowledge-base"
DEFAULT_TREE = "default"
CACHE_FILE = "import.cache"
MERGE = "E-KB-MERGE"
NO_MERGE = "this engine does not serve a merge of several parts yet"
TRUSTED = "trusted"


def version_key(version: str) -> tuple[int, ...]:
    """A product version's leading numbers (`0.1.0.dev0` is `(0, 1, 0)`), for telling a newer Tessera from this one."""
    numbers: list[int] = []
    for piece in version.split("."):
        if not piece.isdigit():
            break
        numbers.append(int(piece))
    return tuple(numbers)


class Served:
    """What one import built: the parts it serves, each with its file's name and its publisher, and the files it
    refused, each with its code."""

    def __init__(self, parts: list[tuple[str, str, Part]], refused: list[dict[str, str]]):
        self.parts = parts
        self.refused = refused
        self.graphs = [Imported(held) for _, _, held in parts]
        self.sources = [Found(graph) for graph in self.graphs]


class KnowledgeService:
    default_tree = DEFAULT_TREE

    def __init__(self, folder: Path, environ: dict[str, str] | None = None):
        environ = dict(os.environ) if environ is None else environ
        self.folder = folder
        self.worktree = folder
        self.runtime = Runtime.at(folders.cache_dir(folder, environ), folders.resolved(folder))
        self.limit = capacity()
        self.lost: Callable[[], None] = lambda: None
        self._lock = threading.Lock()
        self._loaded = threading.Event()
        self._served: Served | None = None
        self._refusal: TesseraError | None = None
        self._trust: trusting.Trust | None = None
        self.cache_hit = False

    # -- the import ------------------------------------------------------------------------------------------------

    def start(self) -> None:
        """The import, run once beside the engine's first requests."""
        threading.Thread(target=self.load, daemon=True).start()

    def load(self) -> None:
        try:
            self._served = self._import()
        except TesseraError as refusal:
            self._refusal = refusal
        finally:
            self._loaded.set()

    def _trust_bytes(self) -> bytes | None:
        try:
            return read_bytes(self.folder / folders.TRUST_FILE)
        except FileNotFoundError:
            return None

    def _import(self) -> Served:
        """The folder's trust file, then its files. A folder that holds no trust file pins no key and trusts no file,
        so it could serve none: it is refused `E-KB-TRUST` at the trust file's path, as one that cannot be read is."""
        location = (self.folder / folders.TRUST_FILE).as_posix()
        try:
            trust_bytes = self._trust_bytes()
        except OSError as cause:
            raise fail("E-KB-TRUST", location, "the trust file cannot be read", "a readable trust.toml",
                       cause.strerror or type(cause).__name__, "make the trust file readable") from None
        if trust_bytes is None:
            raise fail("E-KB-TRUST", location, "the knowledge folder holds no trust file, so no key is pinned and no "
                       "file is trusted", "a trust.toml", "no file", "place the deployment's trust file there")
        trust = trusting.load(trust_bytes, location)
        self._trust = trust
        files = [(entry.name, read_bytes(entry), self._signature(entry)) for entry in folders.files(self.folder)]
        return self._built(trust, trust_bytes, files)

    @staticmethod
    def _signature(entry: Path) -> bytes | None:
        try:
            return read_bytes(signature_path(entry))
        except OSError:
            return None

    def _built(self, trust: trusting.Trust, trust_bytes: bytes, files: list[tuple[str, bytes, bytes | None]]
               ) -> Served:
        """What the folder's files build, each its name, its bytes and its signature's, from the cache when its key
        is theirs."""
        digest = hashlib.sha256()
        for piece in (build_digest().encode("ascii"), sys.version.encode("ascii"), trust_bytes):
            digest.update(len(piece).to_bytes(8, "big") + piece)
        for name, data, signature in files:
            for piece in (name.encode("utf-8", "surrogateescape"), hashlib.sha256(data).digest(),
                          hashlib.sha256(signature or b"").digest()):
                digest.update(len(piece).to_bytes(8, "big") + piece)
        key = digest.hexdigest()
        cached = self._cached(key)
        self.cache_hit = cached is not None
        if cached is not None:
            return cached
        parts: list[tuple[str, str, Part]] = []
        refused: list[dict[str, str]] = []
        bound = trust.max_load_bytes if trust.max_load_bytes is not None else container.DEFAULT_MAX_LOAD_BYTES
        for name, data, signature in files:
            try:
                held = container.read(data, name, bound)
                found = read_part(held)
                stale = trusting.stale(trust, found.stamp["committed"], name)
                if stale is not None:
                    raise stale
                publisher = trusting.publisher(trust, held.manifest_bytes, signature, found.stamp["scope"], name)
            except TesseraError as refusal:
                refused.append({"file": name, "code": refusal.diagnostics[0].code})
                continue
            parts.append((name, publisher, found))
        if len(parts) > 1:
            refused = sorted([*refused, *({"file": name, "code": MERGE} for name, _, _ in parts)],
                             key=lambda item: item["file"].encode("utf-8", "surrogateescape"))
            parts = []
        self._cache(key, parts, refused)
        return Served(parts, refused)

    def _cached(self, key: str) -> Served | None:
        try:
            held = marshal.loads(read_bytes(self.runtime.dir / CACHE_FILE))
        except (OSError, ValueError, EOFError, TypeError):
            return None
        if not isinstance(held, dict) or held.get("key") != key:
            return None
        return Served([(name, publisher, Part(*fields)) for name, publisher, fields in held["parts"]],
                      held["refused"])

    def _cache(self, key: str, parts: list[tuple[str, str, Part]], refused: list[dict[str, str]]) -> None:
        held = {"key": key, "refused": refused,
                "parts": [(name, publisher, (found.manifest, found.nodes, found.citations, found.text,
                                             found.identity, found.sha256)) for name, publisher, found in parts]}
        try:
            write_atomic(self.runtime.dir / CACHE_FILE, marshal.dumps(held))
        except OSError:
            pass

    def served(self) -> Served:
        """What the import built, waited for; the trust file's refusal when it could not be read as one."""
        self._loaded.wait()
        if self._refusal is not None:
            raise self._refusal
        return self._served

    def graph(self) -> Imported:
        """The one part served. A folder that serves none is refused `E-KB-EMPTY`, naming each file the import
        refused with its code, or that it holds no file."""
        served = self.served()
        if not served.graphs:
            codes = ", ".join(f"{item['file']} ({item['code']})" for item in served.refused)
            trust = operand((self.folder / folders.TRUST_FILE).as_posix())
            first = operand((self.folder / served.refused[0]["file"]).as_posix()) if codes else ""
            raise fail("E-KB-EMPTY", self.folder.as_posix(), "this knowledge folder serves no knowledge base file",
                       "one knowledge base file its trust file admits", codes or "no *.kb.zip file",
                       f"tessr kb verify {first} --trust {trust}" if codes
                       else "place a knowledge base file and its .sig in the folder")
        return served.graphs[0]

    def kb_import(self, path: Any) -> dict[str, Any]:
        """`POST /v1/kb/import` (`tessr kb import <file>`, the door's `import`): one file added to what the engine
        serves, under the folder's trust file, as if it stood in the folder, until the engine stops. `trusted` marks
        files of the folder alone, so a file imported by hand is verified by a pinned key. The folder is not written.
        A file that would be a second part is refused `E-KB-MERGE`, and what was served stays served; the file already
        served is answered again, so a request sent again after a lost answer imports nothing twice."""
        if not isinstance(path, str) or not path:
            raise fail("E-CLI-USAGE", "path", "path names the knowledge base file to import", "a file's path",
                       canonical_json(path).decode("utf-8"), "send path as the file's path")
        entry = Path(path)
        try:
            data = read_bytes(entry)
        except OSError as cause:
            raise fail("E-KB-MEMBER", path, "the file cannot be read", "a knowledge base file",
                       cause.strerror or type(cause).__name__, "name the knowledge base file the export wrote") \
                from None
        with self._lock:
            before = self.served()
            trust = self._trust
            held = container.read(data, entry.name, trust.max_load_bytes if trust.max_load_bytes is not None
                                  else container.DEFAULT_MAX_LOAD_BYTES)
            found = read_part(held)
            stale = trusting.stale(trust, found.stamp["committed"], entry.name)
            if stale is not None:
                raise stale
            publisher = trusting.publisher(trust, held.manifest_bytes, self._signature(entry), found.stamp["scope"],
                                           None)
            already = bool(before.parts) and before.parts[0][2].sha256 == found.sha256
            if before.parts and not already:
                raise fail(MERGE, path, f"{NO_MERGE}: this engine already serves {before.parts[0][0]}, and a second "
                           "file would be a second part", "one knowledge base file", f"{before.parts[0][0]} and "
                           f"{entry.name}", "start an engine over a knowledge folder that holds this file alone")
            if not already:
                self._served = Served([(entry.name, publisher, found)], before.refused)
            graph = self._served.graphs[0]
        return {"imported": [self._part(entry.name, publisher, graph)], "lasts": "until the engine stops",
                "next": f"put the file in {self.folder.as_posix()} to keep it", **self._stamp(graph)}

    # -- stamps ----------------------------------------------------------------------------------------------------

    def _part(self, name: str, publisher: str, graph: Imported) -> dict[str, Any]:
        stamp = graph.stamp
        return {"scope": stamp["scope"], "identity": graph.part.identity, "commit": stamp["commit"],
                "committed": stamp["committed"], "fingerprint": stamp["identity"]["fingerprint"],
                "publisher": publisher, "withholds": stamp["view"]["withholds"],
                "newer_tessera": version_key(stamp["tessera_version"]) > version_key(product_version())}

    def knowledge_base(self) -> dict[str, Any]:
        """`knowledge_base` (ADR-30.2.6): the parts an answer read, and every file the import refused."""
        served = self.served()
        return {"parts": [self._part(name, publisher, graph)
                          for (name, publisher, _), graph in zip(served.parts, served.graphs)],
                "refused": served.refused}

    def _stamp(self, graph: Imported) -> dict[str, Any]:
        return {"coordinate": graph.stamp["commit"], "knowledge_base": self.knowledge_base()}

    def _at(self, graph: Imported) -> dict[str, Any]:
        """The stamp of an answer about the part's tree, its coordinate as a clone states a commit's."""
        return {"coordinate": {"tree": "commit", "commit": graph.stamp["commit"]},
                "knowledge_base": self.knowledge_base()}

    def _stamped(self, graph: Imported, answer: dict[str, Any]) -> dict[str, Any]:
        """A read's answer with the stamp its repository's answer carries, put back from the file's (ADR-30.2.1)."""
        return {**answer, **self._stamp(graph), "configuration": graph.stamp["configuration"],
                "ledger_digest": graph.stamp["ledger_digest"], "fetched": None}

    def tree(self, graph: Imported, label: Any) -> str:
        """The tree a request names, which over an import is the part's commit alone: `default`, that commit, or the
        part's content identity; any other is refused `E-KB-TREE`, naming the commit."""
        commit = graph.stamp["commit"]
        if label in (None, DEFAULT_TREE, commit, graph.part.identity):
            return commit
        raise fail("E-KB-TREE", str(label), "an imported knowledge base holds one tree, the commit it was exported "
                   f"at, {commit}", f"default, or {commit}", str(label), "leave tree out, or name that commit")

    # -- what the engine asks of every service ---------------------------------------------------------------------

    def begin_operation(self) -> None:
        return None

    def coordinate(self) -> str | None:
        served = self._served if self._loaded.is_set() else None
        return served.graphs[0].stamp["commit"] if served is not None and served.graphs else None

    def coordinate_read(self) -> str | None:
        return self.coordinate()

    def seen(self) -> list[Any]:
        return []

    def policy(self, client: str) -> McpPolicy:
        """The MCP door's bounds over the folder: its trust file's `[mcp]` table, with the keys and ranges of a
        clone's, else the door's defaults. A knowledge folder is imported for any MCP client (ADR-30.2.7)."""
        self.served()
        return mcp_policy(self._trust, (self.folder / folders.TRUST_FILE).as_posix(), client)

    def refuse_unserved(self, method: str, path: str) -> None:
        """Before anything runs: `E-KB-READONLY` for every row an imported Knowledge base does not serve."""
        if (method, path) in SERVED:
            return
        raise self.readonly(method, path)

    def readonly(self, method: str, path: str) -> TesseraError:
        judged = ("; each part was judged at its export, its verdict in tessr status" if (method, path) == CHECK
                  else "")
        served = self._served if self._loaded.is_set() else None
        repository = None
        if served is not None and served.graphs:
            repository = served.graphs[0].stamp["identity"]["repository"]
        return fail("E-KB-READONLY", path, "this engine serves an imported knowledge base, which is read-only, and no "
                    f"repository is here{judged}", "a clone of the repository", self.folder.as_posix(),
                    f"run the command in a clone of {repository}" if repository
                    else "run the command in a clone of the part's repository; each part is named by: tessr status")

    # -- the rows served -------------------------------------------------------------------------------------------

    def status(self, refresh: Any = None) -> dict[str, Any]:
        """`tessr status` over an import: the mode, the folder, each part and each file the import refused."""
        served = self.served()
        parts = []
        for (name, publisher, _), graph in zip(served.parts, served.graphs):
            stamp = graph.stamp
            parts.append({"file": name, "scope": stamp["scope"], "scope_as_exported": stamp["scope"],
                          "publisher": publisher, "repository": stamp["identity"]["repository"],
                          "fingerprint": stamp["identity"]["fingerprint"], "commit": stamp["commit"],
                          "committed": stamp["committed"], "view": stamp["view"]["name"],
                          "withholds": stamp["view"]["withholds"]})
        return {"mode": MODE, "folder": self.folder.as_posix(), "parts": parts, "refused": served.refused,
                "coordinate": self.coordinate(), "knowledge_base": self.knowledge_base()}

    def session_asked(self) -> tuple[None, bool]:
        """`POST /v1/session` over an import: nothing is fetched (ADR-30.2.6)."""
        return None, False

    def brief_at(self, body: dict[str, Any]) -> dict[str, Any]:
        """A brief asked at a position of a file, an editor's request: no file of the repository is here."""
        raise self.readonly("POST", "/v1/brief")

    def _kind_rows(self, graph: Imported) -> list[dict[str, Any]]:
        return [{key: value for key, value in row.items() if key != "ledger"}
                for row in graph.part.manifest["registries"]]

    def kinds(self) -> dict[str, Any]:
        graph = self.graph()
        return {"registries": self._kind_rows(graph), "configuration": graph.stamp["configuration"],
                **self._stamp(graph)}

    def _entries(self, graph: Imported, key: str, offset: int) -> dict[str, Any]:
        if key not in graph.registries:
            raise absent_registry(key, graph.part.manifest["registries"])
        named = bool(graph.registries[key].get("global"))
        entries = []
        for node in graph.part.nodes:
            if node["registry"] != key or node["parent"] is not None:
                continue
            entry = {"address": node["address"], "title": node["title"], "state": node["state"],
                     "path": node["path"], "line": node["line"]}
            if named:
                entry["names"] = node.get("ended") or []
            entries.append(entry)
        return {"registry": key, "entries": entries[offset:], "configuration": graph.stamp["configuration"],
                **self._at(graph)}

    def list_entries(self, key: str, tree_label: Any, offset: int) -> dict[str, Any]:
        graph = self.graph()
        self.tree(graph, tree_label)
        return self._entries(graph, key, offset)

    def registry_entries(self, key: str, tree_label: Any, offset: int, refresh: Any = None) -> dict[str, Any]:
        graph = self.graph()
        self.tree(graph, tree_label)
        listed = self._entries(graph, key, offset)
        kind = next(row for row in self._kind_rows(graph) if row["registry"] == key)
        return {**listed, "kind": kind, "ledger_digest": graph.stamp["ledger_digest"]}

    def resolve(self, address: str, tree_label: Any, refresh: Any = None) -> dict[str, Any]:
        graph = self.graph()
        tree = self.tree(graph, tree_label)
        return self._stamped(graph, {**graph.resolve(address), "tree": tree})

    def cites(self, address: str) -> dict[str, Any]:
        graph = self.graph()
        return {**graph.node_cites(address), **self._at(graph)}

    def citers(self, body: dict[str, Any], stamped: bool) -> dict[str, Any]:
        graph = self.graph()
        address = body.get("address")
        if not isinstance(address, str):
            raise fail("E-CLI-USAGE", "address", "over an imported knowledge base, citers reads an address",
                       "an address", canonical_json(address).decode("utf-8"), "send address")
        graph.node(address)
        units = body.get("units") if body.get("units") is not None else "utf-32"
        return {**navigation.citers(graph, address, bool(body.get("include_declaration", False)), units),
                **self._at(graph)}

    def hint(self, text: str, tree_label: Any) -> dict[str, Any]:
        """`POST /v1/hint` over an import (ADR-30.2.6): the engine's Prompt hint asking the part's lines, its title
        table computed from the roots the file shows (`Imported.titles`), so never partial; stamped as a clone stamps
        the tree it read, `fetched` null."""
        graph = self.graph()
        self.tree(graph, tree_label)
        return {**hints.hint(graph, text, graph.titles), **self._at(graph), "fetched": None}

    def find(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/find` over an import (ADR-36.2.10, ADR-30.2.6): the engine's `find` over the roots and fields the
        part shows (`kbfind.Found`), the query read against the declarations of the registries the manifest lists,
        its rows as `kinds` answers them here, stamped as a clone stamps the tree it read, `fetched` null. A Registry
        argument that is one word, no Registry the file shows and no path it shows is refused `E-KB-ABSENT`, as `list`
        refuses it."""
        graph = self.graph()
        self.tree(graph, body.get("tree"))
        source = self.served().sources[0]
        shown = graph.part.manifest["registries"]
        asked = body.get("registry")
        if isinstance(asked, str) and asked and "," not in asked and not source.holds_path(asked) and not any(
                asked in (row["registry"], row["prefix"]) for row in shown):
            raise absent_registry(asked, shown)
        declarations = [{"registry": row["registry"], "prefix": row["prefix"], "title": row["title"],
                         "declared": row["declared"]} for row in shown]
        return find_answer(body, declarations, graph.slugs, source, lambda: self._kind_rows(graph),
                           lambda: {**self._at(graph), "configuration": graph.stamp["configuration"],
                                    "ledger_digest": graph.stamp["ledger_digest"], "fetched": None})

    def brief(self, argument: str, tree_label: Any, overlay: Any = None, short: bool = False, listed: Any = None,
              refresh: Any = None, offset: int | None = None, named: bool = False) -> dict[str, Any]:
        brief_usage(listed, short)
        graph = self.graph()
        self.tree(graph, tree_label)
        answer = self._stamped(graph, briefing.compose(graph, argument, short))
        answer = {**brief_shaped(answer, listed, short, offset, graph.row_node), **self._at(graph)}
        names = next((row for row in graph.registries.values() if row.get("global")), None)
        if named and names is not None:
            answer = {**answer, "global": {"key": names["registry"], "prefixes": [names["prefix"]]}}
        return answer
