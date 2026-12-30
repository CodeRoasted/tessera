"""`tessr ledger purge`: the second red button, which deletes the history of a registry no longer declared
and keeps, when the ledger granted a number, a floor per prefix it recorded, at or below which no later registry of
that prefix grants.

The plan lists the ledger ref, the registry's reset refs and every floor (`ls-remote`, then a fetch of objects
only: no ref, no `FETCH_HEAD`, no automatic maintenance), reads the clone's high-water mark, and writes nothing.
The apply recomputes the plan, refuses unless the registry's key is typed and the digest equals the recomputed
plan's, then deletes the ledger and reset refs and writes the floors in one atomic push: each deletion leased to the
head the plan read, each floor a child of the floor it replaces, never forced (local mode: one `update-ref --stdin`
transaction). It judges that push by its exit code and a read-back of every ref it touches, never by the push's report.
A floor ref at a prefix's name holding no floor commit of it refuses the purge that would write that prefix's floor;
any other purge plans and applies as without it, the ref no input of its plan or digest, and its notice printed
(ADR-13.2).

A purge frees no number: each `purged` line of a floor ends with the default-branch commit the purge read, and only
a move of the horizon to it or after it frees the numbers the floor holds (ADR-6.2, RUL-158); the landed purge's
`next:` names that route and the declaration that keeps the numbers taken."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

from ..config.config import GLOBAL_KEY, REGISTRIES_FILE, DesiredState, Registry, registries_at_many
from ..config.declare import PREFIX
from ..foundation import toml
from ..foundation.errors import TesseraError, command, fail, flagged, in_next, literal, sent
from ..config.declare import command as declaring
from ..foundation.gitio import Completed, Git, push_refusal
from ..foundation.runtime import Runtime
from ..registries.allocator import Allocator
from ..registries import ledger, moves
from ..registries.converge import cleared_counter, declaring_table
from ..registries.ledger import FETCHED_FLOOR_PREFIX, FETCHED_RESET_PREFIX, FLOOR_PREFIX, BuiltCommit, ref_epoch
from .reset import branch_moved, digest_of, pulling, read_back, remote_error, reset_prefix, unmoved, verified

GIT_NEEDS = ("tessr ledger purge needs git 2.34.1 or later, Tessera's floor: its fetch passes --no-auto-maintenance and "
             "--no-write-fetch-head")
KEY_SHAPE = re.compile(r"[a-z][a-z0-9-]{0,31}")


@dataclass(frozen=True)
class Request:
    """A purge of an undeclared registry's ledger."""

    registry: str


@dataclass(frozen=True)
class Plan:
    """The plan's response (`json`, digest included) and what the apply writes from it: each ref deleted with the
    value the plan read, and each floor written with the value it replaces."""

    json: dict[str, Any]
    deletes: tuple[tuple[str, str], ...]
    floors: tuple[tuple[str, str | None, BuiltCommit], ...]
    mark: str | None = None
    """The mark of the Registry that the plan read."""

    @property
    def digest(self) -> str:
        return self.json["digest"]


def _usage(location: str, message: str, expected: str, found: str, next_action: str) -> TesseraError:
    return fail("E-CLI-USAGE", location, message, expected, found, next_action)


def request_of(body: dict[str, Any]) -> Request:
    """The request a `POST /v1/purge` body names."""
    registry = body.get("registry")
    if registry is None:
        raise _usage("tessr ledger purge", "a purge names the registry no longer declared", "tessr ledger purge <registry>",
                     "no registry", "name the registry no longer declared by its key; to list the keys: tessr status")
    if not isinstance(registry, str):
        raise _no_key(registry)
    return Request(registry)


def _no_key(registry: object) -> TesseraError:
    return fail("E-MINT-REGISTRY", str(registry), "not a registry key", "a key of [a-z][a-z0-9-]{0,31}",
                sent(registry), "name the registry no longer declared by its key; to list the keys: tessr status")


