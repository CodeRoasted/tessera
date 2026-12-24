"""The steps `team_search.py` draws: what a team does with its documents, with git and with tessr, and the faults that
fall on them. A step is `{"op", "c", "r", "fault"}`: `r` seeds every choice the step makes against the state it meets,
so a sequence still runs when the shrinker takes steps out of it."""

from __future__ import annotations

import json
import random
import re
import shlex
import shutil
from collections import Counter

from team_oracle import (ANY_ID, CITES, HEADING, IDENT, ITEMS, LABELLED, MOVES, ROW, SECTION, TOKEN, Broken, Known, Oracle,
                         Snapshot, Tree, committed, worktree)
from team_world import CONFIG, TEMPORARY, Ran, World

RUNNABLE = re.compile(r"(?:^|: )((?:tessr|git) .*)$")
TABLE = re.compile(r"^\[registries\.([a-z]+)\]", re.M)

WEIGHTS = {
    # documents
    "write": 9, "section_add": 8, "section_insert": 9, "section_remove": 3, "section_swap": 4, "section_rename": 7,
    "section_body": 5, "section_rewrite": 3, "item_add": 3, "item_shift": 4, "cite": 14, "cite_move": 3, "cite_drop": 1, "twins": 3,
    "loose_file": 3, "file_move": 5, "file_move_edit": 3, "file_delete": 2,
    # git
    "commit": 14, "commit_part": 3, "amend": 3, "branch": 7, "switch": 6, "merge_main": 6, "merge_branch": 4,
    "land": 14, "rebase": 4, "cherry_pick": 3, "revert": 3, "stash": 3, "unstash": 4, "pull": 7, "push": 5,
    "git_fetch": 2, "discard": 1,
    # tessr
    "mint": 13, "mint_many": 3, "mint_draft": 5, "draft_start": 5, "validate": 8, "sync": 9, "sync_plan": 3,
    "retire": 4, "retire_now": 2, "supersede": 3, "restore": 3, "restore_now": 1, "relink": 4, "adopt": 4,
    "adopt_draft": 2, "fix": 6, "shift_fix": 14, "renumber": 3, "confirm": 1, "check": 8, "status": 4, "fetch": 3, "hooks": 1,
    "engine_stop": 1, "index_rebuild": 1, "move_registry": 1, "reset": 2, "purge": 2, "clear": 1, "configure": 1.5,
    "follow_check": 6, "race": 5, "compare": 1, "clash": 7,
}
FAULTABLE = {"mint", "mint_many", "mint_draft", "draft_start", "validate", "sync", "retire", "retire_now", "supersede",
             "restore", "restore_now", "relink", "adopt", "adopt_draft", "fix", "shift_fix", "renumber", "confirm", "check",
             "fetch", "move_registry", "reset", "purge", "clear", "race", "status", "index_rebuild", "hooks"}
SHARING = {"mint", "mint_many", "validate", "sync", "retire_now", "restore_now", "adopt", "fetch", "reset", "purge",
           "clear", "race"}


def draw_fault(r: random.Random, op: str, disk: bool) -> dict:
    kinds = ["step"] * 5 + ["git"] * (6 if op in SHARING else 0) + (["disk"] * 2 if disk else [])
    kind = r.choice(kinds)
    if kind == "disk":
        return {"kind": "disk", "kb": r.choice([0, 0, 4, 8, 12, 16, 24, 40, 80])}
    if kind == "step":
        mode = r.choices(["kill", "killall", "client", "full", "fullonce", "edit"], [6, 3, 1, 3, 2, 3])[0]
        aimed = ["@rename:.md", "@open:.md", "@remove:.md", "@rename:moves", "@open:moves", "@git:push", "@git:fetch",
                 "@rename:high-water", "@rename:provisional", "@git:update-ref"]
        return {"kind": "step", "mode": mode, "k": r.choice(aimed) if r.random() < 0.45
                else r.randint(1, r.choice([6, 15, 30, 60]))}
    mode = r.choices(["fail", "lost", "liar", "stale", "mute", "moved", "slow", "hang", "stop", "stopafter"],
                     [2, 4, 3, 3, 2, 5, 2, 2, 3, 3])[0]
    word = {"liar": "push", "moved": r.choice(["push", "push", "fetch"]), "stale": "fetch", "mute": "fetch",
            "hang": r.choice(["fetch", "push"])}.get(mode) or r.choice(["push", "push", "fetch"])
    nth = r.choice([0, 1]) if mode in ("stale", "liar", "mute") else r.choice([1, 1, 1, 1, 1, 2])
    return {"kind": "git", "mode": mode, "word": word, "nth": nth}


SETTINGS = 8
"""How many ready teams there are: the case's `setting` names the one it starts from, `(setting % 2) + 2` clones."""


def setting_case(number: int) -> dict:
    """The steps that make one ready team: documents of every registry, sections, items, citations, all landed; every
    other pair also holds the registry `tmp`, which a purge ends."""
    r = random.Random(f"setting {number}")
    ops = ["mint_dec", "mint_spc", "mint_spc", "mint_log", *(["declare", "mint_tmp"] if number % 4 > 1 else []),
           *["section_add"] * 7, "item_add", "item_add", *["cite"] * 4, "commit", "land"]
    return {"seed": f"setting:{number}", "clones": number % 2 + 2, "disk": False,
            "steps": [{"op": op, "c": 0, "r": r.getrandbits(30)} for op in ops]}


def draw_case(seed: str, length: tuple[int, int], faults: float, weights: dict[str, float], long: float = 0.15) -> dict:
    r = random.Random(seed)
    setting = r.randrange(SETTINGS)
    clones, disk = setting % 2 + 2, r.random() < 0.3
    steps, names, weigh = [], list(weights), list(weights.values())
    holder = 0
    for _ in range(r.randint(*length) * (3 if r.random() < long else 1)):
        if r.random() < 0.45:
            holder = r.randrange(clones)
        op = r.choices(names, weigh)[0]
        step = {"op": op, "c": holder, "r": r.getrandbits(30)}
        if op in FAULTABLE and r.random() < faults:
            step["fault"] = draw_fault(r, op, disk)
        steps.append(step)
    return {"seed": seed, "setting": setting, "clones": clones, "disk": disk, "compare": r.random() < 0.35,
            "hooks": [r.random() < 0.35 for _ in range(clones)], "steps": steps}


class Doc:
    """The sections of one document, or of one row of the log, as lines a step can move about."""

    def __init__(self, path: str, lines: list[str], start: int, end: int, labelled: bool):
        self.path, self.lines, self.start, self.end, self.labelled = path, lines, start, end, labelled
        body = lines[start + 1:end]
        self.head, self.sections = [], []
        for line in body:
            if HEADING.match(line):
                self.sections.append([line])
            elif self.sections:
                self.sections[-1].append(line)
            else:
                self.head.append(line)

    def renumber(self) -> None:
        """Writes each heading's label from its place, and each item's from its order."""
        if not self.labelled:
            return
        major = minor = 0
        for section in self.sections:
            marks, title = HEADING.match(section[0]).groups()
            title = LABELLED.sub(r"\2", title)
            if len(marks) == 2 or major == 0:
                major, minor, marks = major + 1, 0, "##"
                label = str(major)
            else:
                minor += 1
                label = f"{major}.{minor}"
            section[0] = f"{marks} {label} {title}"
            count = 0
            for at, line in enumerate(section):
                if item := ITEMS.match(line):
                    count += 1
                    section[at] = f"- D{count}. {item[2]}"

    def text(self) -> str:
        body = [*self.head, *(line for section in self.sections for line in section)]
        return "\n".join([*self.lines[:self.start + 1], *body, *self.lines[self.end:]])


