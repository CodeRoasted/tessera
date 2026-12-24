"""The bookkeeping of `team_search.py`: what every number was given to, what every citing line meant, and which bytes
the users wrote. It reads files and git alone and calls no function of tessr.

Every document's title holds a token `t<n>`, every section's heading `s<n>`, every list item `i<n>`, and every citing
line says in plain words what it means: `c12 means s7: SPC-2.1 here`. So a wrong citation shows in the text itself.
Twin lines, which differ by the number alone, carry no label: a line above their block says what each one means.

What it does not see. Assertion 2 reads each file a command changed as its lines, ids aside: every line it held, blank
lines and line ends included, must still stand in the same order in that file, or in the file that took its place. A
line a command adds is never judged. An excuse of assertion 3 that rests on when a line was written (RUL-27) rests on
git's blame alone, the one witness tessr reads too: where blame is wrong, both are."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path

from team_world import PREFIXES, World

SLOW_SECONDS = 30.0
IDENT = r"(?:DEC|SPC|LOG|TMP)-(?:draft-[0-9a-z]+-\d+|\d+)"
ANY_ID = re.compile(rf"\b{IDENT}(?:\.[A-Za-z0-9][\w-]*)*")
CITES = re.compile(rf"\b(c\d+) means ([tsi]\d+): ({IDENT})((?:\.[A-Za-z0-9][\w-]*)*) here")
TOKEN, SECTION, ITEM = re.compile(r"\bt\d+\b"), re.compile(r"\bs\d+\b"), re.compile(r"\bi\d+\b")
HEADING = re.compile(r"^(#{1,6}) (.*)$")
LABELLED = re.compile(r"^(\d+(?:\.\d+)*) (.*)$")
ITEMS = re.compile(r"^- (?:(D\d+)\. )?(.*)$")
TWINS = re.compile(r"^twins ((?:c\d+=[tsi]\d+ ?)+):$")
TWIN = re.compile(rf"^It is as ({IDENT})((?:\.[A-Za-z0-9][\w-]*)*) says\.$")
ROW = re.compile(rf"^## ({IDENT}) — (.*)$")
MOVES = ".tessera/moves"
LEFTOVER = re.compile(r"(?:^|/)\.[^/]+\.\d+\.\d+\.tmp$")
"""A temporary file of tessr's own that a killed write left (`write_atomic`): no user's file."""


class Broken(Exception):
    """An assertion of the search that did not hold: `rule` is 1 to 6, `kind` groups failures of one shape."""

    def __init__(self, rule: int, kind: str, detail: str):
        super().__init__(f"assertion {rule} ({kind}): {detail}")
        self.rule, self.kind, self.detail = rule, kind, detail


class Known(Exception):
    """A defect already reported, with a red test of its own: the case ends there, counted under its name."""


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9_-]", "", title.strip().lower().replace(" ", "-"))


def nodes(lines: list[str], labelled: bool) -> dict[str, str | None]:
    """The address of each section and item, after the id, with its marker; None where two hold one address."""
    found: dict[str, str | None] = {}
    here, position, seen = "", 0, Counter()

    def put(address: str, marker: re.Match | None) -> None:
        found[address] = None if address in found or marker is None else marker[0]

    for line in lines:
        if heading := HEADING.match(line):
            title, position = heading[2], 0
            if labelled:
                label = LABELLED.match(title)
                here = f".{label[1]}" if label else ".?"
            else:
                base = slug(title)
                seen[base] += 1
                here = f".{base}" + (f"-{seen[base]}" if seen[base] > 1 else "")
            put(here, SECTION.search(title))
        elif item := ITEMS.match(line):
            position += 1
            if labelled and item[1]:
                put(f"{here}.{item[1]}", ITEM.search(item[2]))
            elif not labelled:
                put(f"{here}.{position}", ITEM.search(item[2]))
        elif line.strip():
            position = 0
    return found


class Tree:
    """One tree's documents: where each token stands, and what each address of it holds."""

    def __init__(self, files: dict[str, bytes]):
        self.files = {path: data.decode("utf-8", "replace") for path, data in files.items()
                      if path.endswith((".md", ".py", ".txt"))}
        self.docs: dict[str, tuple[str, str, dict[str, str | None]]] = {}
        self.twice: set[str] = set()
        self.twin_labels: set[str] = set()
        for path, text in self.files.items():
            lines = text.split("\n")
            if path == "docs/log.md":
                starts = [at for at, line in enumerate(lines) if ROW.match(line)] + [len(lines)]
                for at, end in zip(starts, starts[1:]):
                    row = ROW.match(lines[at])
                    self._add(TOKEN.search(row[2]), row[1], path, nodes(lines[at + 1:end], False))
            elif re.match(r"(?:docs|moved)/(dec|spc|tmp)/", path):
                stated = re.search(IDENT, lines[0]) or re.match(IDENT, path.rsplit("/", 1)[1])
                spc = path.split("/")[1] == "spc"
                self._add(TOKEN.search(lines[0]), re.sub(r"-0+(?=\d)", "-", stated[0]) if stated else "",
                          path, nodes(lines[1:], spc))

    def _add(self, token: re.Match | None, stated: str, path: str, held: dict[str, str | None]) -> None:
        if token is None:
            return
        if token[0] in self.docs:
            self.twice.add(token[0])
        self.docs[token[0]] = (stated, path, held)

    def cites(self):
        for path, text in self.files.items():
            for number, line in enumerate(text.split("\n"), 1):
                for found in CITES.finditer(line):
                    yield path, number, found[1], found[2], found[3], found[4]
            yield from self.twins(path, text.split("\n"))

    def twins(self, path: str, lines: list[str]):
        """The twin lines of each block that still holds as many as the line above it names."""
        for at, line in enumerate(lines):
            if head := TWINS.match(line):
                meant = [pair.split("=") for pair in head[1].split()]
                stand = []
                for below in lines[at + 1:]:
                    if not (twin := TWIN.match(below)):
                        break
                    stand.append(twin)
                if len(stand) == len(meant):
                    for more, ((label, wanted), twin) in enumerate(zip(meant, stand), 2):
                        self.twin_labels.add(label)
                        yield path, at + more, label, wanted, twin[1], twin[2]