class Purge:
    def __init__(self, git: Git, runtime: Runtime, state: DesiredState):
        self.git = git
        self.runtime = runtime
        self.state = state

    # -- reading ---------------------------------------------------------------------------------------------

    def _remote(self, request: Request) -> dict[str, str]:
        """The ledger ref, the reset refs and every floor where they live; in remote mode their objects are
        fetched, and no ref or file outside the object database is written."""
        key = request.registry
        alloc = ledger.ledger_ref(key)
        resets = reset_prefix(key)

        def wanted(name: str) -> bool:
            return (name == alloc or ref_epoch(resets, name) is not None
                    or (name.startswith(FLOOR_PREFIX) and PREFIX.fullmatch(name[len(FLOOR_PREFIX):]) is not None))

        if self.state.local_mode:
            found = {**self.git.refs(FLOOR_PREFIX), **self.git.refs(alloc), **self.git.refs(resets)}
            return {name: oid for name, oid in found.items() if wanted(name)}
        remote = self.state.remote
        patterns = [alloc, resets + "*", FLOOR_PREFIX + "*"]
        listed = self.git.run("ls-remote", "--refs", remote, *patterns)
        if listed.returncode != 0:
            raise remote_error(remote, "listing the ledger, reset and floor refs failed", listed)
        refs = {}
        for line in listed.lines:
            oid, _, name = line.partition("\t")
            if wanted(name):
                refs[name] = oid
        if refs:
            fetched = self.git.run("fetch", "--no-auto-maintenance", "--no-write-fetch-head", "--refmap=", remote,
                                   *sorted(refs))
            if fetched.returncode != 0:
                raise remote_error(remote, "fetching the ledger, reset and floor refs failed", fetched)
            moved = ledger.unheld(self.git, refs)
            if moved:
                raise fail("E-PURGE-MOVED", ", ".join(moved), "the remote refs moved while the plan read them",
                           "the commits ls-remote listed", "other commits after the fetch",
                           f"plan it again: {command('tessr ledger purge', [request.registry], '--plan')}")
        return refs

    def _stands(self, ref: str) -> bool:
        """Whether a ref of that name stands, listed with every other: a name that is no key reaches no git command before."""
        if self.state.local_mode:
            return ref in self.git.refs(ledger.REF_PREFIX)
        listed = self.git.run("ls-remote", "--refs", self.state.remote, f"{ledger.REF_PREFIX}*")
        if listed.returncode != 0:
            raise remote_error(self.state.remote, "listing the ledgers failed", listed)
        return any(line.partition("\t")[2] == ref for line in listed.lines)

    def _floors(self, refs: dict[str, str]) -> ledger.Floors:
        """The floor refs the plan listed, read (`ledger.read_floors`, ADR-13.2)."""
        return ledger.read_floors(self.git, refs, FLOOR_PREFIX)

    # -- the plan --------------------------------------------------------------------------------------------

    def plan(self, request: Request) -> Plan:
        key = request.registry
        if self.state.names is not None and key == self.state.names.key:
            raise fail("E-PURGE-DECLARED", "global", "a purge deletes only an undeclared registry's history",
                       f"the global registry {key} no longer declared on the default branch",
                       f"the global registry {key} declared",
                       "remove [global] from the configuration on the default branch first")
        if key in self.state.registries:
            raise fail("E-PURGE-DECLARED", f"registries.{key}", "a purge deletes only an undeclared registry's history",
                       f"registry {key} no longer declared on the default branch", f"registry {key} declared",
                       f"remove [registries.{key}] from the configuration on the default branch first, or reset it "
                       "and keep it declared")
        marks = ledger.ledger_marks(self.git, Allocator(self.git, self.runtime, self.state).marks())
        if KEY_SHAPE.fullmatch(key) is None and not self._stands(ledger.ledger_ref(key)):
            raise _no_key(key)
        refs = self._remote(request)
        listed = self._floors(refs)
        floors = listed.held
        read = self.state.coordinate
        body: dict[str, Any] = {
            "plan": True, "registry": key, "mode": "local" if self.state.local_mode else "remote",
            "remote": self.state.remote, "read": read, "ledger": None, "raises": None, "resets": [], "floors": [],
            "granted": None, "forgotten": [],
        }
        deletes: list[tuple[str, str]] = []
        written: list[tuple[str, str | None, BuiltCommit]] = []
        alloc = ledger.ledger_ref(key)
        prefix = reset_prefix(key)
        resets = []
        for name in sorted(name for name in refs if ref_epoch(prefix, name) is not None):
            found = ledger.read_head(self.git, refs[name])
            resets.append({"ref": name, "commit": refs[name], "counter": found.counter if found else None})
        mark = marks.get(key)
        if alloc not in refs:
            return self._noticed(self._raise(key, alloc, body, floors, resets, mark, read), listed)
        copied = ledger.copies(self.git, {key: refs[alloc]}).get(key)
        if copied is not None:
            raise Allocator(self.git, self.runtime, self.state).copy_refusal(copied)
        if KEY_SHAPE.fullmatch(key) is None:
            raise _no_key(key)
        head = ledger.require_head(self.git, key, refs[alloc], self.state.remote)
        granted = bool(self.git.has_parent(head.commit) or head.rows or resets
                       or (mark is not None and mark["ledger"] != head.commit))
        if granted and not head.prefixes:
            raise fail("E-PURGE-PREFIX", alloc,
                       "the ledger granted numbers and records no prefix, so its floor cannot be named",
                       "a ledger head with a prefixes record, or a ledger that granted no number",
                       f"a ledger at counter {head.counter} without one",
                       f"restore {declaring_table(key, head)} on the default branch and converge once, which "
                       f"records its prefix, then remove its declaration and plan the purge again: tessr ledger purge {key} "
                       "--plan")
        blocked = listed.refusal(head.prefixes) if granted else None
        if blocked is not None:
            raise blocked
        body["granted"] = granted
        undo = None
        body["ledger"] = {"ref": alloc, "head": head.commit, "counter": head.counter}
        body["resets"] = resets
        deletes.append((alloc, head.commit))
        deletes.extend((item["ref"], item["commit"]) for item in resets)
        if granted:
            counter = max([head.counter, *(item["counter"] for item in resets if item["counter"] is not None),
                           *([mark["counter"]] if mark else [])])
            behind, holding = ledger.behind(self.git, self.state.horizon), [counter]
            for recorded in head.prefixes:
                held = floors.get(recorded)
                top = max(counter, held.counter if held else counter)
                purged = (*(held.purged if held else ()), (key, head.commit, counter, read))
                built = ledger.build_floor(self.git, recorded, top, purged, held.commit if held else None)
                written.append((ledger.floor_ref(recorded), held.commit if held else None, built))
                body["floors"].append({"prefix": recorded, "ref": ledger.floor_ref(recorded), "counter": top,
                                       "parent": held.commit if held else None,
                                       "was": held.counter if held else None})
                read_now = ledger.Floor(built.commit, recorded, top, purged).in_force(behind)
                holding += [read_now.counter if read_now is not None else 0,
                            cleared_counter(self.git, self.state, recorded) or 0]
            undo = pulling(self.state) + ledger.way_back(key, head.commit, max(holding))
        shown = head.prefixes[-1] if head.prefixes else None
        body["forgotten"] = [{"id": f"{shown}-{row.number}", "number": row.number, "state": row.state,
                              "locator": row.locator} for row in head.rows]
        body["digest"] = digest_of(body)
        body["undo"] = undo
        return self._noticed(Plan(body, tuple(deletes), tuple(written), mark["ledger"] if mark else None), listed)

    @staticmethod
    def _noticed(plan: Plan, listed: ledger.Floors) -> Plan:
        """`plan`, its answer followed by the notice of each floor ref holding no floor commit of its prefix (ADR-13.2):
        added after the digest, so that such a ref is no input of the plan or of its digest. A plan that would write
        that prefix's floor is refused before it is made."""
        return replace(plan, json={**plan.json, **ledger.floor_notices(listed)})

    def _raise(self, key: str, alloc: str, body: dict[str, Any], floors: dict[str, ledger.Floor],
               resets: list[dict[str, Any]], mark: dict[str, Any] | None, read: Any) -> Plan:
        """The purge of a Registry whose Ledger is gone, whose floor this clone's high-water mark outruns (ADR-13.2, *A
        purge raises a floor its Registry's mark outruns*): with a floor carrying a `purged` line of `key` and a mark of
        `key` above every such line's counter, each such floor's child, its counter the greater of its own and the
        mark's, a line `<key>\t<the mark's head>\t<its counter>\t<read>` added, and the Registry's reset refs still
        held deleted; else refused `E-MINT-REGISTRY`, no Ledger of the Registry being held."""
        carrying = [floor for _, floor in sorted(floors.items()) if any(line[0] == key for line in floor.purged)]
        highest = max((line[2] for floor in carrying for line in floor.purged if line[0] == key), default=None)
        if highest is None or mark is None or mark["counter"] <= highest:
            raise fail("E-MINT-REGISTRY", key, "no ledger of this registry is held",
                       f"the ledger ref {alloc}", "no ref", "name a registry no longer declared; to list them: tessr status")
        counter = mark["counter"]
        written: list[tuple[str, str | None, BuiltCommit]] = []
        for held in carrying:
            top = max(held.counter, counter)
            purged = (*held.purged, (key, mark["ledger"], counter, read))
            written.append((ledger.floor_ref(held.prefix), held.commit,
                            ledger.build_floor(self.git, held.prefix, top, purged, held.commit)))
            body["floors"].append({"prefix": held.prefix, "ref": ledger.floor_ref(held.prefix), "counter": top,
                                   "parent": held.commit, "was": held.counter})
        body["raises"] = {"head": mark["ledger"], "counter": counter}
        body["granted"] = True
        body["resets"] = resets
        body["digest"] = digest_of(body)
        body["undo"] = None
        return Plan(body, tuple((item["ref"], item["commit"]) for item in resets), tuple(written), mark["ledger"])

    def route(self, key: str, prefix: str) -> str:
        """The landed purge's `next:` (ADR-6.2, restarting a Registry's numbers from 1): the move of the horizon to
        the commit the purge read, which frees the floor's numbers, then the declaration again; or the declaration
        alone, which keeps them taken. The declaration is the last one of `key` on the default branch's first-parent
        history: a directory registry is declared again with `tessr setup declare`; any other, a File registry or the
        Global registry, which no command declares, by restoring the table that commit's configuration holds, which
        `git show <C>:.tessera/registries.toml` prints."""
        commit, declared = last_declaration(self.git, str(self.state.coordinate), key)
        move = f"tessr setup horizon {self.state.coordinate}"
        if declared is not None and not declared.is_file:
            path = declared.path
            kept = f"declare it again: {command('mkdir -p', [path])} && {declaring(path, key, prefix)}"
        else:
            shown = commit if commit is not None else str(self.state.coordinate)
            kept = (f"restore the table declaring {key}, which this prints, and land it: git show "
                    f"{shown}:{REGISTRIES_FILE}")
        return (f"to number {in_next(prefix, 'its entries')} from 1 again, move the horizon and land that move before you declare it again: "
                f"{move}; to keep its numbers taken, {kept}")

    # -- the apply -------------------------------------------------------------------------------------------

    def apply(self, request: Request, confirm: str | None, digest: str | None) -> dict[str, Any]:
        name = request.registry
        again = (f"read the plan: {command('tessr ledger purge', [name], '--plan')}; then confirm it with its digest: "
                 f"{command('tessr ledger purge', [name], flagged('--confirm', name), '--digest <its digest>')}")
        if confirm != name:
            raise fail("E-PURGE-CONFIRM", "confirm", "a purge is applied only when the registry's key is typed",
                       literal(name), "no key" if confirm is None else literal(confirm), again)
        if digest is None:
            raise fail("E-PURGE-CONFIRM", "digest", "a purge is applied only with the digest of the plan it confirms",
                       "the digest tessr ledger purge --plan printed", "no digest", again)
        plan = self.plan(request)
        if digest != plan.digest:
            raise fail("E-PURGE-MOVED", name, "the plan changed since it was confirmed", f"digest {digest}",
                       plan.digest, f"plan it again, read it, and confirm the new digest: tessr ledger purge {name} --plan")
        for _, _, built in plan.floors:
            built.write(self.git)
        result = self.push(plan, plan.floors)
        expected = {ref: None for ref, _ in plan.deletes}
        expected.update({ref: built.commit for ref, _, built in plan.floors})
        before = {ref: old for ref, old in plan.deletes}
        before.update({ref: old for ref, old, _ in plan.floors})
        names = list(expected)
        back = read_back(self.git, self.state, names, "the purge")
        if result.returncode == 0 and back == expected:
            self._record(request, plan)
            floors = plan.json["floors"]
            return {"plan": False, "registry": name, "read": plan.json["read"],
                    "deleted": [ref for ref, _ in plan.deletes],
                    "floors": [{"prefix": built_ref[len(FLOOR_PREFIX):], "ref": built_ref, "commit": built.commit,
                                "counter": item["counter"]}
                               for (built_ref, _, built), item in zip(plan.floors, floors)],
                    "next": self.route(name, floors[-1]["prefix"]) if floors else None,
                    "undo": plan.json["undo"], "digest": plan.digest,
                    **({"floor_notices": plan.json["floor_notices"]} if "floor_notices" in plan.json else {})}
        raise self._lost(name, names, before, expected, result, back)

    def push(self, plan: Plan, floors: tuple[tuple[str, str | None, BuiltCommit], ...]) -> Completed:
        """Every ref in one transaction: an atomic push whose deletions are leased to the values the plan read and
        whose floors are fast-forwards, never forced, and which lands only while the default branch stands where the
        plan read it (`unmoved`); or in local mode one `update-ref --stdin` transaction that verifies the same
        (`verified`); refused `E-DRAFT-SHARED` in a drafting tree (`moves.guard_shared`)."""
        moves.guard_shared(self.git, "tessr ledger purge", self.state)
        if self.state.local_mode:
            lines = [verified(self.state), *(f"delete {ref} {old}\n" for ref, old in plan.deletes)]
            lines += [f"update {ref} {built.commit} {old}\n" if old else f"create {ref} {built.commit}\n"
                      for ref, old, built in floors]
            return self.git.run("update-ref", "--stdin", input_bytes="".join(lines).encode("utf-8", "surrogateescape"))
        leases = [f"--force-with-lease={ref}:{old}" for ref, old in plan.deletes]
        held, branch = unmoved(self.state)
        return self.git.run("push", "--atomic", "--porcelain", *leases, held, self.state.remote,
                            *(f":{ref}" for ref, _ in plan.deletes),
                            *(f"{built.commit}:{ref}" for ref, _, built in floors), branch)

    def _record(self, request: Request, plan: Plan) -> None:
        """The clone's view of a landed purge: no ledger or reset ref of the registry, the floors as written, and no
        high-water mark of what the purge ended (`Allocator.purge_mark`)."""
        if not self.state.local_mode:
            remote = self.state.remote
            view = f"refs/tessera/fetched/{remote}/{request.registry}"
            lines = [f"delete {name}\n" for name in self.git.refs(view) if name == view]
            lines += [f"delete {name}\n" for name in self.git.refs(f"{FETCHED_RESET_PREFIX}{remote}/{request.registry}/")]
            lines += [f"update {FETCHED_FLOOR_PREFIX}{remote}/{ref[len(FLOOR_PREFIX):]} {built.commit}\n"
                      for ref, _, built in plan.floors]
            if lines:
                self.git.check("update-ref", "--stdin", input_bytes="".join(lines).encode("utf-8", "surrogateescape"))
        Allocator(self.git, self.runtime, self.state).purge_mark(
            request.registry, plan.mark, plan.json["ledger"]["head"] if plan.json["ledger"] else None)

    def _lost(self, target: str, names: list[str], before: dict[str, str | None],
              expected: dict[str, str | None], result: Completed, back: dict[str, str | None]) -> TesseraError:
        """What the read-back shows, never what the push's report said."""
        shown = "read back: " + ", ".join(f"{name} at {back[name] or 'no ref'}" for name in names)
        first = names[0]
        landed = [name for name in names if back[name] == expected[name]]
        if landed:
            return fail("E-ALLOC-REMOTE", first, "the purge push did not complete as one transaction: "
                        f"{', '.join(landed)} landed", "every ref as planned and a push that exits 0", shown,
                        f"see the refs as they stand, then plan again: git ls-remote && tessr ledger purge {target} --plan")
        if any(back[name] != before[name] for name in names):
            return fail("E-PURGE-MOVED", first, "the refs moved before the purge landed; nothing of this purge landed",
                        ", ".join(f"{name} at {before[name] or 'no ref'}" for name in names), shown,
                        f"plan it again, read it, and confirm the new digest: tessr ledger purge {target} --plan")
        moved = branch_moved(self.git, self.state, "E-PURGE-MOVED", "the purge",
                             f"plan it again, read it, and confirm the new digest: tessr ledger purge {target} --plan")
        if moved is not None:
            return moved
        refusal = push_refusal(result, None if self.state.local_mode else self.state.remote)
        refused = "the local refs could not be updated" if self.state.local_mode else "the remote refused the purge push"
        return fail(refusal.code, first, f"{refused}; nothing landed", "every ref updated", f"{shown}; {refusal.words}",
                    refusal.next)


