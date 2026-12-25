"""The rule of ADR-33 (its new section 2.6.1) written from its text, the oracle, and the candidate rules.

Each takes a `Case` (one gone address with an offered target) and says whether the rewrite is written."""

from __future__ import annotations

from functools import cached_property

from model import Commit, doc

ALL = frozenset({1, 2, 3, 4, 5})
"""The steps of the rule that a comparison applies, beside the sixth, "anything else: two sections". A candidate adds:
- "join": the sixth step removed, so anything else is one section;
- "acts": step 2 cuts only between the two commits where its line acts (`Case.acts`), not wherever the tip holds it;
- "brought": step 2 cuts too where a line brought to the address the very title and body it now holds;
- "slid" (S): two sections where the title and body now at the address stood at another address of the parent's document;
- "left" (S'): two sections where the parent's title and body stand at another address of the child's document."""
ONE = (1, 3, 4, 5, "join")


class Union:
    def __init__(self) -> None:
        self.up: dict = {}

    def find(self, x):
        self.up.setdefault(x, x)
        while self.up[x] != x:
            self.up[x] = self.up[self.up[x]]
            x = self.up[x]
        return x

    def join(self, x, y) -> None:
        self.up[self.find(x)] = self.find(y)


class Past:
    """One history, read once for all its cases: what its tip reaches, and the bytes of each document in each commit."""

    def __init__(self, commits: list[Commit], tip: int) -> None:
        self.commits, self.tip, self.lines = commits, tip, commits[tip].lines
        self.reached = self._walk(lambda parents: parents)
        self.first = self._walk(lambda parents: parents[:1])
        self._bytes: dict = {}

    def _walk(self, through) -> list[int]:
        seen, pending = set(), [self.tip]
        while pending:
            c = pending.pop()
            if c not in seen:
                seen.add(c)
                pending += through(self.commits[c].parents)
        return sorted(seen)

    def bytes(self, c: int, d: str) -> tuple:
        """The document `d` in the commit `c`, as its bytes would tell it: no uid."""
        if (c, d) not in self._bytes:
            self._bytes[c, d] = tuple(sorted((a, s.title, s.body) for a, s in self.commits[c].state.items()
                                             if doc(a) == d))
        return self._bytes[c, d]