class Team:
    """One case as it runs: the world, its oracle, and one method for each step, `do_<op>`."""

    def __init__(self, case: dict, root, plant: str = "", src=None, ready: Team | None = None):
        """`ready`, the team of the case's setting, is copied when given; without it the clones start empty."""
        self.case = case
        self.world = (World.copy(ready.world, root, plant, case["disk"]) if ready
                      else World(root, case["clones"], plant, case["disk"], CONFIG, **({"src": src} if src else {})))
        self.oracle = Oracle(self.world)
        self.done, self.hits, self.notes = Counter(), Counter(), Counter()
        self.planned = Counter()
        self.serial = Counter()
        self.unowned: set[str] = set()
        self.tables = {"dec", "spc", "log"}
        self.fault, self.at = None, 0
        if ready:
            for name, held in ready.oracle.state().items():
                setattr(self.oracle, name, type(held)(held))
            self.serial, self.tables = Counter(ready.serial), set(ready.tables)

    # -- plumbing ---------------------------------------------------------------------------------------------------
    def fresh(self, letter: str) -> str:
        self.serial[letter] += 1
        return f"{letter}{self.serial[letter]}"

    def git(self, c: str, *args: str) -> int:
        return self.world.git(c, *args, check=False)[0]

    def ask(self, c: str, *args: str) -> str:
        return self.world.git(c, *args, check=False, quiet=True)[1]

    def path(self, c: str, relative: str):
        return self.world.root / c / relative

    def read(self, c: str, relative: str) -> str:
        path = self.path(c, relative)
        return path.read_text(errors="surrogateescape") if path.is_file() else ""

    def save(self, c: str, relative: str, text: str) -> None:
        path = self.path(c, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, errors="surrogateescape")

    def current(self, c: str) -> str:
        return self.ask(c, "branch", "--show-current")

    def drafting(self, c: str) -> bool:
        return "drafting" in self.read(c, MOVES).split("\n")

    def merging(self, c: str) -> bool:
        return any(self.path(c, f".git/{name}").exists() for name in
                   ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"))

    def conflicted(self, c: str) -> bool:
        return bool(self.ask(c, "ls-files", "-u"))

    def tree(self, c: str) -> Tree:
        return Tree(worktree(self.world, c))

    def docs(self, c: str) -> list[Doc]:
        found = []
        for path in sorted(self.path(c, "docs").rglob("*.md")):
            relative = str(path.relative_to(self.world.root / c))
            lines = path.read_text(errors="surrogateescape").split("\n")
            if relative == "docs/log.md":
                starts = [at for at, line in enumerate(lines) if ROW.match(line)] + [len(lines)]
                found += [Doc(relative, lines, at, end, False) for at, end in zip(starts, starts[1:])
                          if TOKEN.search(lines[at])]
            elif re.match(r"docs/(dec|spc|tmp)/", relative) and TOKEN.search(lines[0]):
                found.append(Doc(relative, lines, 0, len(lines), relative.startswith("docs/spc/")))
        return [doc for doc in found if not any(line.startswith(("<<<<<<<", ">>>>>>>")) for line in doc.lines)]

    # -- running tessr, watched -------------------------------------------------------------------------------------
    def run(self, c: str, *argv: str, shell: str = "", quiet: bool = False) -> Ran:
        """One command under the assertions that hold for every command, with the step's fault when one is armed."""
        before = Snapshot(self.world, c)
        fault, self.fault = self.fault, None
        extra = {}
        if fault:
            extra = self.arm(c, fault, before)
        ran = self.world.shell(c, shell) if shell else self.world.t(c, *argv)
        pure = True
        if shell:
            words = shlex.split(shell)
            pure = words[0] == "tessr" and "git" not in words
            ran.argv = words[words.index("tessr"):] if "tessr" in words else words
        if fault:
            self.disarmed(c, fault, extra)
        after = Snapshot(self.world, c, before)
        slack = 30.0 if fault and fault["kind"] == "git" else 0.0  # a mint retries 30 s and 8 times (UG-17.2)
        full = bool(fault) and (fault["kind"] == "disk" or fault.get("mode") in ("full", "fullonce"))
        self.oracle.sound(ran, slack, full)
        self.reported(c, ran, after)
        if fault and fault["kind"] == "disk" and any(
                len(data) and len(data) % 4096 == 0 and before.files.get(path) != data
                for path, data in after.files.items()):
            raise Known("a short write leaves a cut file")
        if pure:
            self.guarded(before, after, ran, extra, fault)
            self.oracle.rewritten(c, before.files, after.files, ran)
        if fault:
            self.recover(c, ran, fault)
        return ran

    def guarded(self, before: Snapshot, after: Snapshot, ran: Ran, extra: dict, fault: dict | None) -> None:
        if ran.argv[1:3] in (["setup", "clear"], ["registry", "move"], ["setup", "agents"]):
            before.files = {path: data for path, data in before.files.items() if path.startswith(("docs/", "notes/"))}
        if extra.get("moved"):
            before.shared = after.shared
        self.oracle.untouched(before, after, ran, f"under {fault}" if fault else "")
        if extra.get("line"):
            stands = any(extra["line"].encode() in data for data in after.files.values())
            self.oracle.counts["edits during a command"] += 1
            if not stands:
                raise Broken(2, "edit-lost", f"{extra['line']!r}, appended to {extra['target']} while "
                                             f"{' '.join(ran.argv)} ran, is in no file [{ran.rc}] {fault}")

    def arm(self, c: str, fault: dict, before: Snapshot) -> dict:
        name = f"{fault['kind']} {fault.get('mode', '')}".strip()
        self.planned[name] += 1
        extra = {}
        if fault["kind"] == "step" and fault["mode"] == "edit":
            r = random.Random(str(fault["k"]))
            named = sorted(path for path in before.files if path.startswith(("docs/", "notes/")))
            if named:
                extra = {"target": r.choice(named), "line": f"typed meanwhile {self.fresh('w')}"}
                fault = {**fault, "more": f"{self.path(c, extra['target'])}\n{extra['line']}\n"}
        if fault["kind"] == "git" and fault["mode"] == "moved":
            other = next(name for name in self.world.names[::-1] if name != c)
            token = self.fresh("t")
            key = random.Random(fault["nth"] * 7 + self.serial["t"]).choice(["dec", "dec", "spc", "log"])
            line = f"cd {shlex.quote(str(self.world.root / other))} && TEAM_CLONE={other} tessr mint {key} 'Raced {token}'\n"
            (self.world.fault / f"{c}.moved").write_text(line)
            extra = {"moved": other, "token": token}
        if fault["kind"] == "disk" and c not in self.world.mounted:
            fault = {"kind": "step", "mode": "full", "k": 1 + fault["kb"]}
        self.world.arm(c, fault)
        return extra

    def disarmed(self, c: str, fault: dict, extra: dict) -> None:
        out = self.world.fault / f"{c}.moved.out"
        said = out.read_text() if out.exists() else ""
        out.unlink(missing_ok=True)
        hits = self.world.disarm(c)
        name = f"{fault['kind']} {fault.get('mode', '')}".strip()
        if hits or fault["kind"] == "disk":
            self.hits[name] += 1
        extra["hit"] = bool(hits) or fault["kind"] == "disk"
        if "edited" not in hits:
            extra.pop("line", None)
        if extra.get("moved") and said:
            self.world.log.append(f"[{extra['moved']}] meanwhile: tessr mint … {extra['token']}: {said.strip()[:400]}")
            for found in re.finditer(rf"^({IDENT})\t(\S+)", said, re.M):
                self.oracle.grant(found[1], extra["token"], "a mint of another clone, meanwhile")
        elif not extra.get("hit"):
            extra.pop("moved", None)

    def reported(self, c: str, ran: Ran, after: Snapshot) -> None:
        """Takes down what the output says was given, retired or returned."""
        words = ran.argv
        if words[:2] == ["tessr", "mint"] and "--plan" not in words and len(words) > 3:
            titles = [words[3], *(words[at + 1] for at, word in enumerate(words) if word == "--also")]
            for found, title in zip(re.findall(rf"^({IDENT})\t\S+", ran.out, re.M), titles):
                self.oracle.grant(found, TOKEN.search(title)[0], " ".join(words))
        if words[:2] == ["tessr", "adopt"] and "--plan" not in words:
            tree = Tree(after.files)
            for ident, path in re.findall(rf"^(?:adopted )?({IDENT})\t(\S+)", ran.out, re.M):
                for token in [token for token, held in tree.docs.items() if held[1] == path and path != "docs/log.md"]:
                    self.oracle.grant(ident, token, " ".join(words))
                    self.unowned.discard(token)
        for old, new in re.findall(rf"^granted ({IDENT}) -> ({IDENT})", ran.out, re.M):
            if token := self.oracle.given.get(old):
                self.oracle.grant(new, token, " ".join(words))
        if words[1:2] in (["sync"], ["draft"]) and ran.rc in (0, 1):
            tree = Tree(after.files)
            for ident, path in re.findall(rf"^(?:granted|adopted)\b.*?({IDENT}) (docs/\S+)", ran.out, re.M):
                for token in [token for token, held in tree.docs.items() if held[1] == path and path != "docs/log.md"]:
                    if token in self.unowned:
                        self.oracle.grant(ident, token, " ".join(words))
                        self.unowned.discard(token)
        for ident in re.findall(rf"^recorded retire\t({IDENT})", ran.out, re.M):
            self.oracle.retired.add(ident)
        for ident in re.findall(rf"^recorded restore\t({IDENT})", ran.out, re.M):
            self.oracle.retired.discard(ident)
            self.oracle.returned.add(ident)
        if words[1:2] == ["retire"] and "--now" in words and ran.rc == 0 and "--plan" not in words:
            self.oracle.retired |= set(re.findall(rf"^({IDENT})\tretired", ran.out, re.M))

    # -- assertion 4 ------------------------------------------------------------------------------------------------
    def choices(self, c: str, line: str) -> list[str]:
        """The commands one `next:` line offers, in order, those a person could type as they stand; a relink that ties
        a number to another document than its own is left out (`relink_next`, a known defect)."""
        line = re.sub(r"; then [^:;]*: ", " && ", line)
        found = []
        for part in line.split("; "):
            match = RUNNABLE.search(part.strip())
            if not match or "<" in match[1] or "…" in match[1]:
                continue
            command = match[1]
            if relink := re.search(rf"tessr relink ({IDENT}) (\S+)", command):
                tree = self.tree(c)
                if self.oracle.given.get(relink[1]) not in {token for token, held in tree.docs.items()
                                                            if held[1] == relink[2]}:
                    self.notes["known: relink_next"] += 1
                    continue
            if re.search(r"tessr (retire|ledger|setup clear|setup horizon)|git (push|reset|checkout|restore|rm)", command):
                if not re.search(r"tessr ledger reset \S+ --plan|git push origin [0-9a-f]{40}:refs/tessera", command):
                    continue
            found.append(command)
        return found

    def follow(self, c: str, ran: Ran, limit: int = 5) -> tuple[Ran, int, str]:
        """(the last command, the steps taken, why it stopped: '' when a command passed)."""
        steps, tried = 0, Counter()
        while ran.rc:
            if ran.rc < 0:
                return ran, steps, "killed"
            if ran.argv[1:2] == ["fix"] and "tessr check lists them" in ran.text or "--plan" in ran.argv:
                return ran, steps, "a person decides"  # `fix` names `check` in its summary, in no next: line
            if not ran.nexts:
                raise Broken(4, "no-next", f"{' '.join(ran.argv)} [{ran.rc}] refuses with no next: line: "
                                           f"{ran.text[-700:]}")
            offers = [offer for line in ran.nexts for offer in self.choices(c, line)]
            offer = next((offer for offer in offers if not tried[offer]), None)
            if offer is None:
                return ran, steps, "said again" if offers else "a person decides"
            if steps == limit:
                return ran, steps, "too many steps"
            tried[offer] += 1
            steps += 1
            self.oracle.counts["next: lines followed"] += 1
            ran = self.run(c, shell=offer)
            pushes = [push[1] for line in ran.nexts if "--plan" in ran.argv and not ran.rc
                      and (push := re.search(r"(git push origin [0-9a-f]{40}:refs/tessera/\S+)$", line))]
            if pushes:  # the plan of a purge or a rewind undone ends on the push that puts the Ledger back (AC-450)
                ran = self.run(c, shell=pushes[0])
                steps += 1
        return ran, steps, ""

    def recover(self, c: str, faulted: Ran, fault: dict) -> None:
        """After a fault: the same command again, then what it prints, then a mint: work goes on."""
        argv = faulted.argv[1:]
        self.world.log.append(f"[{c}] -- the fault {fault} is over: the same command, then work goes on")
        if argv[0] == "mint":
            argv = [TOKEN.sub(lambda _: self.fresh("t"), word) for word in argv]
        if "--digest" not in argv:
            again = self.run(c, *argv)
            _, steps, why = self.follow(c, again)
            if why:
                self.notes[f"after a fault, {argv[0]} {'/'.join(sorted(set(again.codes)))}: {why}"] += 1
        self.goes_on(c, f"after {fault} in {' '.join(argv)}")
        self.oracle.counts["recoveries judged"] += 1

    def goes_on(self, c: str, when: str) -> None:
        """A mint passes, or passes again after the `next:` lines of its refusals, 5 of them at most in all."""
        if self.conflicted(c) or "dec" not in self.tables:
            return
        taken, said = 0, []
        while True:
            ran = self.run(c, "mint", "dec", f"Goes on {self.fresh('t')}")
            if not ran.rc:
                break
            said.append("/".join(sorted(set(ran.codes))))
            if set(ran.codes) == {"E-ADOPT-FLOOR"} and "tmp" not in self.tables and taken < 5:
                self.notes["known: a purge not fetched, whose next: line does not say to fetch"] += 1
                self.run(c, "system", "fetch")
                taken += 5
                continue
            _, steps, why = self.follow(c, ran, 5 - taken)
            taken += steps
            if why or taken >= 5 or not steps:
                raise Broken(4, f"stuck-{said[-1]}", f"{when}: a mint is refused {said}; after {taken} steps: "
                                                     f"{why or 'refused again'}: {ran.text[-900:]}")
        self.oracle.counts["mints that passed after a fault"] += 1
        self.oracle.counts["mints that needed next: lines"] += bool(taken)

    # -- steps: documents -------------------------------------------------------------------------------------------
    def pick(self, c: str, r: random.Random, with_sections: int = 0) -> Doc | None:
        """A document to edit, most often one whose sections somebody cites, or a draft."""
        docs = [doc for doc in self.docs(c) if len(doc.sections) >= with_sections]
        cited = {ident for _, _, _, _, ident, rest in self.tree(c).cites() if rest}
        likely = [doc for doc in docs if (stated := ANY_ID.search(doc.lines[doc.start]))
                  and (stated[0] in cited or "-draft-" in stated[0])]
        return r.choice(likely if likely and r.random() < 0.65 else docs) if docs else None

    def keep(self, c: str, doc: Doc, r: random.Random, renumber: bool = True) -> None:
        if renumber:
            doc.renumber()
        self.save(c, doc.path, doc.text())

    def section(self, doc: Doc, r: random.Random) -> list[str]:
        marker = self.fresh("s")
        marks = "#" * ((3 if doc.path == "docs/log.md" else 2) + (doc.labelled and r.random() < 0.3))
        words = r.choice(["Topic", "Rule", "Limit", "What we keep", "Cost"])
        return [f"{marks} {'1 ' if doc.labelled else ''}{words} {marker}", "", f"The text of {marker}.", ""]

    def do_write(self, c, r):
        if doc := self.pick(c, r):
            doc.head = [*[line for line in doc.head if line.strip()], f"Prose {self.fresh('w')}.", ""]
            self.keep(c, doc, r, False)

    def do_section_add(self, c, r):
        if doc := self.pick(c, r):
            if doc.sections and doc.sections[-1][-1].strip():
                doc.sections[-1].append("")
            if not doc.sections and (not doc.head or doc.head[-1].strip()):
                doc.head.append("")
            doc.sections.append(self.section(doc, r))
            self.keep(c, doc, r)

    def do_section_insert(self, c, r):
        if doc := self.pick(c, r, 1):
            doc.sections.insert(0 if r.random() < 0.6 else r.randrange(len(doc.sections)), self.section(doc, r))
            self.keep(c, doc, r)

    def do_section_remove(self, c, r):
        if doc := self.pick(c, r, 1):
            del doc.sections[r.randrange(len(doc.sections))]
            self.keep(c, doc, r)

    def do_section_swap(self, c, r):
        if doc := self.pick(c, r, 2):
            one, two = r.sample(range(len(doc.sections)), 2)
            doc.sections[one], doc.sections[two] = doc.sections[two], doc.sections[one]
            self.keep(c, doc, r)

    def do_section_rename(self, c, r, body: bool = False):
        if doc := self.pick(c, r, 1):
            section = r.choice(doc.sections)
            if marker := SECTION.search(section[0]):
                marks, title = HEADING.match(section[0]).groups()
                label = LABELLED.match(title)
                section[0] = f"{marks} {label[1] + ' ' if label else ''}Renamed {marker[0]} {self.fresh('v')}"
                if body:
                    section[1:1] = ["", f"Rewritten {self.fresh('w')}."]
            self.keep(c, doc, r)

    def do_section_rewrite(self, c, r):
        self.do_section_rename(c, r, True)

    def do_section_body(self, c, r):
        if doc := self.pick(c, r, 1):
            section = r.choice(doc.sections)
            section[1:1] = ["", f"Added {self.fresh('w')}."]
            self.keep(c, doc, r)

    def do_item_add(self, c, r):
        if doc := self.pick(c, r, 1):
            section = r.choice(doc.sections)
            at = next((at for at, line in enumerate(section) if ITEMS.match(line)), None)
            items = [f"- {'D1. ' if doc.labelled else ''}Item {self.fresh('i')}" for _ in range(r.choice([1, 2, 3]))]
            if at is None:
                section[:] = [*section, *([""] if section[-1].strip() else []), *items, ""]
            else:
                section[at:at] = items
            self.keep(c, doc, r)

    def do_item_shift(self, c, r):
        docs = [(doc, section) for doc in self.docs(c) for section in doc.sections
                if sum(bool(ITEMS.match(line)) for line in section) > 1]
        if docs:
            doc, section = r.choice(docs)
            at = [at for at, line in enumerate(section) if ITEMS.match(line)]
            if r.random() < 0.4:
                del section[r.choice(at)]
            else:
                one, two = r.sample(at, 2)
                section[one], section[two] = section[two], section[one]
            self.keep(c, doc, r)

    def targets(self, c: str) -> list[tuple[str, str]]:
        """Every (address, marker) of the tree a writer may cite: ids that were given to these documents."""
        found = []
        for token, (stated, _, held) in self.tree(c).docs.items():
            ident = self.oracle.ids.get(token) or (stated if self.oracle.given.get(stated) == token else "")
            if stated and "-draft-" in stated and self.oracle.given.get(stated) == token:
                ident = stated
            if ident and ident not in self.oracle.freed:
                found.append((ident, token))
                often = 6 if ident.startswith("SPC") or "-draft-" in ident else 3
                found += [(ident + rest, marker) for rest, marker in held.items() if marker] * often
        return found

    def cite_line(self, c: str, r: random.Random) -> str:
        targets = self.targets(c)
        if not targets:
            return ""
        address, marker = r.choice(targets)
        return f"{self.fresh('c')} means {marker}: {address} here"

    def do_cite(self, c, r):
        lines = [line for line in (self.cite_line(c, r) for _ in range(r.choice([1, 2, 3]))) if line]
        doc = self.pick(c, r)
        if lines and doc and r.random() < 0.55:
            if doc.sections and r.random() < 0.6:
                section = r.choice(doc.sections)
                section[1:1] = ["", *lines]
            else:
                doc.head = [*doc.head, *lines, ""]
            self.keep(c, doc, r, False)
        elif lines:
            where = r.choice(["notes/one.md", "notes/two.md", "src/cache.py"])
            mark = "# " if where.endswith(".py") else ""
            self.save(c, where, self.read(c, where) + "".join(f"{mark}{line}\n" for line in lines))

    def do_twins(self, c, r):
        """Citing lines that differ by the number alone, a block of 2 or 3, in a file of their own."""
        found = {}
        for token, (_, _, held) in self.tree(c).docs.items():
            ident = self.oracle.ids.get(token, "")
            places = [(ident + rest, marker) for rest, marker in held.items() if marker and marker[0] == "s"]
            if ident.startswith("SPC") and ident not in self.oracle.freed and len(places) > 1:
                found[ident] = places
        if found:
            places = found[r.choice(sorted(found))]
            chosen = sorted(r.sample(range(len(places)), min(len(places), r.choice([2, 2, 3]))))
            head = " ".join(f"{self.fresh('c')}={places[at][1]}" for at in chosen)
            block = "\n".join([f"twins {head}:", *(f"It is as {places[at][0]} says." for at in chosen)])
            self.save(c, f"notes/{self.fresh('w')}.md", block + "\n")

    def cite_lines(self, c: str) -> list[tuple[str, str]]:
        return [(path, line) for path, text in self.tree(c).files.items() for line in text.split("\n")
                if CITES.search(line)]

    def do_cite_move(self, c, r):
        if lines := self.cite_lines(c):
            path, line = r.choice(lines)
            self.save(c, path, self.read(c, path).replace(line + "\n", "", 1))
            self.save(c, "notes/moved.md", self.read(c, "notes/moved.md") + line.removeprefix("# ") + "\n")

    def do_cite_drop(self, c, r):
        if lines := self.cite_lines(c):
            path, line = r.choice(lines)
            self.save(c, path, self.read(c, path).replace(line + "\n", "", 1))

    def do_loose_file(self, c, r):
        """A file no commit holds: untracked, or ignored by git."""
        name = r.choice(["notes/draft-{}.md", "notes/{}.ignored", "docs/dec/{}.ignored", "scratch-{}.txt"])
        self.save(c, name.format(self.fresh("w")), f"Only here {self.fresh('w')}\n")

    def do_file_move(self, c, r, edit: bool = False):
        docs = [doc for doc in self.docs(c) if doc.path != "docs/log.md"]
        if docs and not self.conflicted(c):
            doc = r.choice(docs)
            if edit:
                self.save(c, doc.path, doc.text().rstrip("\n") + f"\n\nMoved and edited {self.fresh('w')}.\n")
            stem = ANY_ID.match(doc.path.rsplit("/", 1)[1])
            if stem and "-draft-" not in stem[0]:
                name = re.sub(r"(?:-moved\w*)?\.md$", f"-moved{self.fresh('w')}.md", doc.path)
                self.git(c, "mv", doc.path, name if not doc.path.startswith("docs/spc/")
                         else doc.path.replace("docs/spc/", f"docs/spc/{self.fresh('w')}/"))

    def do_file_move_edit(self, c, r):
        self.do_file_move(c, r, True)

    def do_file_delete(self, c, r):
        docs = [doc for doc in self.docs(c) if doc.path != "docs/log.md"]
        if len(docs) > 2:
            self.path(c, r.choice(docs).path).unlink()

    # -- steps: git -------------------------------------------------------------------------------------------------
    def do_commit(self, c, r, verify: bool = True):
        if self.conflicted(c):
            self.settle(c, r)
        self.git(c, "add", "-A")
        if r.random() < 0.2 and not self.merging(c) and self.ask(c, "diff", "--cached", "--name-only"):
            self.commit_judged(c)
            return
        done = self.git(c, "commit", "-qm", f"Work {self.serial['w']}")
        if done and self.ask(c, "status", "--porcelain"):
            self.done["commits a hook refused"] += 1
            if not verify or r.random() < 0.5:
                self.git(c, "commit", "-qm", f"Work {self.serial['w']}", "--no-verify")

    def do_commit_part(self, c, r):
        changed = [line[3:].strip('"') for line in self.world.git(c, "status", "--porcelain", "-uall", quiet=True,
                                                                  raw=True).splitlines() if "->" not in line]
        if changed and not self.merging(c):
            self.git(c, "add", "--", *r.sample(changed, r.randint(1, len(changed))))
            if r.random() < 0.6:
                self.git(c, "commit", "-qm", "Part of the work", *(["--no-verify"] if r.random() < 0.5 else []))

    def do_amend(self, c, r):
        if not self.merging(c) and self.ask(c, "rev-list", "--count", "origin/main..HEAD") not in ("0", ""):
            self.git(c, "add", "-A")
            self.git(c, "commit", "-q", "--amend", "--no-edit", "--no-verify")

    def do_branch(self, c, r):
        if not self.merging(c):
            self.git(c, "switch", "-q", "-c", f"{c}-{self.fresh('b')}",
                     *(["origin/main"] if r.random() < 0.5 and not self.ask(c, "status", "--porcelain") else []))

    def branches(self, c: str) -> list[str]:
        return [name for name in self.ask(c, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()
                if name != self.current(c)]

    def do_switch(self, c, r):
        if self.merging(c):
            return
        there = [name for name in self.ask(c, "for-each-ref", "--format=%(refname:lstrip=3)",
                                           "refs/remotes/origin").split() if name not in ("HEAD", "main")]
        names = [*self.branches(c), *there]
        if names:
            self.git(c, "switch", "-q", r.choice(names))

    def settle(self, c: str, r: random.Random) -> None:
        """Ends a conflict as a person in a hurry does: one side for each file, or both sides kept, markers out."""
        way = r.choice(["ours", "theirs", "both", "both"])
        self.done[f"conflicts settled by {way}"] += 1
        for path in sorted({line.split("\t")[1] for line in self.ask(c, "ls-files", "-u").splitlines()}):
            text = self.read(c, path)
            if way == "both" and "<<<<<<<" in text:
                self.save(c, path, "\n".join(line for line in text.split("\n")
                                             if not line.startswith(("<<<<<<<", "=======", ">>>>>>>"))))
                self.git(c, "add", "--", path)
            elif self.git(c, "checkout", f"--{way if way != 'both' else 'ours'}", "--", path):
                self.git(c, "rm", "-q", "--cached", "--", path)
                self.git(c, "add", "-A", "--", path)
            else:
                self.git(c, "add", "--", path)

    def joined(self, c: str, r: random.Random, code: int, kind: str, settle: bool = False) -> None:
        """After a merge, a rebase, a pick or a revert: a conflict is settled, given up, or left standing a while."""
        if not code and not self.merging(c):
            self.done[f"{kind} done"] += 1
            return
        if not self.merging(c):
            return
        way = 0.0 if settle else r.random()
        self.done[f"{kind} in conflict"] += 1
        if way < 0.65:
            for _ in range(6):
                self.settle(c, r)
                if kind == "merge":
                    self.git(c, "commit", "-q", "--no-edit", "--no-verify")
                else:
                    self.git(c, "-c", "core.editor=true", kind, "--continue")
                if not self.merging(c):
                    self.done[f"{kind} done"] += 1
                    return
        if way < 0.9 or kind != "merge":
            self.git(c, kind, "--abort")

    def do_merge_main(self, c, r):
        if not self.merging(c):
            self.git(c, "fetch", "-q", "origin")
            self.joined(c, r, self.git(c, "merge", "-q", "--no-edit", "origin/main"), "merge")

    def do_merge_branch(self, c, r):
        names = self.branches(c)
        if names and not self.merging(c):
            self.joined(c, r, self.git(c, "merge", "-q", "--no-edit", r.choice(names)), "merge")

    def do_rebase(self, c, r):
        if not self.merging(c) and self.current(c) != "main":
            self.git(c, "fetch", "-q", "origin")
            self.joined(c, r, self.git(c, "rebase", "-q", "origin/main"), "rebase")

    def do_cherry_pick(self, c, r):
        commits = self.ask(c, "rev-list", "--no-merges", "--branches", "--remotes", "--not", "HEAD").split()
        if commits and not self.merging(c):
            self.joined(c, r, self.git(c, "cherry-pick", r.choice(commits)), "cherry-pick")

    def do_revert(self, c, r):
        commits = self.ask(c, "rev-list", "--no-merges", "-n", "12", "HEAD").split()[:-1]
        if commits and not self.merging(c):
            self.joined(c, r, self.git(c, "revert", "--no-edit", r.choice(commits)), "revert")

    def do_stash(self, c, r):
        if not self.merging(c) and not self.git(c, "stash", "push", "-q", *(["-u"] if r.random() < 0.5 else [])):
            self.done["stashes"] += 1

    def do_unstash(self, c, r):
        if self.ask(c, "stash", "list") and not self.merging(c):
            self.git(c, "stash", "pop", "-q")
            if self.conflicted(c):
                self.settle(c, r)

    def do_pull(self, c, r):
        if self.merging(c):
            return
        self.git(c, "fetch", "-q", "origin")
        if self.current(c) != "main" and not self.ask(c, "status", "--porcelain"):
            self.git(c, "switch", "-q", "main")
        if self.current(c) == "main":
            self.joined(c, r, self.git(c, "merge", "-q", "--no-edit", "origin/main"), "merge")

    def do_push(self, c, r):
        name = self.current(c)
        if name and name != "main":
            self.git(c, "push", "-q", "--force" if r.random() < 0.3 else "--no-force", "origin", f"HEAD:refs/heads/{name}")

    def do_git_fetch(self, c, r):
        self.git(c, "fetch", "-q", "origin")

    def do_discard(self, c, r):
        """The person throws away their own uncommitted work."""
        if not self.merging(c):
            self.git(c, "reset", "-q", "--hard")

    def do_land(self, c, r):
        """A branch, or work done on main, lands as a hosting service lands it, most often behind a green check."""
        if self.merging(c):
            self.do_commit(c, r, False)
        if self.merging(c):
            return
        if self.drafting(c) and self.current(c) != "main" and r.random() < 0.8:
            self.do_validate(c, r)
        self.git(c, "add", "-A")
        self.git(c, "commit", "-qm", f"Work to land {self.serial['w']}", "--no-verify")
        self.git(c, "fetch", "-q", "origin")
        if self.git(c, "merge", "-q", "--no-edit", "origin/main"):
            self.joined(c, r, 1, "merge")
            if self.merging(c) or self.git(c, "merge-base", "--is-ancestor", "origin/main", "HEAD"):
                return
        ran = self.check(c, "HEAD")
        if ran.rc and r.random() < 0.6:
            self.mend(c, r)
            ran = self.check(c, "HEAD")
        if ran.rc and r.random() < 0.85:
            self.done["landings a check held back"] += 1
            return
        tip, way = self.ask(c, "rev-parse", "HEAD"), r.choice(["forward", "merge", "squash", "squash"])
        if way != "forward":
            stamp = [f"Land {c} by {way}", tip + "^{tree}"]
            parents = ["-p", "origin/main", *(["-p", tip] if way == "merge" else [])]
            tip = self.ask(c, "commit-tree", stamp[1], *parents, "-m", stamp[0])
        if self.git(c, "push", "-q", "origin", f"{tip}:refs/heads/main"):
            return
        self.done[f"landings by {way}"] += 1
        self.git(c, "fetch", "-q", "origin")
        self.check(c, "default")
        if r.random() < 0.7:
            self.git(c, "switch", "-q", "main")
            self.git(c, "reset", "-q", "--hard", "origin/main")

    # -- steps: tessr -----------------------------------------------------------------------------------------------
    def check(self, c: str, tree: str = "worktree") -> Ran:
        ran = self.run(c, "check", "--json", *([] if tree == "worktree" else ["--tree", tree]))
        if tree == "worktree":
            commit, files = None, worktree(self.world, c)
        elif tree == "staged":
            return ran
        else:
            commit = self.ask(c, "rev-parse", "origin/main" if tree == "default" else tree)
            files = committed(self.world, c, commit)
        self.oracle.learn(Tree(files), f"{tree} of {c}", self.unowned)
        self.oracle.citations(c, commit, files, ran)
        if ran.rc > 0 and not ran.nexts:
            raise Broken(4, "no-next", f"check [{ran.rc}] refuses with no next: line: {ran.text[-700:]}")
        return ran

    def key(self, r: random.Random) -> str:
        return r.choice([key for key in ("dec", "dec", "spc", "spc", "log", "tmp") if key in self.tables])

    def title(self, r: random.Random) -> str:
        return f"{r.choice(['Use', 'Keep', 'Drop the', 'Why we'])} {self.fresh('t')}"

    def do_mint_dec(self, c, r):
        self.run(c, "mint", "dec", self.title(r))

    def do_mint_spc(self, c, r):
        self.run(c, "mint", "spc", self.title(r))

    def do_mint_log(self, c, r):
        self.run(c, "mint", "log", self.title(r))

    def do_mint_tmp(self, c, r):
        self.run(c, "mint", "tmp", self.title(r))

    def do_declare(self, c, r):
        self.do_configure(c, random.Random(0), True)

    def do_mint(self, c, r):
        return self.run(c, "mint", self.key(r), self.title(r))

    def do_mint_many(self, c, r):
        more = [word for _ in range(r.choice([1, 2])) for word in ("--also", self.title(r))]
        return self.run(c, "mint", self.key(r), self.title(r), *more)

    def do_mint_draft(self, c, r):
        """A draft, then most often its text and a citation of it: a draft worth losing."""
        ran = self.run(c, "mint", self.key(r), self.title(r), "--provisional")
        if ran.rc == 0 and r.random() < 0.75:
            for _ in range(r.choice([1, 2])):
                self.do_section_add(c, r)
            self.do_item_add(c, r)
            self.do_cite(c, r)
            if r.random() < 0.5:
                self.do_commit(c, r, False)

    def do_shift_fix(self, c, r):
        """A cited section moves within its document, and the author has `tessr fix` rewrite its citations."""
        fault, self.fault = self.fault, None
        self.do_commit(c, r, False)
        r.choice([self.do_section_insert, self.do_section_insert, self.do_section_swap, self.do_section_remove,
                  self.do_item_shift, self.do_section_rename])(c, r)
        self.fault = fault
        self.run(c, "fix", *(["--plan"] if r.random() < 0.1 else []))
        if r.random() < 0.6 and not self.merging(c):
            self.do_commit(c, r, False)

    def do_draft_start(self, c, r):
        if self.current(c) in ("main", "") and not self.merging(c):
            self.do_branch(c, r)
        self.run(c, "draft", "start")
        if r.random() < 0.7 and not self.merging(c):
            self.git(c, "add", "--", ".tessera")
            self.git(c, "commit", "-qm", "Draft every act", "--no-verify")

    def digested(self, c: str, *argv: str) -> Ran:
        fault, self.fault = self.fault, None
        plan = self.run(c, *argv, "--plan")
        digest = re.search(r"^digest (\w+)", plan.out, re.M)
        self.fault = fault
        return self.run(c, *argv, "--digest", digest[1]) if digest else self.run(c, *argv)

    def do_validate(self, c, r):
        ran = self.digested(c, "draft", "stop") if r.random() < 0.7 else self.run(c, "draft", "stop")
        if ran.rc == 0:
            self.done["validations"] += 1
            if r.random() < 0.7 and not self.merging(c):
                self.git(c, "add", "-A")
                self.git(c, "commit", "-qm", "Validate the draft", "--no-verify")

    def do_sync(self, c, r):
        ran = self.digested(c, "sync") if r.random() < 0.2 else self.run(c, "sync")
        if ran.rc == 0 and re.search(r"^(granted|recorded|deleted|relinked|rewrote)", ran.out, re.M):
            self.done["syncs that wrote"] += 1
            if r.random() < 0.6 and not self.merging(c):
                self.git(c, "add", "-A")
                self.git(c, "commit", "-qm", "Record what sync wrote", "--no-verify")

    def do_sync_plan(self, c, r):
        self.run(c, "sync", "--plan")

    def known(self, c: str, r: random.Random, landed: bool = False, retired: bool = False) -> str:
        """An id of a document this tree holds, or that main holds; or a retired one."""
        if retired:
            names = sorted(self.oracle.retired - self.oracle.freed)
        else:
            tree = Tree(committed(self.world, c, "origin/main")) if landed else self.tree(c)
            names = sorted(self.oracle.ids[token] for token in tree.docs if token in self.oracle.ids)
            names = [name for name in names if name not in self.oracle.retired | self.oracle.freed]
        return r.choice(names) if names else ""

    def do_retire(self, c, r, *more: str):
        if ident := self.known(c, r):
            ran = self.run(c, "retire", ident, "--force", "--reason", "No longer true", *more)
            if ran.rc == 0 and r.random() < 0.3:
                for doc in self.docs(c):
                    if doc.path != "docs/log.md" and self.oracle.ids.get(TOKEN.search(doc.lines[0])[0]) == ident:
                        self.path(c, doc.path).unlink()

    def do_retire_now(self, c, r):
        self.do_retire(c, r, "--now")

    def do_supersede(self, c, r):
        old, new = self.known(c, r, landed=True), self.known(c, r, landed=True)
        if old and new and old != new:
            self.run(c, "retire", old, "--by", new, "--reason", "Replaced", *(["--now"] if r.random() < 0.4 else []))

    def do_restore(self, c, r):
        if ident := self.known(c, r, retired=True):
            self.run(c, "ledger", "restore", ident)

    def button(self, c: str, *argv: str, key: str) -> Ran:
        """A red button as a person presses it: the plan, then the key typed and the plan's digest."""
        fault, self.fault = self.fault, None
        plan = self.run(c, *argv, "--plan")
        digest = re.search(r"^digest (\w+)", plan.out, re.M)
        self.fault = fault
        self.plan = plan
        return self.run(c, *argv, "--confirm", key, "--digest", digest[1]) if digest and not plan.rc else plan

    def do_restore_now(self, c, r):
        if ident := self.known(c, r, retired=True):
            self.oracle.retired.discard(ident)
            self.oracle.returned.add(ident)
            self.button(c, "ledger", "restore", ident, "--now", key=ident.split("-")[0].lower())

    def do_relink(self, c, r):
        """Ties a moved document back, always to its own number."""
        said = self.run(c, "status", self.key(r), "--json")
        if said.rc:
            return
        tree = self.tree(c)
        paths = {self.oracle.ids.get(token): path for token, (_, path, _) in tree.docs.items()}
        lost = [entry["address"] for entry in json.loads(said.out)["entries"]
                if entry["state"] in ("unbound", "pending") and entry["address"] in paths]
        if lost and "docs/log.md" not in (paths[lost[0]],):
            self.run(c, "relink", lost[0], paths[lost[0]])

    def do_adopt(self, c, r, *more: str):
        key = r.choice(["dec", "spc"])
        token, held = self.fresh("t"), self.oracle.ledger(key)
        number = max(1, (held[0] if held else 0) + r.randint(-1, 3))
        plain = r.random() < 0.5
        name = f"by-hand-{token}" if plain else f"DEC-{number:03}-{token}" if key == "dec" else f"SPC-{number}"
        path = f"docs/{key}/{name}.md"
        if self.path(c, path).exists() or self.path(c, f"docs/{key}").is_dir() and any(
                found.name.startswith(f"{key.upper()}-{number}.") for found in self.path(c, f"docs/{key}").iterdir()):
            return
        self.unowned.add(token)
        self.save(c, path, f"# By hand {token}\n\nText of {token}.\n")
        self.git(c, "add", "--", path)
        ran = self.run(c, "adopt", path, *more)
        if ran.rc and token in self.unowned and r.random() < 0.8:
            self.git(c, "rm", "-q", "-f", "--", path)

    def do_adopt_draft(self, c, r):
        self.do_adopt(c, r, "--provisional")

    def do_fix(self, c, r):
        self.run(c, "fix")

    def broken(self, c: str) -> list[tuple[str, str]]:
        """(address, where its section stands now) for each citation check calls broken, by the text's own markers."""
        said = self.run(c, "check", "--json")
        if not said.out.startswith("{"):
            return []
        at = {tuple(finding["location"].split(":")[:2]) for finding in json.loads(said.out).get("errors", [])
              if finding["code"] == "E-CITE-IDENTITY"}
        tree, found = self.tree(c), []
        for path, number, _, wanted, ident, rest in tree.cites():
            token = self.oracle.given.get(ident)
            if (path, str(number)) in at and rest and token in tree.docs:
                now = next((spot for spot, marker in tree.docs[token][2].items() if marker == wanted), None)
                found.append((ident + rest, ident + now if now else "-"))
        return sorted(set(found))

    def settled_by(self, c: str, r: random.Random, argv: str) -> None:
        """A person's answer to a broken citation, always the true one: where the section went, or that it stayed."""
        pairs = self.broken(c)
        sources = Counter(source for source, _ in pairs)
        pairs = [pair for pair in pairs if sources[pair[0]] == 1]
        if pairs:
            source, target = r.choice(pairs)
            if source == target:
                self.run(c, "fix", "confirm", source)
            elif argv == "renumber":
                self.run(c, "fix", "renumber", f"{source}={target}")

    def do_renumber(self, c, r):
        self.settled_by(c, r, "renumber")

    def do_confirm(self, c, r):
        self.settled_by(c, r, "confirm")

    def mend(self, c: str, r: random.Random) -> None:
        """What a person does with a red check before landing."""
        self.run(c, "fix")
        for _ in range(3):
            self.settled_by(c, r, "renumber")
        self.run(c, "sync")
        self.git(c, "add", "-A")
        self.git(c, "commit", "-qm", "Mend what check found", "--no-verify")

    def do_check(self, c, r):
        self.check(c, r.choice(["worktree", "worktree", "staged", "HEAD", "default"]))

    def do_status(self, c, r):
        self.run(c, "status")
        if self.conflicted(c):
            return
        for key in sorted(self.tables & {"dec", "spc"}):
            self.oracle.bound_right(c, worktree(self.world, c), self.run(c, "status", key, "--json"))

    def do_fetch(self, c, r):
        self.run(c, "system", "fetch")

    def do_hooks(self, c, r):
        self.run(c, "setup", "hooks")

    def do_engine_stop(self, c, r):
        self.run(c, "system", "engine", "stop")

    def do_index_rebuild(self, c, r):
        self.run(c, "system", "index", "rebuild")

    def do_follow_check(self, c, r):
        """A person who does what `check` says, line after line."""
        ran = self.check(c)
        _, steps, why = self.follow(c, ran)
        if why:
            self.notes[f"check, its next: lines followed, {'/'.join(sorted(set(ran.codes)))}: {why}"] += 1

    def alone(self, c: str) -> bool:
        """`c` on a clean main that is the remote's, its work committed aside first, for a change that lands at once."""
        if self.merging(c):
            return False
        if self.ask(c, "status", "--porcelain"):
            if self.current(c) in ("main", ""):
                self.git(c, "switch", "-q", "-c", f"{c}-{self.fresh('b')}")
            self.git(c, "add", "-A")
            self.git(c, "commit", "-qm", "Work put aside", "--no-verify")
        self.git(c, "fetch", "-q", "origin")
        return not (self.git(c, "switch", "-q", "main") or self.git(c, "reset", "-q", "--hard", "origin/main"))

    def do_clash(self, c, r):
        """Two clones change one document at one place; one lands, the other takes it in and settles the conflict."""
        other = r.choice([name for name in self.world.names if name != c])
        if not self.alone(c) or not self.alone(other):
            return
        self.git(c, "switch", "-q", "-c", f"{c}-{self.fresh('b')}")
        ways = [self.do_section_insert, self.do_section_insert, self.do_section_rename, self.do_section_add,
                self.do_section_body, self.do_item_shift, self.do_section_remove, self.do_section_swap]
        seed, ours = r.getrandbits(30), r.choice(ways)
        theirs = ours if r.random() < 0.7 else r.choice(ways)
        for name, way in ((c, ours), (other, theirs)):
            way(name, random.Random(seed))
            if r.random() < 0.6:
                self.do_cite(name, random.Random(seed))
            if r.random() < 0.7:
                self.run(name, "fix")
            self.git(name, "add", "-A")
            self.git(name, "commit", "-qm", f"One side of a clash, in {name}", "--no-verify")
        if self.git(other, "push", "-q", "origin", "HEAD:main"):
            return
        self.git(c, "fetch", "-q", "origin")
        kind = r.choice(["merge", "merge", "rebase", "cherry-pick"])
        code = self.git(c, *{"merge": ("merge", "-q", "--no-edit"), "rebase": ("rebase", "-q"),
                             "cherry-pick": ("cherry-pick",)}[kind], "origin/main")
        self.joined(c, r, code, kind, True)
        self.check(c)
        self.check(c, "HEAD")

    def configure(self, c: str, change) -> bool:
        if not self.alone(c):
            return False
        path = ".tessera/registries.toml"
        self.save(c, path, change(self.read(c, path)))
        self.git(c, "add", "-A")
        self.git(c, "commit", "-qm", "Change the configuration", "--no-verify")
        return not self.git(c, "push", "-q", "origin", "HEAD:main")

    def do_configure(self, c, r, declare: bool = False):
        """A registry `tmp` arrives; or a policy changes."""
        if "tmp" not in self.tables and (declare or r.random() < 0.7):
            if self.configure(c, lambda text: text.rstrip("\n") + "\n" + TEMPORARY):
                self.tables.add("tmp")
                self.oracle.adopted["tmp"] = self.ask(c, "rev-parse", "HEAD")
                self.done["a registry declared"] += 1
                ran = self.run(c, "setup", "converge")
                self.follow(c, ran)
        else:
            policy = r.choice(['\n[policy]\ndraft = "all"\n', ""])
            if self.configure(c, lambda text: re.sub(r"\n\[policy\]\n[^\[]*", "", text).rstrip("\n") + "\n" + policy):
                self.done["a policy changed"] += 1
                self.run(c, "setup", "validate")

    def do_purge(self, c, r):
        """A whole registry ended: its entries retired, its tables withdrawn, its Ledger purged."""
        if "tmp" not in self.tables or not self.alone(c):
            return
        for token, ident in sorted(self.oracle.ids.items()):
            if ident.startswith("TMP-") and ident not in self.oracle.retired | self.oracle.freed:
                fault, self.fault = self.fault, None
                self.run(c, "retire", ident, "--force", "--now", "--reason", "The registry ends")
                self.fault = fault
        if self.configure(c, lambda text: text.replace(TEMPORARY, "").rstrip("\n") + "\n"):
            self.tables.discard("tmp")
            fault, freed = self.fault, {ident for ident in self.oracle.given if ident.startswith("TMP-")}
            self.oracle.freed |= freed
            ran = self.button(c, "ledger", "purge", "tmp", key="tmp")
            self.fault = None
            if ran.rc == 0 and "--confirm" in ran.argv:
                self.done["purges"] += 1
            elif not fault:
                self.notes[f"purge refused {'/'.join(ran.codes)}"] += 1

    def do_reset(self, c, r):
        key = r.choice(sorted(self.tables - {"tmp"}))
        floor = ["--floor", str((self.oracle.ledger(key) or (0,))[0] + 2)] if r.random() < 0.6 else []
        ran = self.button(c, "ledger", "reset", key, *floor, key=key)
        released = set(re.findall(rf"\b{IDENT}\b", " ".join(
            line for line in self.plan.out.splitlines() if line.startswith("released"))))
        if "--confirm" in ran.argv:
            self.oracle.freed |= released
            self.done["resets"] += ran.rc == 0

    def do_move_registry(self, c, r):
        """`registry move`, its configuration landed at once with the files, then undone the same way."""
        if self.alone(c):
            name = r.choice(["{PREFIX}-{n:03}-{title}.md", "{PREFIX}-{n:04}-{title}.md"])
            ran = self.run(c, "registry", "move", "dec", "--template", name)
            if ran.rc == 0:
                self.git(c, "add", "-A")
                self.git(c, "commit", "-qm", "Rename every decision", "--no-verify")
                if not self.git(c, "push", "-q", "origin", "HEAD:main"):
                    self.done["registry moves landed"] += 1
                self.check(c, "HEAD")

    def do_clear(self, c, r):
        """Tessera removed and set up again, by one person, on main."""
        if not self.alone(c) or self.oracle.purged:
            return
        fault, self.fault = self.fault, None
        text = self.read(c, ".tessera/registries.toml")
        first = self.button(c, "setup", "clear", key="team")
        if first.rc or "--confirm" not in first.argv:
            return
        self.git(c, "add", "-A")
        self.git(c, "commit", "-qm", "Leave", "--no-verify")
        self.git(c, "push", "-q", "origin", "HEAD:main")
        self.git(c, "fetch", "-q", "origin")
        self.fault = fault
        before = dict(self.oracle.given)
        self.oracle.given.clear()
        tables, self.tables = self.tables, set()  # no mint can pass here, a fault or not: nothing is declared
        second = self.button(c, "setup", "clear", key=c)  # with no configuration left, the folder's name
        self.tables = tables
        self.done["clears"] += second.rc == 0
        self.fault = None
        self.save(c, ".tessera/registries.toml", text)
        self.git(c, "add", "-A")
        self.git(c, "commit", "-qm", "Come back", "--no-verify")
        self.oracle.adopted = dict.fromkeys(self.tables, self.ask(c, "rev-parse", "HEAD"))
        self.git(c, "push", "-q", "origin", "HEAD:main")
        self.git(c, "fetch", "-q", "origin")
        ran = self.run(c, "setup", "converge")
        self.follow(c, ran)
        landed = {ident for ident in before if (held := self.oracle.ledger(ident.split("-")[0].lower()))
                  and "-draft-" not in ident and int(ident.split("-")[1]) in held[1]}
        self.oracle.given.update({ident: token for ident, token in before.items() if ident in landed})
        self.oracle.freed |= set(before) - landed
        self.oracle.returned |= self.oracle.retired  # a reinstall rebuilds no retirement (UG-18.6)
        self.oracle.retired.clear()
        self.oracle.purged = True

    def do_race(self, c, r):
        """Two commands at once, in two clones or in one."""
        other = r.choice([name for name in self.world.names if name != c] + [c])
        pairs = []
        for name in (c, other):
            words = r.choice([("mint", self.key(r), self.title(r)), ("mint", self.key(r), self.title(r)),
                              ("sync",), ("draft", "stop"), ("system", "fetch"), ("check",)])
            pairs.append((name, list(words)))
        before = {name: Snapshot(self.world, name) for name, _ in pairs}
        fault, self.fault = self.fault, None
        extra = self.arm(c, fault, before[c]) if fault and fault.get("mode") not in ("edit", "moved") else {}
        begun = [self.world.start(name, [str(self.world.root / "bin/tessr"), *words]) for name, words in pairs]
        ended = [self.world.end(name, ["tessr", *words], started) for (name, words), started in zip(pairs, begun)]
        if fault and fault.get("mode") not in ("edit", "moved"):
            self.disarmed(c, fault, extra)
        after = {name: Snapshot(self.world, name) for name, _ in pairs}
        for (name, _), ran in zip(pairs, ended):
            self.oracle.sound(ran, 30.0 if fault else 0.0, bool(fault))
            self.reported(name, ran, after[name])
        for (name, _), ran in zip(pairs, ended):
            self.oracle.untouched(before[name], after[name], ran, "in a race")
            self.oracle.rewritten(name, before[name].files, after[name].files, ran)
        self.done["races in one clone" if c == other else "races of two clones"] += 1

    def found(self, c: str, *words: str) -> tuple[int, set[tuple[str, str]]] | None:
        """(exit, the (code, place) of each error) of one `check --json`; None when it could not judge."""
        ran = self.world.t(c, "check", "--json", *words)
        self.oracle.sound(ran)
        if ran.rc not in (0, 1) or not ran.out.startswith("{"):
            return None
        return ran.rc, {(finding["code"], finding["location"]) for finding in json.loads(ran.out).get("errors", [])}

    def commit_judged(self, c: str) -> None:
        """The staged tree judged, judged by `--changed`, then committed as it stands and judged as that commit."""
        changed = set(self.ask(c, "diff", "--cached", "--name-only", "--no-renames").splitlines())
        moved = re.findall(r"^relink\t(\S+)", self.ask(c, "show", f":{MOVES}"), re.M)
        was = re.findall(r"^relink\t(\S+)", self.ask(c, "show", f"HEAD:{MOVES}"), re.M)
        staged, part = self.found(c, "--tree", "staged"), self.found(c, "--tree", "staged", "--changed")
        self.git(c, "commit", "-qm", f"Work {self.serial['w']}", "--no-verify")
        landed = self.found(c, "--tree", "HEAD")
        if None in (staged, part, landed):
            return
        self.oracle.counts["staged trees judged again once committed"] += 1
        if more := part[1] - staged[1]:
            raise Broken(5, "changed-adds", f"--changed finds {sorted(more)[:4]}, which the full check does not")
        if less := {one for one in staged[1] - part[1] if one[1].split(":")[0] in changed}:
            raise Broken(5, "changed-misses", f"--changed leaves out {sorted(less)[:4]}, in files that are staged")
        if staged[0] and not part[0]:
            self.oracle.limits["known: D1 to D6 of kleio/search-main, --changed passes what check refuses"] += 1
        drafts = {place for code, place in landed[1] if code == "E-CITE-PROVISIONAL"}  # admitted until the commit (AC-277)
        drafts |= set(re.findall(r"^(?:draft\t\S+|adopt)\t(\S+)", self.ask(c, "show", f":{MOVES}"), re.M))
        one, two = ({(code, place) for code, place in held if place not in drafts and code != "E-MOVES-DRAFTING"}
                    for held in (staged[1], landed[1]))
        if one != two:
            if one < two and self.cite_relinked(c, two - one, set(moved) - set(was)):
                self.oracle.limits["known: defect 7 of EPIC.md, a relink not committed hides a broken citation"] += 1
                return
            raise Broken(5, "commit-differs", f"only staged: {sorted(one - two)[:4]}; only committed: "
                                              f"{sorted(two - one)[:4]}")

    def cite_relinked(self, c: str, findings: set[tuple[str, str]], relinked: set[str]) -> bool:
        """Whether each finding is of a citation, on a line of HEAD that cites one of the entries relinked."""
        for code, place in findings:
            path, _, at = place.partition(":")
            number = at.split(":")[0]
            if not relinked or not code.startswith("E-CITE-") or not number.isdigit():
                return False
            text = self.world.git(c, "show", f"HEAD:{path}", check=False, quiet=True, raw=True)[1]
            line = text.split("\n")[int(number) - 1:int(number)]
            if not relinked & set(re.findall(rf"\b{IDENT}\b", "".join(line))):
                return False
        return True

    # -- assertion 5 ------------------------------------------------------------------------------------------------
    def verdict(self, c: str, tree: str) -> tuple:
        ran = self.world.t(c, "check", "--json", *([] if tree == "worktree" else ["--tree", tree]))
        self.oracle.sound(ran)
        if not ran.out.startswith("{"):
            return ran.rc, tuple(sorted(set(ran.codes)))
        answer = json.loads(ran.out)
        said = [f"{name} {finding['code']} {finding['location']} {finding['message']}"
                for name in ("errors", "unfinished") for finding in answer.get(name, [])]
        return ran.rc, tuple(sorted(said))

    def do_compare(self, c, r):
        """One tree, one verdict: in every clone, in a clone made now, and in a copy whose engine starts cold."""
        if r.random() < 0.6 and not self.conflicted(c):
            self.do_section_insert(c, r)  # a tree with a finding is one two engines can disagree on
        world, fresh = self.world, "fresh"
        world.git(world.root, "clone", "-q", str(world.remote), fresh)
        judged = [*world.names, fresh]
        try:
            for name in judged:
                self.world.t(name, "system", "fetch")
            branch = self.current(c)
            if branch and branch != "main" and not self.merging(c):
                self.git(c, "push", "-q", "--force", "origin", f"HEAD:refs/heads/{branch}")
            for name in judged:
                self.git(name, "fetch", "-q", "origin")
            tips = self.ask(fresh, "for-each-ref", "--format=%(objectname)", "refs/remotes/origin").split()
            for tip in random.Random(self.case["seed"]).sample(sorted(set(tips)), min(2, len(set(tips)))):
                said = {name: self.verdict(name, tip) for name in judged}
                self.oracle.counts["trees judged by every clone"] += 1
                if len(set(said.values())) > 1:
                    raise Broken(5, "clones-differ", f"{tip[:12]}: " + differing(said))
            warm = {tree: self.verdict(c, tree) for tree in ("worktree", "staged")}  # its engine has answered above
            world.stop_engine(c)
            cold = world.root / "cold"
            if not self.path(c, ".git/index.lock").exists():
                shutil.copytree(world.root / c, cold, symlinks=True)
                shutil.rmtree(cold / ".git/tessera/index", ignore_errors=True)
                for name in ("engine.json", "engine.lock"):
                    (cold / ".git/tessera" / name).unlink(missing_ok=True)
                for tree, answer in warm.items():
                    world.stop_engine("cold")
                    said = {c: answer, "cold": self.verdict("cold", tree)}
                    self.oracle.counts["trees judged warm and cold"] += 1
                    if len(set(said.values())) > 1:
                        raise Broken(5, "warm-differs", f"{tree}: " + differing(said))
        finally:
            for name in (fresh, "cold"):
                world.stop_engine(name)
                shutil.rmtree(world.root / name, ignore_errors=True)

    # -- the whole case ---------------------------------------------------------------------------------------------
    def prepare(self) -> None:
        """The steps of a setting, in clones that hold nothing yet; the engines are stopped at the end."""
        self.run("a", "setup", "converge")
        self.steps()
        for name in self.world.names:
            self.git(name, "fetch", "-q", "origin")
            self.git(name, "merge", "-q", "--ff-only", "origin/main")
            self.run(name, "status")
            self.world.t(name, "system", "engine", "stop")

    def steps(self) -> None:
        for at, step in enumerate(self.case["steps"]):
            self.at = at
            self.world.clock += 61
            clone = self.world.names[step["c"] % len(self.world.names)]
            self.world.log.append(f"-- step {at}: {step['op']} in {clone}"
                                  + (f", under {step['fault']}" if step.get("fault") else ""))
            if step["op"] in ("purge", "reset", "clear", "move_registry") and self.oracle.purged:
                continue  # known: a reset below a purge's floor or a clear's counter (`rec_reset_below_*`)
            self.fault = step.get("fault")
            getattr(self, f"do_{step['op']}")(clone, random.Random(step["r"]))
            self.fault = None
            self.done[step["op"]] += 1

    def play(self) -> None:
        for name, hooked in zip(self.world.names, self.case["hooks"]):
            if hooked:
                self.run(name, "setup", "hooks")
        self.steps()
        self.at = len(self.case["steps"])
        for name in self.world.names:
            self.check(name, "worktree")
            self.oracle.learn(self.tree(name), f"the working tree of {name}", self.unowned)
        if self.case["compare"]:
            self.do_compare(self.world.names[0], random.Random(0))
        self.oracle.recorded()


def differing(said: dict[str, tuple]) -> str:
    names = list(said)
    first = said[names[0]]
    other = next(name for name in names if said[name] != first)
    only = [sorted(set(one[1]) - set(two[1]))[:4] for one, two in ((first, said[other]), (said[other], first))]
    return f"{names[0]} exits {first[0]}, {other} exits {said[other][0]}; only {names[0]}: {only[0]}; only {other}: {only[1]}"