def worktree(world: World, clone: str) -> dict[str, bytes]:
    root, found = world.root / clone, {}
    for folder, folders, names in os.walk(root):
        if folder == str(root):
            folders.remove(".git")
        for name in names:
            path = Path(folder) / name
            try:
                found[str(path.relative_to(root))] = path.read_bytes()
            except OSError:
                pass
    return found


def committed(world: World, where: str, commit: str) -> dict[str, bytes]:
    listed = world.git(where, "ls-tree", "-r", "-z", commit, check=False, quiet=True, raw=True)[1]
    held = [(entry.split("\t")[0].split()[2], entry.split("\t")[1]) for entry in listed.split("\0") if entry]
    if not held:
        return {}
    data = world.git(where, "cat-file", "--batch", quiet=True, raw=True, feed="".join(f"{sha}\n" for sha, _ in held))
    data, at, found = data.encode("utf-8", "surrogateescape"), 0, {}
    for _, path in held:
        end = data.index(b"\n", at)
        size = int(data[at:end].split()[2])
        found[path] = data[end + 1:end + 1 + size]
        at = end + 2 + size
    return found


def refs(git_dir: Path, *under: str) -> dict[str, str]:
    """The refs under the prefixes given, read from the files git keeps them in."""
    found = {}
    packed = git_dir / "packed-refs"
    if packed.exists():
        for line in packed.read_text().splitlines():
            if line[:1] not in "#^" and line.split(" ", 1)[1].startswith(under):
                found[line.split(" ", 1)[1]] = line.split(" ", 1)[0]
    for prefix in under:
        top = git_dir / prefix
        for path in [top] if top.is_file() else sorted(top.rglob("*")):
            if path.is_file() and not path.name.endswith(".lock"):
                found[str(path.relative_to(git_dir))] = path.read_text().strip()
    return found


class Snapshot:
    """What a command must leave as it found it, in one clone and on the remote's branches."""

    def __init__(self, world: World, clone: str, since: Snapshot | None = None):
        git_dir = world.root / clone / ".git"
        self.files = worktree(world, clone)
        index, stash = git_dir / "index", git_dir / "logs/refs/stash"
        self.raw = index.read_bytes() if index.exists() else b""
        self.index = since.index if since and since.raw == self.raw else world.git(clone, "ls-files", "-s", quiet=True)
        self.refs = refs(git_dir, "refs/heads", "refs/stash", "refs/tags")
        self.head = (git_dir / "HEAD").read_text()
        self.stash = stash.read_text() if stash.exists() else ""
        self.shared = refs(world.remote, "refs/heads", "refs/tags")


def plain(line: str) -> str:
    return ANY_ID.sub("ID", line.rstrip("\r"))