class Case:
    def __init__(self, past: Past, address: str, target: str) -> None:
        self.past, self.a, self.b = past, address, target

    # ---- the rule
    def decides(self, address: str, p: int, c: int, steps=ALL):
        """The step that decides between the version of the parent `p` and that of its child `c`; `ONE` lists those that
        say one section."""
        parent, child, lines = self.past.commits[p].state, self.past.commits[c].state, self.past.lines
        x, y = parent[address], child[address]
        same_title, same_body = x.title == y.title, x.body == y.body
        if same_title and same_body:
            if 1 in steps:
                return 1
        else:
            if "slid" in steps and self.elsewhere(address, y, parent):
                return "slid"
            if "left" in steps and self.elsewhere(address, x, child):
                return "left"
        if 2 in steps and any(l.source == address != l.target and l.title == x.title and l.body == x.body
                              and ("acts" not in steps or self.acts(l, p, c)) for l in lines):
            return 2
        if "brought" in steps and any(l.source != address == l.target and l.to == y.title and l.body == y.body
                                      for l in lines):
            return "brought"
        if 3 in steps and same_title:
            return 3
        if 4 in steps and same_body and x.body:
            return 4
        if 5 in steps and any(l.source == l.target == address and (l.title, l.to, l.body) == (x.title, y.title, x.body)
                              for l in lines):
            return 5
        return "join" if "join" in steps else 6

    @staticmethod
    def elsewhere(address: str, version, state) -> bool:
        return any(b != address and doc(b) == doc(address) and (s.title, s.body) == (version.title, version.body)
                   for b, s in state.items())

    def acts(self, line, p: int, c: int) -> bool:
        """Whether `line` moves its section between the parent `p` and its child `c`: the child adds the line, or holds
        it already and shows the section at its target, title and body."""
        commits = self.past.commits
        if line not in commits[c].lines:
            return False
        there = commits[c].state.get(line.target)
        return line not in commits[p].lines or there is not None and (there.title, there.body) == (line.to, line.body)

    def one_stood(self, steps=ALL, first=False, by_bytes=True, equal=False) -> bool:
        """One section ever stood at the address. `by_bytes`: two commits that hold the same bytes of the document hold
        one version. `equal`: two versions of one title and one body that is not empty are one section, wherever in the
        history they stand."""
        past, a, d, union = self.past, self.a, doc(self.a), Union()
        node = (lambda c: past.bytes(c, d)) if by_bytes else (lambda c: c)
        nodes = {}
        for c in past.first if first else past.reached:
            commit = past.commits[c]
            y = commit.state.get(a)
            if y is None:
                continue
            nodes[node(c)] = y
            for p in commit.parents[:1] if first else commit.parents:
                x = past.commits[p].state.get(a)
                if x is not None and self.decides(a, p, c, steps) in ONE:
                    union.join(node(p), node(c))
        if equal:
            for n, s in nodes.items():
                if s.body:
                    union.join(n, ("text", s.title, s.body))
        return len({union.find(n) for n in nodes}) == 1

    def named(self, first=False) -> bool:
        """A line that leaves the address names a title the section had there, its `confirm` lines followed."""
        past = self.past
        had = {past.commits[c].state[self.a].title for c in (past.first if first else past.reached)
               if self.a in past.commits[c].state}
        while more := {l.to for l in past.lines if l.source == l.target == self.a and l.title in had} - had:
            had |= more
        return any(l.source == self.a != l.target and l.title in had for l in past.lines)

    def rule(self, steps=ALL, first=False, by_bytes=True, equal=False) -> bool:
        return self.named(first) and self.one_stood(steps, first, by_bytes, equal)

    # ---- the oracle
    def oracle(self) -> bool:
        """One true section ever stood at the address."""
        commits = self.past.commits
        return len({commits[c].state[self.a].uid for c in self.past.reached if self.a in commits[c].state}) == 1

    def oracle_both(self) -> bool:
        """The same, and the tip holds that very section at the target: what no history can better, since the time of
        the citation is unknown."""
        commits = self.past.commits
        return {commits[c].state[self.a].uid for c in self.past.reached if self.a in commits[c].state} == {
            commits[self.past.tip].state[self.b].uid}

    def kind(self, uid: int, steps=ALL) -> str:
        """Why a wrong rewrite of a citation of the section `uid` passes: the first pair of versions, of `uid` and of
        another section, that a step takes for one."""
        past, commits = self.past, self.past.commits
        if self.oracle():
            return "at the target: another section stands there"
        for c in past.reached:
            y = commits[c].state.get(self.a)
            for p in commits[c].parents if y else ():
                x = commits[p].state.get(self.a)
                if x and x.uid == uid != y.uid and (step := self.decides(self.a, p, c, steps)) in ONE:
                    was = next(((b, s) for b, s in commits[p].state.items() if s.uid == y.uid), None)
                    came = ("written new" if was is None else "came from another document" if doc(was[0]) != doc(self.a)
                            else "slid, its text unchanged" if was[1] == y else "slid and edited at once")
                    return f"step {step}: {came}"
        return "at the source: joined some other way"

    # ---- the candidates
    def alone_at_target(self) -> bool:
        """One section ever stood at the target too, by the same steps."""
        return Case(self.past, self.b, self.b).one_stood()

    @cached_property
    def since(self) -> list[int]:
        """The commits that add a line into the target: held by the commit and by none of its parents."""
        commits = self.past.commits
        return [c for c in self.past.reached
                if any(l.target == self.b != l.source and all(l not in commits[p].lines for p in commits[c].parents)
                       for l in commits[c].lines)]

    def parent_held(self) -> bool:
        """In a commit that added a line leaving the address, a parent held there the title and the body it names."""
        commits = self.past.commits
        for c in self.past.reached:
            for l in commits[c].lines:
                if l.source == self.a != l.target:
                    for p in commits[c].parents:
                        s = commits[p].state.get(self.a)
                        if l not in commits[p].lines and s and s.title == l.title and l.body in (None, s.body):
                            return True
        return False

    def arrived(self, c: int, p: int, a: str, x, any_body: bool, tip_file: bool) -> tuple[str, str] | None:
        """Where the lines take the section `x` of the address `a` of the parent `p`, in its child `c`: (address,
        title). The first line records the body of `x`, or no body and `c` adds it; the lines after it, which `c` adds,
        are followed in the order of the file, as a squash leaves them. Of the places passed that hold in `c` the title
        the line gives, the one with the body of `x`, else the last.
        `any_body`: a first line that `c` adds counts whatever body it records (edited, then moved, then squashed).
        `tip_file`: the file of the tip is read alone, so no line is known to be new: every one counts, and the place
        must have changed between `p` and `c`."""
        commits = self.past.commits
        old, before, after = commits[p].lines, commits[p].state, commits[c].state
        at, moved, held = (a, x.title), False, []
        for l in self.past.lines if tip_file else commits[c].lines:
            if (l.source, l.title) != at or l.target is None:
                continue
            new = tip_file or l not in old
            if not moved and l.body == x.body or new and (any_body or moved or l.body is None):
                at, moved = (l.target, l.to), True
                there = after.get(at[0])
                if at[0] != a and there is not None and there.title == at[1]:
                    was = before.get(at[0])
                    if not tip_file or was is None or (was.title, was.body) != (there.title, there.body):
                        held.append(at)
        return next((h for h in held if after[h[0]].body == x.body), held[-1] if held else None)

    def lineage(self, equal=True, source_by_rule=False, equal_everywhere=False, copies=False,
                any_body=False, tip_file=False, steps=ALL | {"acts", "brought"}) -> bool:
        """Every version that stood at the address and the version the tip holds at the target are one section, joined
        by the six steps at each address, by the lines from address to address in the commit that makes the move
        (`arrived`), and, with `equal`, by one title and one body at one address."""
        past, commits, union = self.past, self.past.commits, Union()
        docs = {doc(self.a), doc(self.b)}
        pending = [l.target for l in past.lines if l.source == self.a and l.target]
        seen = set()
        while pending:      # the documents the lines from the address go through
            at = pending.pop()
            if at not in seen:
                seen.add(at)
                docs.add(doc(at))
                pending += [l.target for l in past.lines if l.source == at and l.target]
        def node(c, a):
            return a, past.bytes(c, doc(a))
        stood = set()
        for c in past.reached:
            for a, y in commits[c].state.items():
                if doc(a) not in docs:
                    continue
                n = node(c, a)
                if a == self.a:
                    stood.add(n)
                if equal and y.body:
                    union.join(n, ("text", None if equal_everywhere else a, y.title, y.body))
            for p in commits[c].parents:
                if all(past.bytes(c, d) == past.bytes(p, d) for d in docs):
                    continue
                after = commits[c].state
                for a, x in commits[p].state.items():
                    if doc(a) not in docs:
                        continue
                    if a in after and self.decides(a, p, c, steps - {"acts"} if tip_file else steps) in ONE:
                        union.join(node(p, a), node(c, a))
                    if to := self.arrived(c, p, a, x, any_body, tip_file):
                        if doc(to[0]) in docs:
                            union.join(node(p, a), node(c, to[0]))
                    if copies and x.body and a not in after:
                        same = [b for b, y in after.items() if (y.title, y.body) == (x.title, x.body)]
                        if len(same) == 1 and same[0] not in commits[p].state and doc(same[0]) in docs:
                            union.join(node(p, a), node(c, same[0]))
        end = union.find(node(past.tip, self.b))
        found = {union.find(n) for n in stood}
        return end in found if source_by_rule else found == {end}
