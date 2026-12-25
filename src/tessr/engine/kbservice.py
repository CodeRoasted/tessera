"""The engine's service over a knowledge folder (ADR-30.2.6, 2.7, ADR-38): what `Service` is over a clone, for the
rows an imported Knowledge base serves. It reads no git, starts no process, fetches nothing and writes nothing but its
import cache; the folder is never written.

- **Imported at start, merged.** The folder's `*.kb.zip` files, in the order of their names' bytes, are merged by the
  code `tessr kb merge` runs (`merge.served`): each read whole, each part verified against the trust file's pinned
  keys and held to its `not_before`, then the parts merged and their foreign citations bound. What the merge refuses is
  left out, a file or one part of a merged file, and the rest merged again; each is named, with its code, in every
  answer's `knowledge_base.refused`. The import runs beside the first requests: the door's admission and the engine's
  own state answer without it, every other row waits for it.
- **Parts.** A folder of one file is a merge of one part, and answers as that file served alone. With several parts
  an argument names its part by scope, `<scope>::<argument>`, or bare resolves in the one part that declares it, or in
  the trust file's `home` part; declared by several it is refused `E-KB-AMBIGUOUS` with its scoped candidates, and a
  scope no part has is refused `E-KB-NO-PART` (ADR-38.2.4). Every answer about a node of part P is P's answer served
  alone, every Address of P in it scoped, beside `across`, what the other parts add (ADR-38.2.5): `citers`, the foreign
  citations bound to it; `bindings`, its own foreign citations' verdicts at the merge; `also`, the other parts that
  declare an argument the home part answered.
- **The cache** holds what the import built under one key, the SHA-256 over the engine's build, the trust file's bytes
  and each file's name and SHA-256 in name order. With the key unchanged a start loads it instead of inflating,
  verifying, merging and parsing again. It holds no state: deleting it changes no answer.
- **Read-only.** Every row but those `SERVED` names is refused `E-KB-READONLY` before anything runs.
- **Every answer is stamped with its parts** (`knowledge_base`): the merge's identity, and the parts it read.

A trust file that cannot be read as one refuses every row that reads the base, `E-KB-TRUST`: nothing is served."""

from __future__ import annotations

import hashlib
import marshal
import os
import sys
import threading
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

from ..citations import brief as briefing, find as finder, hints, navigation
from ..citations.citations import foreign_line
from ..config.config import McpPolicy
from ..documents import address as grammar
from ..foundation import notes
from ..foundation.errors import TesseraError, fail, operand, sent
from ..foundation.runtime import Runtime, read_bytes, write_atomic
from ..foundation.scope import SCOPE_NAME
from ..foundation.walk import TEXT, Folder, Misplaced, given, inside, read
from .. import product_version
from ..foundation.wire import build_digest, canonical_json
from ..kb import kbfolder as folders, merge as merging, trust as trusting
from ..kb.container import read_any
from ..kb.verify import signature_path
from .bounds import ADDRESS_KEYS, SHAPED, Measure
from .connections import capacity
from .imported import ABSENT, Imported, Part, absent, absent_registry, part as read_part
from .kbfind import Found
from .kbtrust import mcp_policy
from .service import brief_shaped, brief_usage, find_answer, fitted_find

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
TRUSTED = "trusted"
AMBIGUOUS = "E-KB-AMBIGUOUS"
NO_PART = "E-KB-NO-PART"
BOUND = (merging.VERIFIED, merging.IDENTICAL)
"""The verdicts at the merge that bind a foreign Citation to its target (ADR-38.2.3): `across.citers` lists those."""


def version_key(version: str) -> tuple[int, ...]:
    """A product version's leading numbers (`0.1.0.dev0` is `(0, 1, 0)`), for telling a newer Tessera from this one."""
    numbers: list[int] = []
    for piece in version.split("."):
        if not piece.isdigit():
            break
        numbers.append(int(piece))
    return tuple(numbers)


def split(argument: str) -> tuple[str | None, str]:
    """`<scope>::<rest>` as its scope and the rest; any other argument as None and itself."""
    scope, separator, rest = argument.partition("::")
    if separator and SCOPE_NAME.match(scope):
        return scope, rest
    return None, argument


def _by_bytes(text: str) -> bytes:
    return text.encode("utf-8")


@dataclass(frozen=True)
class Serving:
    """One part served: the file it was read from, its publisher, the scope it holds in the merge and the one it was
    exported as, and its stored judgement (`graph`) with `find`'s source over it."""

    file: str
    publisher: str
    scope: str
    exported_as: str
    graph: Imported
    source: Found

    def scoped(self, address: str) -> str:
        return f"{self.scope}::{address}"


class Served:
    """What one import built: the parts it serves, in the order of their scopes' bytes, each with its file's name and
    its publisher; the files and parts it left out, each with its code; the merge's record (`merge`: its `sha256`,
    `identity`, `merger_version` and `home`), None when no part is served; and the foreign citations' lines at the
    merge (`bindings`)."""

    def __init__(self, parts: list[tuple[str, str, str, str, Part]], refused: list[dict[str, str]],
                 merge: dict[str, Any] | None, bindings: list[dict[str, Any]]):
        self.parts: list[Serving] = []
        for file, publisher, scope, exported_as, held in parts:
            graph = Imported(held)
            self.parts.append(Serving(file, publisher, scope, exported_as, graph, Found(graph)))
        self.by_scope = {serving.scope: serving for serving in self.parts}
        if len(self.parts) > 1:
            for serving in self.parts:
                serving.graph.scope_written = serving.scope
        self.refused = refused
        self.merge = merge
        self.bindings = bindings
        self.several = len(self.parts) > 1
        self.citers: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.cited: dict[str, list[dict[str, Any]]] = {}
        for line in bindings:
            self.cited.setdefault(line["part"], []).append(line)
            if line["verdict"] in BOUND:
                self.citers.setdefault((line["target"], line["to"]), []).append(line)

    @property
    def home(self) -> str | None:
        return self.merge["home"] if self.merge is not None else None