def last_declaration(git: Git, commit: str, key: str) -> tuple[str | None, Registry | None]:
    """The newest commit of `commit`'s first-parent history whose configuration declares the Ledger `key` (the first
    parent of the commit that withdrew it, or `commit` itself), a
    Registry's or the Global registry's, and the Registry it declares there, read as this build reads a configuration
    (None for the Global registry, or a configuration this build does not read); (None, None) when none does. One
    `git log` and one batch read of those configurations."""
    commits = git.first_parent_changes(commit, REGISTRIES_FILE)
    read = git.read_paths([f"{found}:{REGISTRIES_FILE}" for found in commits])
    withdrawn: str | None = None
    for found in commits:
        data = read[f"{found}:{REGISTRIES_FILE}"]
        try:
            document = toml.loads(data.decode("utf-8")) if data is not None else {}
        except (UnicodeDecodeError, toml.TOMLDecodeError):
            continue
        registries = document.get("registries")
        table = document.get("global")
        last = (git.resolve(f"{withdrawn}^1") if withdrawn is not None else commit) or found
        if isinstance(registries, dict) and key in registries:
            return last, (registries_at_many(git, [found])[found] or {}).get(key)
        if isinstance(table, dict) and table.get("key", GLOBAL_KEY) == key:
            return last, None
        withdrawn = found
    return None, None