def in_order(before: bytes, after: bytes) -> bool:
    """Whether every line of `before`, its ending included and ids aside, stands in `after` in the same order."""
    held = [ANY_ID.sub("ID", line) for line in before.decode("utf-8", "surrogateescape").splitlines(keepends=True)]
    stand = iter([ANY_ID.sub("ID", line) for line in after.decode("utf-8", "surrogateescape").splitlines(keepends=True)])
    return all(any(line == other or (at == len(held) - 1 and other == line + "\n") for other in stand)
               for at, line in enumerate(held))


def disturbed(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """The files whose lines did not all stay, in order, where they were or in one file that took their place."""
    new = [data for path, data in after.items() if path not in before]
    return [path for path, data in before.items() if after.get(path) != data
            and path not in (MOVES, ".tessera/registries.toml") and not LEFTOVER.search(path)
            and not any(in_order(data, other) for other in ([after[path]] if path in after else new))]


class Oracle:
    def __init__(self, world: World):
        self.world = world
        self.given: dict[str, str] = {}      # an id, final or provisional -> the token of its document
        self.ids: dict[str, str] = {}        # a token -> its final id
        self.retired: set[str] = set()       # ids whose retirement was reported as recorded
        self.returned: set[str] = set()      # ids a restore returned: a clone behind still reads them as retired
        self.freed: set[str] = set()         # ids a reset released, or whose registry was purged
        self.adopted: dict[str, str] = {}    # a registry declared again -> the commit of main that did it
        self.counts: Counter = Counter()
        self.limits: Counter = Counter()
        self.purged = False

    KEPT = ("given", "ids", "retired", "returned", "freed")

    def state(self) -> dict:
        return {name: getattr(self, name) for name in self.KEPT}

    # -- assertion 1 ------------------------------------------------------------------------------------------------
    def grant(self, ident: str, token: str, how: str) -> None:
        held = self.given.setdefault(ident, token)
        if held != token:
            raise Broken(1, "twice", f"{ident} given to {held}, then to {token} by {how}")
        if "-draft-" not in ident:
            self.ids[token] = ident
            self.counts["grants"] += 1

    def ledger(self, key: str) -> tuple[int, dict[int, list[str]]] | None:
        ref = f"refs/tessera/alloc/{key}"
        code, text = self.world.git("r.git", "show", f"{ref}:entries", check=False, quiet=True)
        if code:
            return None
        counter = int(self.world.git("r.git", "show", f"{ref}:counter", quiet=True) or 0)
        return counter, {int(line.split("\t")[0]): line.split("\t")[1:] for line in text.splitlines() if line}

    def recorded(self) -> None:
        """Every number reported to a user stands on the remote's Ledger, for the document it was reported for."""
        read = {key: self.ledger(key) for key in PREFIXES}
        for ident, token in self.given.items():
            if "-draft-" in ident or ident in self.freed:
                continue
            key, number = ident.split("-")[0].lower(), int(ident.split("-")[1])
            if read[key] is None:
                raise Broken(1, "ledger-gone", f"{ident} was reported and {key} has no ledger on the remote")
            counter, rows = read[key]
            if number > counter or number not in rows:
                raise Broken(1, "not-recorded", f"{ident} ({token}) was reported; counter {counter}, rows {sorted(rows)}")
            if ident in self.retired and rows[number][0] != "retired":
                raise Broken(1, "not-retired", f"{ident} was reported retired; its row is {rows[number]}")
            if other := set(TOKEN.findall("\t".join(rows[number]).replace("-", " "))) - {token}:
                raise Broken(1, "other-row", f"{ident} was given to {token}; its row names {sorted(other)}")
        self.counts["ledger reads"] += 1

    def learn(self, tree: Tree, how: str, unowned: frozenset[str] | set[str]) -> None:
        """Ids a document states in its title that no output reported: a client was killed before it could say so."""
        for token, (stated, path, _) in tree.docs.items():
            if not stated or token in unowned or stated in self.freed or not ANY_ID.fullmatch(stated):
                continue
            if self.given.get(stated, token) != token:
                raise Broken(1, "twice", f"{stated} stands on {token} at {path} ({how}); it was given to "
                                         f"{self.given[stated]}")
            if token in self.ids and "-draft-" not in stated and self.ids[token] != stated:
                raise Broken(1, "two-numbers", f"{token} states {stated} at {path} and was given {self.ids[token]}")
            self.given[stated] = token

    # -- assertion 2 ------------------------------------------------------------------------------------------------
    def untouched(self, before: Snapshot, after: Snapshot, ran, note: str = "") -> None:
        said = f"by {' '.join(ran.argv)} [{ran.rc}] {note}"
        for name in ("refs", "head", "stash", "shared"):
            if getattr(before, name) != getattr(after, name):
                raise Broken(2, f"moved-{name}", f"{name} {getattr(before, name)!r} -> {getattr(after, name)!r} {said}")
        staging = ran.argv[1:3] in (["registry", "move"], ["setup", "clear"])  # AC-131, ADR-13.2
        if before.index != after.index and not staging:
            raise Broken(2, "index", f"the staged tree changed {said}")
        if lost := disturbed(before.files, after.files):
            path = lost[0]
            was, now = (held.get(path, b"").decode("utf-8", "replace").split("\n")
                        for held in (before.files, after.files))
            gone = sorted((Counter(map(plain, was)) - Counter(map(plain, now))).elements())
            raise Broken(2, "lost-lines", f"{lost}: lines gone {gone[:6]}, or out of order, {said}")
        self.moves_kept(before.files.get(MOVES, b""), after.files.get(MOVES, b""), ran)
        self.counts["snapshots compared"] += 1

    def moves_kept(self, before: bytes, after: bytes, ran) -> None:
        """A line of the Moves file goes only when its act is recorded, or the draft it belongs to ended."""
        gone = Counter(before.decode().split("\n")) - Counter(after.decode().split("\n"))
        for line in gone:
            fields = line.split("\t")
            if not line.strip() or line == "drafting" or fields[0] in ("draft", "adopt"):
                continue
            if fields[0] in ("retire", "restore", "relink", "release") and ran.argv[1:2] in (["sync"], ["draft"]):
                continue
            if ANY_ID.sub("ID", line) in ANY_ID.sub("ID", after.decode()):
                continue
            raise Broken(2, "moves-line", f"{line!r} left the Moves file by {' '.join(ran.argv)} [{ran.rc}]")

    # -- assertion 3 ------------------------------------------------------------------------------------------------
    def meant(self, tree: Tree, ident: str, rest: str) -> tuple[str, str | None]:
        """(what the address holds: right, wrong, gone, or unknown; its marker) by this bookkeeping alone."""
        token = self.given.get(ident)
        if token is None:
            return "unknown", None
        if not rest:
            return "held", token
        if token not in tree.docs:
            return "gone", None
        held = tree.docs[token][2]
        if rest not in held:
            return "gone", None
        return ("unknown", None) if held[rest] is None else ("held", held[rest])

    def written_wrong(self, clone: str, commit: str | None, path: str, number: int, label: str, wanted: str) -> str:
        """Why a line may lawfully name another section: it is not committed, so it means what its tree holds
        (ADR-6.2), or the commit that introduced it already held another section there (RUL-27: writing the line is
        what gives it its meaning); else ''. Who introduced it is git's blame alone."""
        code, said = self.world.git(clone, "blame", "--porcelain", "-L", f"{number},{number}",
                                    *([commit] if commit else []), "--", path, check=False, quiet=True)
        if code:  # git has no line of a file that HEAD does not hold; any other refusal excuses nothing
            absent = commit is None and self.world.git(clone, "cat-file", "-e", f"HEAD:{path}", check=False,
                                                       quiet=True)[0]
            return "not committed" if absent else ""
        origin, was = said.split()[0], int(said.split()[1])
        if set(origin) == {"0"}:
            return "not committed"
        source = re.search(r"^filename (.*)$", said, re.M)[1]
        then = Tree(committed(self.world, clone, origin))
        for where, at, name, _, ident, rest in then.cites():
            if (where, at) == (source, was):
                if name != label:
                    return ""  # blame credits the line to its twin
                state, marker = self.meant(then, ident, rest)
                return "" if state == "held" and marker == wanted else "wrong when introduced"
        return "wrong when introduced"

    def wrong_at_adoption(self, clone: str, judged: str, ident: str, label: str, wanted: str) -> bool:
        """Whether the line already named another section at the commit that declared its registry again, from which
        its sections are judged, never before; a tree that does not hold that commit stands for it, and is judged as
        it is (ADR-6.2, RUL-162.2)."""
        commit = self.adopted.get(ident.split("-")[0].lower())
        if commit is None:
            return False
        if self.world.git(clone, "merge-base", "--is-ancestor", commit, judged, check=False, quiet=True)[0]:
            return True
        then = Tree(committed(self.world, clone, commit))
        return any(self.meant(then, one, more) != ("held", wanted) for _, _, name, _, one, more in then.cites()
                   if name == label)

    def ended(self, ident: str, files: dict[str, bytes]) -> bool:
        """Whether the entry is ended for this tree: its row is not active, its retirement stands in the tree's Moves
        file, or it was returned, which a clone that has not fetched since still reads as retired."""
        held = self.ledger(ident.split("-")[0].lower()) if "-draft-" not in ident else None
        row = held[1].get(int(ident.split("-")[1])) if held else None
        return (ident in self.retired | self.returned or row is not None and row[0] != "active"
                or f"retire\t{ident}\t".encode() in files.get(MOVES, b""))

    def unbound_at_head(self, clone: str, ident: str) -> bool:
        """Whether the path the Ledger records for the entry is gone from HEAD: a commit moved the file away."""
        key, held = ident.split("-")[0].lower(), self.ledger(ident.split("-")[0].lower())
        row = held[1].get(int(ident.split("-")[1])) if held and "-draft-" not in ident else None
        return row is not None and bool(self.world.git(clone, "cat-file", "-e", f"HEAD:docs/{key}/{row[1]}",
                                                       check=False, quiet=True)[0])

    def citations(self, clone: str, commit: str | None, files: dict[str, bytes], ran) -> None:
        """`ran` is `check --json` of the tree of `files`: every wrong citation is refused at its line, or excused."""
        if ran.rc not in (0, 1) or not ran.out.startswith("{"):
            return
        try:
            answer = json.loads(ran.out)
        except ValueError:
            return
        found = answer.get("errors", []) + answer.get("unfinished", [])
        located = {tuple(finding["location"].split(":")[:2]) for finding in found}
        unbound = {ident for finding in found for ident in re.findall(rf"\b{IDENT}\b", finding["message"])
                   if finding["code"].startswith(("E-ENTRY", "E-MOVES"))}
        tree = Tree(files)
        unread: set[str] = set()
        if commit is None:  # `check` reads what git tracks (UG-8.1), and names the untracked files it read beside
            tracked = self.world.git(clone, "ls-files", "-z", quiet=True, raw=True).split("\0")
            unread = set(files) - set(tracked) - set(answer.get("untracked_judged", []))
        declared = files.get(".tessera/registries.toml", b"").decode("utf-8", "replace")
        for path, number, label, wanted, ident, rest in tree.cites():
            if path in unread:
                self.limits["a file git does not track is not read (UG-8.1)"] += 1
                continue
            if f'prefix = "{ident.split("-")[0]}"' not in declared:
                self.limits["an id no registry of the tree declares is plain text (UG-8.1)"] += 1
                continue
            self.counts["citations judged"] += 1
            state, marker = self.meant(tree, ident, rest)
            if state == "unknown" or (state == "held" and marker == wanted
                                      and (rest or self.given[ident] in tree.docs)):
                continue
            if (path, str(number)) in located:
                self.counts["wrong citations refused"] += 1
                continue
            if "-draft-" in ident and rest and state == "held":
                self.limits["EPIC question 6: a draft's address passes to another item with no finding"] += 1
                continue
            relinked = f"relink\t{ident}\t"
            if (commit is None and state == "held" and relinked.encode() in files.get(MOVES, b"")
                    and relinked not in self.world.git(clone, "show", f"HEAD:{MOVES}", check=False, quiet=True)[1]
                    and self.unbound_at_head(clone, ident)):
                self.limits["known: defect 7 of EPIC.md, a relink not committed hides a broken citation"] += 1
                continue
            if ident in unbound or self.ended(ident, files):
                self.counts["wrong citations of an ended document"] += 1
                continue
            token = self.given[ident]
            if token in tree.twice or any(finding["location"].startswith(path + ":") and
                                          finding["code"] in ("E-MOVES-LINE", "E-FORM-PARSE") for finding in found):
                continue
            if state == "held" and (why := self.written_wrong(clone, commit, path, number, label, wanted)):
                self.limits[why] += 1
                continue
            if state == "held" and self.wrong_at_adoption(clone, commit or "HEAD", ident, label, wanted):
                self.limits["wrong before its registry was declared again (RUL-162.2)"] += 1
                continue
            if state == "held" and label in tree.twin_labels:
                self.limits["known: defect 8 of EPIC.md, blame credits a line to its twin"] += 1
                continue
            kind = "wrong-section" if state == "held" and rest else "wrong-document" if state == "held" else "dangling"
            raise Broken(3, kind, f"{label} at {path}:{number} means {wanted}; {ident}{rest} is "
                                  f"{marker or 'nothing'} in {commit or 'the working tree'} of {clone}, and "
                                  f"check [{ran.rc}] says nothing there")

    def bound_right(self, clone: str, files: dict[str, bytes], ran) -> None:
        """`status <registry> --json`: each id that has a path has the path of its own document."""
        if ran.rc:
            return
        tree = Tree(files)
        for entry in json.loads(ran.out)["entries"]:
            ident, path = entry["address"], entry.get("path")
            token = self.given.get(ident)
            if not path or token is None or ident in self.freed or not path.startswith("docs/"):
                continue
            there = {held for held, (_, at, _) in tree.docs.items() if at == path}
            if there and token not in there and path != "docs/log.md":
                raise Broken(3, "bound-to-another", f"{ident} was given to {token}; status says {entry['state']} at "
                                                    f"{path}, which is {sorted(there)}")
        self.counts["states judged"] += 1

    def rewritten(self, clone: str, before: dict[str, bytes], after: dict[str, bytes], ran) -> None:
        """A command that rewrites a citation keeps what its line means, where it still named it before."""
        if all(after.get(path) == data for path, data in before.items()):
            return
        old, new = Tree(before), Tree(after)
        copies = Counter(label for tree in (old, new) for _, _, label, *_ in tree.cites())
        was = {label: (wanted, ident, rest) for _, _, label, wanted, ident, rest in old.cites()}
        for path, number, label, wanted, ident, rest in new.cites():
            if copies[label] > 2:  # a merge kept two copies of the line: which one became which is not known
                self.limits["not judged: a citing line that stands twice"] += 1
                continue
            if label not in was or was[label][1:] == (ident, rest) or ident not in self.given:
                continue
            self.counts["citations rewritten"] += 1
            state, marker = self.meant(new, ident, rest)
            if state == "held" and marker == wanted:
                continue
            broke = (f"{label} at {path}:{number} means {wanted}: {was[label][1]}{was[label][2]} became {ident}{rest}, "
                     f"which is {marker or 'nothing'}, by {' '.join(ran.argv)}")
            if state == "unknown":
                continue
            right_before = self.meant(old, *was[label][1:]) == ("held", wanted)
            if "-draft-" in was[label][1]:
                if right_before:
                    raise Broken(3, "rewritten-wrong", broke)
                self.limits["EPIC question 6: a draft's address passes to another item with no finding"] += 1
                continue
            if state == "held" and label in old.twin_labels:
                self.limits["known: defect 8 of EPIC.md, a twin line rewritten to another section"] += 1
                continue
            head = Tree(committed(self.world, clone, "HEAD"))
            line = next((at for where, at, name, _, one, more in head.cites()
                         if where == path and name == label and (one, more) == was[label][1:]), None)
            wrong = self.written_wrong(clone, "HEAD", path, line, label, wanted) if line else ""
            if wrong or not right_before and (line is None or state != "held"):
                self.limits["rewritten, never committed right (RUL-27)"] += 1
                continue
            raise Broken(3, "rewritten-wrong", broke)

    # -- assertion 6 ------------------------------------------------------------------------------------------------
    def sound(self, ran, slack: float = 0.0, full: bool = False) -> None:
        if full and any(
                said in ran.text for said in ("[Errno 28]", "No space left", "No usable temporary directory")):
            self.limits["known: a full disk answers E-ENGINE-INTERNAL"] += 1
            return
        if "Traceback (most recent call last)" in ran.text:
            raised = re.findall(r"\b([A-Z]\w*(?:Error|Exception|Interrupt)\b[^|\n]{0,200})", ran.text)
            frame = re.findall(r'src/tessr/([\w/]+\.py)\W+line (\d+)', ran.text)
            where = ":".join(frame[-1]) if frame else "?"
            what = re.split(r"\W", raised[-1])[0] if raised else "?"
            raise Broken(6, f"traceback {what} at {where}", f"{raised[-1:]} {' '.join(ran.argv)}: {ran.text[:300]}")
        if "E-ENGINE-INTERNAL" in ran.text:
            raise Broken(6, "internal", ran.text[-1500:])
        if ran.seconds > SLOW_SECONDS + slack:
            raise Broken(6, "slow", f"{' '.join(ran.argv)} took {ran.seconds:.0f} s")
        self.counts["commands"] += 1