def _ambiguous(argument: str, candidates: list[str], what: str) -> TesseraError:
    """`E-KB-AMBIGUOUS` (ADR-38.2.4): `argument` declared by several parts, its candidates `<scope>::<argument>` in the
    order of scope bytes, with no title and no state, so the bytes are the same whatever each part shows."""
    return fail(AMBIGUOUS, argument, f"{argument} is {what} several parts of this knowledge base declare, so it names "
                "none of them alone", "a scoped argument, <scope>::" + argument, ", ".join(candidates),
                "ask again with one of: " + ", ".join(candidates))


def _no_part(scope: str, scopes: list[str]) -> TesseraError:
    """`E-KB-NO-PART` (ADR-38.2.4): a scope no part has, naming the parts' scopes."""
    return fail(NO_PART, scope, f"no part of this knowledge base has the scope {scope}", "the scope of a part, one of "
                + ", ".join(scopes), sent(scope), "name a part by its scope: " + ", ".join(scopes))


def _declares_address(graph: Imported, argument: str) -> bool:
    shaped = SHAPED.match(argument)
    return shaped is not None and graph.declares(shaped.group(1))


def _holds_name(graph: Imported, argument: str) -> bool:
    """Whether the part's file holds the name `argument` as a brief reads one (`Imported.resolution`): a refusal it
    stores for it counts, `E-KB-ABSENT` alone does not."""
    try:
        graph.resolution(argument)
    except TesseraError as refusal:
        return refusal.is_list or refusal.diagnostics[0].code != ABSENT
    return True


def _declares_term(graph: Imported, argument: str) -> bool:
    """Whether the part declares a brief's argument: an Address by its prefix, any other text as a name it holds."""
    if SHAPED.match(argument):
        return _declares_address(graph, argument)
    return _holds_name(graph, argument)


def _declares_key(graph: Imported, key: str) -> bool:
    return key in graph.registries


def _declares_find(graph: Imported, key: str) -> bool:
    return key in graph.registries or key in graph.by_prefix


def _elsewhere(served: Served, serving: Serving, item: dict[str, Any]) -> bool:
    """Whether `item` is a part's unresolved Address of a prefix it does not declare and another part does: that part
    answers the span, and the one that does not declare it has nothing to say of it."""
    shaped = SHAPED.match(item["span"])
    return item["class"] == notes.UNRESOLVED and shaped is not None and not serving.graph.declares(shaped.group(1)) \
        and any(other.graph.declares(shaped.group(1)) for other in served.parts if other is not serving)


def _summed(parts: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """The rows of one query's stages over several parts, each part's rows in the same order and with the same filters:
    each count the sum of the parts' counts, a count by name (`by_state`, `per_word`) summed name by name, in the
    first part's order of its names, then any name another part adds."""
    out = []
    for rows in zip(*parts):
        row = dict(rows[0])
        for other in rows[1:]:
            for name, value in other.items():
                if isinstance(value, dict):
                    row[name] = {**row[name], **{key: row[name].get(key, 0) + count for key, count in value.items()}}
                elif isinstance(value, int) and not isinstance(value, bool) and name != "stage":
                    row[name] += value
        out.append(row)
    return out


def part_measure(serving: Serving) -> Measure:
    """The measured form of an answer about `serving`'s part as its file alone writes it, bare (ADR-12.2)."""
    names = {serving.scope: serving.exported_as} if serving.exported_as is not None else {}
    return Measure(serving.exported_as, serving.graph.declares, names)


def scoped(value: Any, serving: Serving) -> Any:
    """`value`, an answer about `serving`'s part, with every Address of that part under `ADDRESS_KEYS` written
    `<scope>::<Address>` (ADR-38.2.4); an Address already scoped, a foreign one as its part wrote it, is kept."""
    if isinstance(value, dict):
        return {key: (serving.scoped(item) if key in ADDRESS_KEYS and isinstance(item, str) and "::" not in item
                      and _declares_address(serving.graph, item) else scoped(item, serving))
                for key, item in value.items()}
    if isinstance(value, list):
        return [scoped(item, serving) for item in value]
    return value


class KnowledgeService:
    default_tree = DEFAULT_TREE

    def __init__(self, folder: Path, environ: dict[str, str] | None = None, opened: Folder | None = None,
                 cache: Folder | None = None):
        """`opened`, `cache`: `folder` and its cache folder as the engine's process opened and judged them, held for as long
        as it runs: the files are read from there, and no other folder takes the inode. With none, `folder` is one that a
        person named, open for the import alone."""
        environ = dict(os.environ) if environ is None else environ
        self.folder = folder
        self.opened = opened
        self.worktree = folder
        self.runtime = Runtime.at(folders.cache_dir(folder, environ), folders.resolved(folder), cache)
        self.limit = capacity()
        self.lost: Callable[[], None] = lambda: None
        self._lock = threading.Lock()
        self._loaded = threading.Event()
        self._served: Served | None = None
        self._refusal: TesseraError | None = None
        self._trust: trusting.Trust | None = None
        self._trust_bytes_read: bytes = b""
        self._inputs: list[tuple[str, bytes, bytes | None]] = []
        self._links: list[dict[str, str]] = []
        self.cache_hit = False

    # -- the import ------------------------------------------------------------------------------------------------

    def start(self) -> None:
        """The import, run once beside the engine's first requests."""
        threading.Thread(target=self.load, daemon=True).start()

    def load(self) -> None:
        try:
            self._served = self._import()
        except TesseraError as refusal:
            refusal.__traceback__ = refusal.__context__ = None  # they keep open each folder that the import met
            self._refusal = refusal
        finally:
            self._loaded.set()

    def _held(self) -> Folder:
        return self.opened if self.opened is not None else folders.entered(self.folder)

    def _trust_bytes(self) -> bytes | None:
        try:
            return read(inside(self._held(), folders.TRUST_FILE, TEXT))
        except Misplaced as refusal:
            raise self.restarted(refusal) from None
        except FileNotFoundError:
            return None

    def restarted(self, refusal: TesseraError) -> TesseraError:
        """`refusal`, raised by this folder's import, its `next:` ended with the restart: the engine reads the folder
        once, when it starts, so a fix takes effect once that engine is stopped (ADR-30.2.6, AC-581). The folder is
        named as `--kb` names it, absolute, so the line runs as printed from any directory, a clone's included."""
        folder = operand(Path(os.path.abspath(self.folder)).as_posix())
        tail = f", then stop the folder's engine: tessr system engine stop --kb {folder}"
        restated = [replace(diagnostic, next=diagnostic.next + tail) for diagnostic in refusal.diagnostics]
        return TesseraError(restated if refusal.is_list else restated[0], refusal.extra, refusal.listing)

    def _trust_file(self) -> tuple[trusting.Trust, bytes]:
        """The folder's trust file, read and parsed, with its bytes. A folder that holds no trust file pins no key and
        trusts no file, so it could serve none: it is refused `E-KB-TRUST` at the trust file's path, as one that
        cannot be read is, and as a line the trust file's schema refuses is, each `next:` naming the restart."""
        location = (self.folder / folders.TRUST_FILE).as_posix()
        try:
            trust_bytes = self._trust_bytes()
        except OSError as cause:
            raise self.restarted(fail("E-KB-TRUST", location, "the trust file cannot be read", "a readable trust.toml",
                                      cause.strerror or type(cause).__name__, "make the trust file readable")) from None
        if trust_bytes is None:
            raise self.restarted(fail("E-KB-TRUST", location, "the knowledge folder holds no trust file, so no key is "
                                      "pinned and no file is trusted", "a trust.toml", "no file",
                                      "place the deployment's trust file there"))
        try:
            return trusting.load(trust_bytes, location), trust_bytes
        except TesseraError as refusal:
            raise self.restarted(refusal) from None

    def _import(self) -> Served:
        """The folder's trust file (`_trust_file`), then its files (`_read`)."""
        trust, trust_bytes = self._trust_file()
        self._trust = trust
        self._trust_bytes_read = trust_bytes
        self._read(self._held())
        return self._beside_links(self._built(trust, trust_bytes, self._inputs))

    def _read(self, held: Folder) -> None:
        """The files of the open folder and their signatures (`_inputs`), less each file that is a link of a git working tree
        or whose signature is one (`_links`)."""
        try:
            names = folders.names(held)
        except Misplaced as refusal:
            raise self.restarted(refusal) from None
        for name in names:
            try:
                data = folders.file(held, name)
                if data is not None:
                    self._inputs.append((name, data, self._signature(lambda: folders.signature(held, name))))
            except Misplaced as refusal:
                self._links.append({"file": name, "code": refusal.diagnostics[0].code})

    def _beside_links(self, served: Served) -> Served:
        """`served`, the files left out for a link named among those it refused, in the order of their names' bytes."""
        served.refused = sorted([*served.refused, *self._links], key=lambda item: os.fsencode(item["file"]))
        return served

    @staticmethod
    def _signature(read: Callable[[], bytes | None]) -> bytes | None:
        try:
            return read()
        except OSError:
            return None

    def _built(self, trust: trusting.Trust, trust_bytes: bytes, files: list[tuple[str, bytes, bytes | None]]
               ) -> Served:
        """What the files build, each its name, its bytes and its signature's, from the cache when its key is
        theirs: the merge `tessr kb merge` writes of them, less what it leaves out (`merge.served`)."""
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
        held, _ = self._composed(trust, files)
        self._cache(key, *held)
        return Served(*held)

    @staticmethod
    def _composed(trust: trusting.Trust, files: list[tuple[str, bytes, bytes | None]]
                  ) -> tuple[tuple[list[tuple[str, str, str, str, Part]], list[dict[str, str]], dict[str, Any] | None,
                                   list[dict[str, Any]]], list[merging.Left]]:
        """What `Served` is built of for `files` under `trust`, the merge `tessr kb merge` writes of them less what it
        leaves out (`merge.served`), and what it left out. Over one file, `identity` is that file's own content
        identity, as `tessr kb verify` prints it; over several, the merge's."""
        done, left = merging.served(trust, files)
        refused = [item.item() for item in left]
        if done is None:
            return ([], refused, None, []), left
        alone = files[0] if len(files) == 1 else None
        record = {"sha256": hashlib.sha256(alone[1]).hexdigest() if alone else None,
                  "identity": read_any(alone[1], alone[0]).identity if alone else done.identity,
                  "merger_version": product_version(), "home": trust.home}
        return ([(placed.file, placed.publisher, placed.scope, placed.exported_as, read_part(placed.piece))
                 for placed in done.parts], refused, record, done.bindings), left

    def _cached(self, key: str) -> Served | None:
        try:
            held = marshal.loads(read_bytes(self.runtime.dir / CACHE_FILE))
        except (OSError, ValueError, EOFError, TypeError):
            return None
        if not isinstance(held, dict) or held.get("key") != key:
            return None
        return Served([(file, publisher, scope, exported_as, Part(*fields))
                       for file, publisher, scope, exported_as, fields in held["parts"]],
                      held["refused"], held["merge"], held["bindings"])

    def _cache(self, key: str, parts: list[tuple[str, str, str, str, Part]], refused: list[dict[str, str]],
               record: dict[str, Any] | None, lines: list[dict[str, Any]]) -> None:
        held = {"key": key, "refused": refused, "merge": record, "bindings": lines,
                "parts": [(file, publisher, scope, exported_as,
                           (found.manifest, found.nodes, found.citations, found.text, found.identity))
                          for file, publisher, scope, exported_as, found in parts]}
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

    def measure(self) -> Measure:
        """The form `max_bytes` measures an answer in (ADR-12.2): over one part, its bare Addresses under the Scope it
        was exported as; over several, each Address scoped by a part's name counted under that part's own Scope."""
        served = self.served()
        names = {serving.scope: serving.exported_as for serving in served.parts if serving.exported_as is not None}
        if served.several or not served.parts:
            return Measure(names=names)
        return part_measure(served.parts[0])

    def _serving(self) -> Served:
        """What the import built, refused `E-KB-EMPTY` when it serves no part, naming each file the import refused
        with its code, or that the folder holds no file."""
        served = self.served()
        if not served.parts:
            codes = ", ".join(f"{item['file']} ({item['code']})" for item in served.refused)
            out = operand((self.folder.parent / merging.OUT).as_posix())
            raise self.restarted(fail(
                "E-KB-EMPTY", self.folder.as_posix(), "this knowledge folder serves no knowledge base file",
                "one knowledge base file its trust file admits", codes or "no *.kb.zip file",
                f"fix each file this merge refuses: tessr kb merge {operand(self.folder.as_posix())} --out {out}"
                if codes else "place a knowledge base file and its .sig in the folder"))
        return served

    def _route(self, argument: str, declares: Callable[[Imported, str], bool], what: str,
               missing: Callable[[str, Served], TesseraError]) -> tuple[Serving, str, list[str]]:
        """The part an argument names, the argument as that part reads it, and `also`, the other parts that declare
        it when the home part answers it (ADR-38.2.4): its scope's part; bare, the part that alone declares it, the
        home part when it declares it, else refused `E-KB-AMBIGUOUS` with its candidates, or `missing` when no part
        declares it. A scope no part has is refused `E-KB-NO-PART`."""
        served = self._serving()
        scope, rest = split(argument)
        if scope is not None:
            if scope not in served.by_scope:
                raise _no_part(scope, [serving.scope for serving in served.parts])
            return served.by_scope[scope], rest, []
        if not served.several:
            return served.parts[0], argument, []
        holding = [serving for serving in served.parts if declares(serving.graph, argument)]
        home = served.by_scope.get(served.home) if served.home is not None else None
        if home is not None and home in holding:
            return home, argument, [serving.scoped(argument) for serving in holding if serving is not home]
        if len(holding) == 1:
            return holding[0], argument, []
        if not holding:
            raise missing(argument, served)
        raise _ambiguous(argument, [serving.scoped(argument) for serving in holding], what)

    @staticmethod
    def _absent(argument: str, served: Served) -> TesseraError:
        return absent(argument)

    @staticmethod
    def _absent_registry(argument: str, served: Served) -> TesseraError:
        """`E-KB-ABSENT` for a Registry no part shows, naming every part's, scoped."""
        return absent_registry(argument, [{**row, "registry": serving.scoped(row["registry"])} for serving in served.parts
                                          for row in serving.graph.part.manifest["registries"]])

    def kb_import(self, path: Any, door: str | None) -> dict[str, Any]:
        """`POST /v1/kb/import` (`tessr kb import <file>`, the door's `import`): one file added to what the engine
        serves, under the folder's trust file, as if it stood in the folder, until the engine stops: merged again with
        the files served. `trusted` marks files of the folder alone, so a file imported by hand is verified by a
        pinned key. The folder is not written. A file the merge would leave out is refused with the code that leaves
        it out, and what was served stays served; the file already imported is answered again, so a request sent again
        after a lost answer imports nothing twice. `door`, the door that sent it, is not read: this engine answers each
        door alike."""
        if not isinstance(path, str) or not path:
            raise fail("E-CLI-USAGE", "path", "path names the knowledge base file to import", "a file's path",
                       canonical_json(path).decode("utf-8"), "send path as the file's path")
        entry = Path(path)
        try:
            data = given(entry)
        except OSError as cause:
            raise fail("E-KB-MEMBER", path, "the file cannot be read", "a knowledge base file",
                       cause.strerror or type(cause).__name__, "name the knowledge base file the export wrote") \
                from None
        signature = self._signature(lambda: given(signature_path(entry)))
        with self._lock:
            self.served()
            digest = hashlib.sha256(data).digest()
            known = next((name for name, held, _ in self._inputs if hashlib.sha256(held).digest() == digest), None)
            if known is None:
                name = self._hand_name(entry.name)
                inputs = [*self._inputs, (name, data, signature)]
                held, left = self._composed(self._unfoldered(self._trust, name), inputs)
                refusal = next((item.error for item in left if item.file == name), None)
                if refusal is not None:
                    raise refusal
                self._inputs, self._served, known = inputs, self._beside_links(Served(*held)), name
            served = self._served
            imported = [serving for serving in served.parts if serving.file == known]
        return {"imported": [self._part(serving) for serving in imported], "lasts": "until the engine stops",
                "next": f"put the file in {self.folder.as_posix()} to keep it",
                "coordinate": imported[0].graph.stamp["commit"] if imported else None,
                "knowledge_base": self.knowledge_base(imported)}

    def _hand_name(self, name: str) -> str:
        """The name a file imported by hand takes beside the folder's: its own, unless a file of the folder holds it."""
        taken = {held for held, _, _ in self._inputs}
        candidate, count = name, 1
        while candidate in taken:
            count += 1
            candidate = f"{name} ({count})"
        return candidate

    @staticmethod
    def _unfoldered(trust: trusting.Trust, name: str) -> trusting.Trust:
        """`trust` whose rule for `name` is not `trusted`: a file imported by hand does not stand in the folder, so
        `trusted` never vouches for it (ADR-30.2.7); its rename and `same_repository` stand."""
        return trust if name not in trust.files else replace(trust, files={
            key: replace(rules, trusted=False) if key == name else rules for key, rules in trust.files.items()})

    # -- stamps ----------------------------------------------------------------------------------------------------

    def _part(self, serving: Serving) -> dict[str, Any]:
        stamp = serving.graph.stamp
        return {"scope": serving.scope, "identity": serving.graph.part.identity, "commit": stamp["commit"],
                "committed": stamp["committed"], "fingerprint": stamp["identity"]["fingerprint"],
                "publisher": serving.publisher, "withholds": stamp["view"]["withholds"],
                "newer_tessera": version_key(stamp["tessera_version"]) > version_key(product_version())}

    def knowledge_base(self, read: list[Serving] | None = None) -> dict[str, Any]:
        """`knowledge_base` (ADR-38.2.5): the merge's `sha256`, `identity`, `merger_version` and `home`, the parts an
        answer read (`read`, every part by default), never the whole table, and every file or part the import
        refused."""
        served = self.served()
        merge = served.merge or {"sha256": None, "identity": None, "merger_version": None, "home": None}
        return {**merge, "parts": [self._part(serving) for serving in (served.parts if read is None else read)],
                "refused": served.refused}

    def _stamp(self, serving: Serving) -> dict[str, Any]:
        return {"coordinate": serving.graph.stamp["commit"], "knowledge_base": self.knowledge_base([serving])}

    def _at(self, serving: Serving) -> dict[str, Any]:
        """The stamp of an answer about the part's tree, its coordinate as a clone states a commit's."""
        return {"coordinate": {"tree": "commit", "commit": serving.graph.stamp["commit"]},
                "knowledge_base": self.knowledge_base([serving])}

    def _stamped(self, serving: Serving, answer: dict[str, Any]) -> dict[str, Any]:
        """A read's answer with the stamp its repository's answer carries, put back from the file's (ADR-30.2.1)."""
        graph = serving.graph
        return {**answer, **self._stamp(serving), "configuration": graph.stamp["configuration"],
                "ledger_digest": graph.stamp["ledger_digest"], "fetched": None}

    def _merged_at(self, served: Served) -> dict[str, Any]:
        """The stamp of an answer about no single part over several (`hint`, `kinds`): the merge's content identity
        (ADR-38.2.5), every part read."""
        return {"coordinate": served.merge["identity"], "knowledge_base": self.knowledge_base()}

    def tree(self, serving: Serving, label: Any) -> str:
        """The tree a request names, which over an import is the part's commit alone: `default`, that commit, the
        part's content identity or the merge's; any other, another part's commit among them, is refused `E-KB-TREE`,
        naming the commit."""
        commit = serving.graph.stamp["commit"]
        merge = self.served().merge
        if label in (None, DEFAULT_TREE, commit, serving.graph.part.identity) or (
                self.served().several and label == merge["identity"]):
            return commit
        raise fail("E-KB-TREE", str(label), "an imported knowledge base holds one tree, the commit it was exported "
                   f"at, {commit}", f"default, or {commit}", str(label), "leave tree out, or name that commit")

    @staticmethod
    def _merged_tree(served: Served, label: Any) -> None:
        """The tree an answer about no single part names over several parts: `default` or the merge's content identity;
        any other, a part's commit among them, is refused `E-KB-TREE` (ADR-38.2.5)."""
        identity = served.merge["identity"]
        if label in (None, DEFAULT_TREE, identity):
            return
        raise fail("E-KB-TREE", str(label), "this answer is about no single part of the merged knowledge base, which "
                   f"is stamped by its content identity, {identity}", f"default, or {identity}", str(label),
                   "leave tree out, or name the merge's content identity")

    def _local(self, serving: Serving, answer: dict[str, Any], across: dict[str, Any] | None = None) -> dict[str, Any]:
        """An answer about `serving`'s part as that part's file served alone would give it, scoped over several parts
        and given `across` (ADR-38.2.5)."""
        if not self.served().several:
            return answer
        out = scoped(answer, serving)
        if across is not None:
            out["across"] = across
        return out

    def _across(self, serving: Serving, address: str | None, also: list[str], citers: bool, bindings: bool
                ) -> dict[str, Any]:
        """What the other parts add about the node at `address` of `serving`'s part (ADR-38.2.5): `citers`, the
        foreign citations bound to it, `verified` or `verified-identical`, the latter with both commits, each with the
        citing Entry's `title`; `bindings`, each of its own foreign citations' verdict at the merge, with both commits
        and its target's `title`, None with no target; `also`, the other parts that declare the argument the home part
        answered. Each `title` is the one a brief of its node gives, and each item names the Entry of the node it
        names, `entry` (ADR-12.2): a binding's, its target's, None with no target."""
        served = self.served()
        out: dict[str, Any] = {}
        if citers:
            out["citers"] = self._across_citers(served, serving, address) if address is not None else []
        if bindings:
            out["bindings"] = self._across_bindings(served, serving, address) if address is not None else []
        out["also"] = also
        return out

    @staticmethod
    def _across_citers(served: Served, serving: Serving, address: str) -> list[dict[str, Any]]:
        out = []
        for (target, to), lines in sorted(served.citers.items()):
            if target != serving.scope or not (to == address or to.startswith(address + ".")):
                continue
            for line in lines:
                item = {"scope": line["part"], "address": f"{line['part']}::{line['root']}",
                        "entry": f"{line['part']}::{grammar.entry_of(line['root'])}",
                        "title": served.by_scope[line["part"]].graph.brief_title(line["root"]),
                        "cites": serving.scoped(to), "verdict": line["verdict"]}
                if line["verdict"] == merging.IDENTICAL:
                    item.update(cited_commit=line["cited_commit"], target_commit=line["target_commit"])
                out.append(item)
        return sorted(out, key=lambda item: (_by_bytes(item["scope"]), _by_bytes(item["address"]),
                                             _by_bytes(item["cites"])))

    @staticmethod
    def _across_bindings(served: Served, serving: Serving, address: str) -> list[dict[str, Any]]:
        graph = serving.graph
        node = graph.nodes[address]
        root = graph.roots[address]
        first, last = node["within"] if node["parent"] is not None else (0, float("inf"))
        written = {tuple(line["within"]): line["span"] for line in graph.foreign.get(root, [])}
        out = []
        for line in served.cited.get(serving.scope, []):
            if line["root"] != root or not first <= line["within"][0] < last:
                continue
            span = written[tuple(line["within"])]
            target = f"{line['target']}::{line['to']}" if line["target"] is not None else None
            out.append({"address": span if "::" in span else f"{line['scope']}::{span}", "scope": line["scope"],
                        "entry": grammar.entry_of(target) if target is not None else None,
                        "verdict": line["verdict"], "reason": line["reason"], "target": target,
                        "title": (served.by_scope[line["target"]].graph.brief_title(line["to"])
                                  if line["target"] is not None else None),
                        "cited_commit": line["cited_commit"], "target_commit": line["target_commit"]})
        return out

    # -- what the engine asks of every service ---------------------------------------------------------------------

    def begin_operation(self) -> None:
        return None

    def drop_index(self) -> bool:
        """A folder has no Derived index."""
        return False

    def coordinate(self) -> str | None:
        """The coordinate of what the engine serves: the one part's commit, or over several parts the merge's content
        identity; None before the import ends or when it serves no part."""
        served = self._served if self._loaded.is_set() else None
        if served is None or not served.parts:
            return None
        return served.merge["identity"] if served.several else served.parts[0].graph.stamp["commit"]

    def coordinate_read(self) -> str | None:
        return self.coordinate()

    def seen(self) -> list[Any]:
        return []

    def policy(self, client: str) -> McpPolicy:
        """The MCP door's bounds over the folder: its trust file's `[mcp]` table, with the keys and ranges of a
        clone's, else the door's defaults. A knowledge folder is imported for any MCP client (ADR-30.2.7). It reads
        the trust file alone and never waits for the import, so the door's handshake answers while the import runs
        (ADR-30.2.6, amended on 2026-12-16); a trust file that cannot be read refuses it as it refuses the import."""
        trust, _ = self._trust_file()
        try:
            return mcp_policy(trust, (self.folder / folders.TRUST_FILE).as_posix(), client)
        except TesseraError as refusal:
            raise self.restarted(refusal) from None

    def refuse_unserved(self, method: str, path: str) -> None:
        """Before anything runs: `E-KB-READONLY` for every row an imported Knowledge base does not serve."""
        if (method, path) in SERVED:
            return
        raise self.readonly(method, path)

    def readonly(self, method: str, path: str) -> TesseraError:
        """`E-KB-READONLY`, its `next:` naming the one part's repository, or over several parts `tessr status`, which
        names each."""
        judged = ("; each part was judged at its export, its verdict in tessr status" if (method, path) == CHECK
                  else "")
        served = self._served if self._loaded.is_set() else None
        repository = None
        if served is not None and len(served.parts) == 1:
            repository = served.parts[0].graph.stamp["identity"]["repository"]
        return fail("E-KB-READONLY", path, "this engine serves an imported knowledge base, which is read-only, and no "
                    f"repository is here{judged}", "a clone of the repository", self.folder.as_posix(),
                    f"run the command in a clone of {repository}" if repository
                    else "run the command in a clone of the part's repository; each part is named by: tessr status")

    # -- the rows served -------------------------------------------------------------------------------------------

    def status(self, refresh: Any = None) -> dict[str, Any]:
        """`tessr status` over an import: the mode, the folder, each part and each file or part the import refused."""
        served = self.served()
        parts = []
        for serving in served.parts:
            stamp = serving.graph.stamp
            parts.append({"file": serving.file, "scope": serving.scope, "scope_as_exported": serving.exported_as,
                          "publisher": serving.publisher, "repository": stamp["identity"]["repository"],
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

    @staticmethod
    def _kind_rows(serving: Serving) -> list[dict[str, Any]]:
        """Each Registry the part's manifest lists, as `kinds` gives it: less its Ledger, with `highest`, the last
        Address `list` gives of it, `null` where it gives none (ADR-12.2)."""
        return [{**{key: value for key, value in row.items() if key != "ledger"},
                 "highest": serving.graph.highest.get(row["registry"])}
                for row in serving.graph.part.manifest["registries"]]

    def kinds(self) -> dict[str, Any]:
        """`kinds`: the one part's registries; over several parts every part first, then every part's registries,
        each with its scope (ADR-38.2.5)."""
        served = self._serving()
        if not served.several:
            serving = served.parts[0]
            return {"registries": self._kind_rows(serving), "configuration": serving.graph.stamp["configuration"],
                    **self._stamp(serving)}
        parts = [{**self._part(serving), "exported_as": serving.exported_as,
                  "configuration": serving.graph.stamp["configuration"]} for serving in served.parts]
        rows = [{**row, "scope": serving.scope, "highest": serving.scoped(row["highest"]) if row["highest"] else None}
                for serving in served.parts for row in self._kind_rows(serving)]
        return {"parts": parts, "registries": rows, **self._merged_at(served)}

    def _entries(self, serving: Serving, key: str, offset: int) -> dict[str, Any]:
        graph = serving.graph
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
                **self._at(serving)}

    def _registry(self, key: str) -> tuple[Serving, str, list[str]]:
        return self._route(key, _declares_key, "a registry key", self._absent_registry)

    def list_entries(self, key: str, tree_label: Any, offset: int) -> dict[str, Any]:
        serving, bare, also = self._registry(key)
        self.tree(serving, tree_label)
        return self._local(serving, self._entries(serving, bare, offset), {"also": also})

    def registry_entries(self, key: str, tree_label: Any, offset: int, refresh: Any = None) -> dict[str, Any]:
        serving, bare, also = self._registry(key)
        self.tree(serving, tree_label)
        listed = self._entries(serving, bare, offset)
        kind = next(row for row in self._kind_rows(serving) if row["registry"] == bare)
        return self._local(serving, {**listed, "kind": kind, "ledger_digest": serving.graph.stamp["ledger_digest"]},
                           {"also": also})

    def _address(self, argument: str) -> tuple[Serving, str, list[str]]:
        return self._route(argument, _declares_address, "an address of a prefix", self._absent)

    def resolve(self, address: str, tree_label: Any, refresh: Any = None) -> dict[str, Any]:
        serving, bare, also = self._address(address)
        tree = self.tree(serving, tree_label)
        answer = self._stamped(serving, {**serving.graph.resolve(bare), "tree": tree})
        return self._local(serving, answer, {"also": also})

    def cites(self, address: str) -> dict[str, Any]:
        serving, bare, also = self._address(address)
        answer = {**serving.graph.node_cites(bare), **self._at(serving)}
        return self._local(serving, answer, self._across(serving, answer["address"], also, False, True))

    def citers(self, body: dict[str, Any], stamped: bool) -> dict[str, Any]:
        address = body.get("address")
        if not isinstance(address, str):
            raise fail("E-CLI-USAGE", "address", "over an imported knowledge base, citers reads an address",
                       "an address", canonical_json(address).decode("utf-8"), "send address")
        serving, bare, also = self._address(address)
        serving.graph.node(bare)
        units = body.get("units") if body.get("units") is not None else "utf-32"
        answer = {**navigation.citers(serving.graph, bare, bool(body.get("include_declaration", False)), units),
                  **self._at(serving)}
        return self._local(serving, answer, self._across(serving, bare, also, True, False))

    def hint(self, text: str, tree_label: Any) -> dict[str, Any]:
        """`POST /v1/hint` over an import (ADR-30.2.6): the engine's Prompt hint asking the part's lines, its title
        table computed from the roots the file shows (`Imported.titles`), so never partial; stamped as a clone stamps
        the tree it read, `fetched` null. Over several parts, each part's hint of the text, its items scoped, merged
        in the order of their spans (`_hint_merged`)."""
        served = self._serving()
        if not served.several:
            serving = served.parts[0]
            self.tree(serving, tree_label)
            graph = serving.graph
            return {**hints.hint(graph, text, graph.titles, scope=serving.scope), **self._at(serving), "fetched": None}
        self._merged_tree(served, tree_label)
        return {**self._hint_merged(served, text), **self._merged_at(served), "fetched": None}

    def _hint_merged(self, served: Served, text: str) -> dict[str, Any]:
        """The hint over several parts (ADR-38.2.4): each part's items of `text`, scoped, ordered by their spans' first
        occurrence, the scope's bytes breaking a tie, then fitted once by the note's cap. A span that several parts
        declare, a bare Address by its prefix or an exact name several parts hold, is one item of class `ambiguous`,
        with `candidates`, `<scope>::<span>` in the order of scope bytes, chosen by what each part declares, never by
        what it shows, and every item a part draws from it is dropped; when the home part declares it, the home part's
        item alone stands, with `also` naming the others. The answer stays whole. A span `<scope>::<span>` is read by
        that part as it reads the span alone, in any case (`hints.hint` with its scope), each of its items naming the
        span as written (ADR-30.2.6); of a scope no part has, an unresolved item naming it."""
        judged = hints.judged_text(text)
        if judged is None:
            return {"items": [], "not_shown": 0, "partial": False, "partial_reason": None, "missing": []}
        home = served.by_scope.get(served.home) if served.home is not None else None
        drawn = [(serving, item) for serving in served.parts
                 for item in hints.hint(serving.graph, judged, serving.graph.titles, scope=serving.scope)["items"]
                 if ("::" not in item["span"] or item["span"].startswith(f"{serving.scope}::"))
                 and not _elsewhere(served, serving, item)]
        named: dict[str, list[Serving]] = {}
        for serving, item in drawn:
            if item["class"] == notes.NAME and serving not in named.setdefault(item["span"], []):
                named[item["span"]].append(serving)

        def declaring(item: dict[str, Any]) -> list[Serving] | None:
            shaped = SHAPED.match(item["span"])
            if shaped is not None and item["class"] in (notes.ADDRESS, notes.UNRESOLVED):
                return [serving for serving in served.parts if serving.graph.declares(shaped.group(1))]
            return named.get(item["span"]) if item["class"] == notes.NAME else None

        spans: dict[str, list[Serving]] = {}
        for _, item in drawn:
            held = declaring(item)
            if held is not None and len(held) > 1:
                spans.setdefault(item["span"], held)
        found: list[tuple[int, str, dict[str, Any]]] = []
        for serving, item in drawn:
            held = spans.get(item["span"])
            if held is None:
                found.append((judged.find(item["span"]), serving.scope, scoped(item, serving)))
            elif home is not None and home in held and serving is home and declaring(item) is not None:
                found.append((judged.find(item["span"]), serving.scope,
                              {**scoped(item, serving), "also": [other.scoped(item["span"]) for other in held
                                                                 if other is not home]}))
        for span, held in spans.items():
            if home is None or home not in held:
                found.append((judged.find(span), "", {
                    "address": None, "entry": None, "title": None, "class": notes.AMBIGUOUS, "span": span, "why": None,
                    "superseded_by": [], "cut": False, "anchor": [],
                    "candidates": [serving.scoped(span) for serving in held]}))
        scopes = ", ".join(serving.scope for serving in served.parts)
        for start, end, scope, address in foreign_line(judged, []):
            if scope not in served.by_scope:
                span = judged[start:end]
                found.append((start, scope, {"address": span, "entry": None, "title": None, "class": notes.UNRESOLVED,
                                             "span": span, "why": f"no part of this knowledge base has the scope "
                                             f"{scope}: its parts are {scopes}", "superseded_by": [], "cut": False,
                                             "anchor": [], "highest": None}))
        items: dict[Any, dict[str, Any]] = {}
        for _, _, item in sorted(found, key=lambda held: (held[0], _by_bytes(held[1]))):
            items.setdefault(item["address"] if item["address"] is not None else ("span", item["span"]), item)
        shown, not_shown = notes.fitted(list(items.values()))
        return {"items": shown, "not_shown": not_shown, "partial": False, "partial_reason": None, "missing": []}

    def find(self, body: dict[str, Any]) -> dict[str, Any]:
        """`POST /v1/find` over an import (ADR-36.2.10, ADR-30.2.6): the engine's `find` over the roots and fields one
        part shows (`kbfind.Found`), the query read against the declarations of the registries its manifest lists, its
        rows as `kinds` answers them there, stamped as a clone stamps the tree it read, `fetched` null. A Registry
        argument that is one word, no Registry the file shows and no path it shows is refused `E-KB-ABSENT`, as `list`
        refuses it. Over several parts the Registry names its part (`_route`); a query with no Registry and words or a
        pattern searches every part's registries (`_find_every`), and one with neither lists them, each scoped."""
        served = self._serving()
        asked = body.get("registry")
        if served.several and not (isinstance(asked, str) and asked):
            self._merged_tree(served, body.get("tree"))
            first = served.parts[0]
            query = finder.parsed(body, [{"registry": serving.scoped(row["registry"]), "prefix": row["prefix"],
                                          "title": row["title"], "declared": row["declared"]}
                                         for serving in served.parts
                                         for row in serving.graph.part.manifest["registries"]],
                                  first.graph.slugs, first.source)
            rows = [{**row, "registry": serving.scoped(row["registry"]), "scope": serving.scope,
                     "highest": serving.scoped(row["highest"]) if row["highest"] else None,
                     "entries": serving.source.count(row["registry"])}
                    for serving in served.parts for row in self._kind_rows(serving)]
            if not query.every:
                return {"registries": rows, **self._merged_at(served), "fetched": None}
            return self._find_every(served, body, rows)
        serving, also = served.parts[0], []
        if isinstance(asked, str) and asked:
            serving, bare, also = self._route(asked, _declares_find, "a registry key", self._absent_registry)
            body = {**body, "registry": bare}
        graph = serving.graph
        self.tree(serving, body.get("tree"))
        source = serving.source
        shown = graph.part.manifest["registries"]
        asked = body.get("registry")
        if isinstance(asked, str) and asked and "," not in asked and not source.holds_path(asked) and not any(
                asked in (row["registry"], row["prefix"]) for row in shown):
            raise absent_registry(asked, shown)
        declarations = [{"registry": row["registry"], "prefix": row["prefix"], "title": row["title"],
                         "declared": row["declared"]} for row in shown]
        answer = find_answer(body, declarations, graph.slugs, source, lambda: self._kind_rows(serving),
                             lambda: {**self._at(serving), "configuration": graph.stamp["configuration"],
                                      "ledger_digest": graph.stamp["ledger_digest"], "fetched": None}, serving.scope,
                             part_measure(serving))
        out = self._local(serving, answer, {"also": also})
        if self.served().several and "hits" in out:
            out["hits"] = [{**hit, "registry": serving.scoped(hit["registry"])} for hit in out["hits"]]
        return out

    def _find_every(self, served: Served, body: dict[str, Any], registries: list[dict[str, Any]]) -> dict[str, Any]:
        """`find` with words or a pattern and no Registry over several parts (ADR-36.2.1, ADR-38.2.5): each part's
        registries searched as that part's file served alone searches them, each hit scored over its own part, then
        one list ranked by the count of words, then the score, then the parts' order and each part's Address order,
        so a part's hits keep among themselves the order the part gives alone. Each hit's `registry` and Addresses are
        scoped; the stages count every part; the answer carries the merged file's content identity. Under `plan`, every
        part's registries, scoped (`registries`), then the query's rows."""
        outer = body.get("bounds")
        runs = []
        for index, serving in enumerate(served.parts):
            declarations = [{"registry": row["registry"], "prefix": row["prefix"], "title": row["title"],
                             "declared": row["declared"]} for row in serving.graph.part.manifest["registries"]]
            query = finder.parsed(body, declarations, serving.graph.slugs, serving.source, serving.scope)
            if outer is not None:
                query = replace(query, max_results=min(query.max_results, outer["max_results"]))
            rows = self._kind_rows(serving)
            done, kept = finder.run(query, serving.source, rows)
            runs.append((index, serving, query, done, kept, rows))
        query = runs[0][2]
        stages = _summed([done.rows for *_, done, _, _ in runs])
        answer: dict[str, Any] = {"registry": None, "stages": stages,
                                  "total": {name: stages[-1][name] for name in ("entries", "parts", "passages")}}
        stamp = {**self._merged_at(served), "fetched": None}
        if query.plan:
            return {"registries": registries, **answer, **stamp}
        items: list[finder.Listed] = []
        origin: dict[int, Serving] = {}
        left_out, held_back = 0, None
        for index, serving, part_query, done, kept, rows in runs:
            listed, capped = finder.listed(part_query, done, kept, serving.source,
                                           {row["registry"]: row for row in rows})
            ranked = part_query.order == finder.RANK
            for item in listed:
                order = (*item.order[:2], index, *item.order[2:]) if ranked else (index, *item.order)
                items.append(replace(item, order=order, key=serving.scoped(item.key)))
                origin[id(item.entry)] = serving
            left_out += capped.left_out
            if capped.held_back is not None:
                order, key, number = capped.held_back
                merged = ((*order[:2], index, *order[2:]), serving.scoped(key), number)
                held_back = merged if held_back is None or merged[0] < held_back[0] else held_back
        items.sort(key=lambda item: item.order)
        answer.update(finder.page(query, items, finder.Capped(left_out, held_back),
                                  lambda item, hit: scoped(hit, origin[id(item.entry)])))
        if len(query.words) > 1 and not query.any and not any(done.found for *_, done, _, _ in runs):
            counts = ", ".join(f"{operand(word)} {count}" for word, count in stages[-1]["per_word"].items())
            answer["next"] = (f"no passage holds every word ({counts}); to keep a passage that holds one of them: "
                              f"{query.command(any=True)}")
        return fitted_find({**answer, **stamp}, outer, self.measure())

    def brief(self, argument: str, tree_label: Any, overlay: Any = None, short: bool = False, listed: Any = None,
              refresh: Any = None, offset: int | None = None, named: bool = False) -> dict[str, Any]:
        brief_usage(listed, short)
        serving, bare, also = self._route(argument, _declares_term, "an address or a name", self._absent)
        graph = serving.graph
        self.tree(serving, tree_label)
        answer = self._stamped(serving, briefing.compose(graph, bare, short))
        answer = {**brief_shaped(answer, listed, short, offset, graph.row_node), **self._at(serving)}
        names = next((row for row in graph.registries.values() if row.get("global")), None)
        if named and names is not None:
            answer = {**answer, "global": {"key": names["registry"], "prefixes": [names["prefix"]]}}
        if "resolved" in answer:
            answer["resolved"] = {**answer["resolved"], "argument": argument}
        address = answer["node"]["address"] if isinstance(answer.get("node"), dict) else None
        return self._local(serving, answer, self._across(serving, address, also, True, True))
