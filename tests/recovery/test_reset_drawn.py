"""Two clones that mint, adopt, reset and purge at once, while the remote's Ledger is set back under them, drawn by a seed
(ADR-2.2, *Never twice*; ADR-13.2): no number is ever given to two documents, and no reset releases the number of a
document whose name states it.

"At once" is made exact, so that a seed always draws one run: the whole command of one clone runs inside the first push
of the other's, between the last read of the first and its write (`Drawn.race`). A Ledger is set back only once git brought its
head to both clones: what no clone holds is the limit that ADR-2.4 states."""

from __future__ import annotations

import json
import random
import re
import shutil
import sys

import pytest

from support.held import three
from support.installed import CONFIGURATION, edit, land
from support.paste import printed_nexts
from support.stale import ALLOC, RESET
from support.world import Result, command_shim, path_first, write_lf

RACE = """import json, os, subprocess, sys
argv, armed = sys.argv[1:], {armed!r}
if "push" in argv and any("refs/tessera/" in word for word in argv) and os.path.exists(armed):
    with open(armed, encoding="utf-8") as told:
        asked = json.load(told)
    os.remove(armed)
    ran = subprocess.run(asked["argv"], cwd=asked["cwd"], env=asked["env"], input=b"", capture_output=True)
    with open({done!r}, "w", encoding="utf-8") as answer:
        json.dump([ran.returncode, ran.stdout.decode(), ran.stderr.decode()], answer)
sys.exit(subprocess.run([{real!r}, *argv]).returncode)
"""
MAY_REFUSE = re.compile(r"E-(ALLOC-(REGRESSION|LANDED|CONTENTION|RACE)|RESET-(MOVED|HISTORY|CONFIRM)|PURGE-MOVED|PUSH-REFUSED)")
"""What a command that lost a race, or met a Ledger set back, may say. Any other refusal is a defect."""


class Drawn:
    """The two clones, the draw, and what every number was given to."""

    def __init__(self, world, seed: int):
        self.world, self.held, self.draw = world, three(world, granted=True, notes=True), random.Random(seed)
        self.clones = {"a": self.held.a, "b": self.held.b}
        self.given: dict[str, str] = {f"DEC-{number}": "the first decisions" for number in (1, 2, 3)}
        self.unnumbered: set[str] = set()
        self.told: list[str] = []
        self.behind = False
        self.armed, self.done = world.root / "armed", world.root / "raced"
        shim = command_shim(world.root / "racing", "git",
                            RACE.format(armed=str(self.armed), done=str(self.done), real=shutil.which("git")))
        world.env["PATH"] = path_first(shim.parent, world.env["PATH"])
        self.count = 0

    def history(self) -> str:
        return "\n".join(self.told)

    def run(self, clone: str, *argv: str) -> Result:
        result = self.world.tessr(self.clones[clone], *argv)
        self.judge(clone, argv, result)
        return result

    def judge(self, clone: str, argv: tuple[str, ...], result: Result) -> None:
        """What `argv` did is told, and what it gave or released is held against all that was given before."""
        self.told.append(f"{clone}$ tessr {' '.join(argv)}  -> {result.code} {(result.out + result.err).strip()[:300]}")
        if result.code != 0:
            assert MAY_REFUSE.search(result.out + result.err), self.history()
            return
        if argv[0] == "mint":
            self.gave(json.loads(result.out)["id"], f"{argv[2]} of {clone}")
        elif argv[0] == "adopt":
            [entry] = re.findall(r"\badopted (DEC-\d+)\t", result.out)
            self.gave(entry, f"{argv[1]} of {clone}")
            self.unnumbered.add(entry)
        elif argv[:2] == ("ledger", "reset"):
            answer = json.loads(result.out)
            live = set(re.findall(r"\bDEC-\d+\b", json.dumps(answer["released"]))) & (set(self.given) - self.unnumbered)
            assert not live, f"a reset releases {sorted(live)}, whose documents state their numbers\n{self.history()}"

    def gave(self, entry: str, what: str) -> None:
        assert entry not in self.given, f"{entry} given twice: to {self.given[entry]}, then to {what}\n{self.history()}"
        self.given[entry] = what

    # -- the acts ------------------------------------------------------------------------------------------------

    def minting(self, clone: str) -> tuple[str, ...]:
        self.count += 1
        return ("mint", "adr", f"Title {self.count}", "--json")

    def adopting(self, clone: str) -> tuple[str, ...]:
        self.count += 1
        path = f"docs/adr/loose-{'x' * self.count}.md"  # no digit: its name states no number
        (self.clones[clone] / "docs/adr").mkdir(parents=True, exist_ok=True)
        write_lf(self.clones[clone] / path, f"# A loose document\n\nIts text is {self.count} words long.\n")
        return ("adopt", path)

    def resetting(self, clone: str) -> tuple[str, ...]:
        """The apply of a reset planned now, every head that git holds joined: above every number given, or with no floor,
        where what it joins alone says where the numbers go on."""
        floor = max(int(entry.split("-")[1]) for entry in self.given) + self.draw.randint(1, 3)
        options: tuple[str, ...] = ("--floor", str(floor)) if self.draw.random() < 0.5 else ()
        planned = self.world.tessr(self.clones[clone], *RESET, *options, "--plan", "--json")
        if planned.code != 0:
            text = self.world.tessr(self.clones[clone], *RESET, *options, "--plan")
            assert "E-RESET-HISTORY" in text.err, text.err + self.history()
            [line] = printed_nexts(text.err)
            joined = re.findall(r"--include ([0-9a-f]{40,64})", line)
            options += tuple(word for head in joined for word in ("--include", head))
            planned = self.world.tessr(self.clones[clone], *RESET, *options, "--plan", "--json")
            assert planned.code == 0, planned.out + self.history()
        return (*RESET, *options, "--confirm", "adr", "--digest", planned.json()["digest"], "--json")

    def act(self, clone: str, kind: str) -> tuple[str, ...]:
        return {"mint": self.minting, "adopt": self.adopting, "reset": self.resetting}[kind](clone)

    def race(self) -> None:
        """The command of one clone whole inside the first push of the other's."""
        first, second = self.draw.sample(["a", "b"], 2)
        outer = self.act(first, self.draw.choice(["mint", "reset", "mint"]))
        inner = self.act(second, self.draw.choice(["mint", "adopt", "reset"]))
        self.done.unlink(missing_ok=True)
        write_lf(self.armed, json.dumps({"argv": [sys.executable, "-m", "tessr", *inner], "cwd": str(self.clones[second]),
                                         "env": {**self.world.env}}))
        result = self.world.tessr(self.clones[first], *outer)
        if self.armed.exists():  # refused before it pushed
            self.armed.unlink()
        else:
            self.told.append(f"inside the push of {first}:")
            self.judge(second, inner, Result(*json.loads(self.done.read_text("utf-8"))))
        self.judge(first, outer, result)

    def lose(self) -> None:
        """One clone gives two numbers, and git alone brings the newest head to the other; then the remote's Ledger goes one
        or two commits back, and the other clone, whose mark is not above that place, mints."""
        writer, other = self.draw.sample(["a", "b"], 2)
        self.joined()
        for _ in range(2):
            self.run(writer, *self.minting(writer))
        self.fetch()
        head = self.held.head()
        to = self.draw.choice(self.world.git(self.held.remote, "rev-list", "--first-parent", head).splitlines()[1:3])
        self.held.set_to(to)
        self.told.append(f"the remote's Ledger goes from {head[:12]} back to {to[:12]}")
        self.fetch()
        self.behind = True
        self.run(other, *self.minting(other))

    def joined(self) -> None:
        """A Ledger that was set back is joined, by the clones in turn."""
        for clone in ("a", "b") * 2:
            if self.behind:
                self.behind = self.run(clone, *self.act(clone, "reset")).code != 0
        assert not self.behind, "no reset joined the Ledger\n" + self.history()

    def fetch(self) -> None:
        for repo in self.clones.values():
            self.world.git(repo, "fetch", "-q", "origin")

    def reset(self) -> None:
        clone = self.draw.choice(["a", "b"])
        done = self.run(clone, *self.act(clone, "reset"))
        self.behind = self.behind and done.code != 0

    def purge(self) -> None:
        """`adr` withdrawn, purged and declared again by one clone; every document of it ends. A Ledger that was set back
        is joined first: a purge records the counter of the Ledger it deletes."""
        self.joined()
        clone = self.draw.choice(["a", "b"])
        repo = self.clones[clone]
        self.world.git(repo, "clean", "-qfd", "docs")
        self.world.git(repo, "pull", "-q", "--ff-only", "origin", "main")
        text = (repo / CONFIGURATION).read_text("utf-8")
        edit(repo / CONFIGURATION, text[text.index("\n[registries.adr]"):text.index("\n[registries.notes]")], "")
        self.world.git(repo, "rm", "-rq", "--ignore-unmatch", "docs/adr")
        land(self.world, repo, "adr is withdrawn")
        planned = self.world.tessr(repo, "ledger", "purge", "adr", "--plan", "--json")
        assert planned.code == 0, planned.out + self.history()
        self.run(clone, "ledger", "purge", "adr", "--confirm", "adr", "--digest", planned.json()["digest"])
        write_lf(repo / CONFIGURATION, text)
        land(self.world, repo, "adr is declared again")
        for other in self.clones.values():
            self.world.git(other, "clean", "-qfd", "docs")
            self.world.git(other, "pull", "-q", "--ff-only", "origin", "main")
        started = self.world.tessr(repo, "setup", "converge")
        assert started.code == 0, started.err + self.history()
        self.unnumbered |= set(self.given)  # ended: no document of theirs is live


@pytest.mark.parametrize("seed", range(4))
def test_no_number_is_given_twice_and_no_reset_releases_the_number_of_a_live_document(world, seed):
    # refs: ADR-2.2, ADR-13.2, AC-draft-63bdd2-5, AC-draft-592518-1
    drawn = Drawn(world, seed)
    acts = ["mint"] * 3 + ["adopt"] + ["reset"] + ["race"] * 3 + ["lose"] + ["purge"]
    drawn.draw.shuffle(acts)
    acts += ["lose"]
    before = len(drawn.given)
    for act in acts:
        if act in ("mint", "adopt"):
            clone = drawn.draw.choice(["a", "b"])
            drawn.run(clone, *drawn.act(clone, act))
        else:
            getattr(drawn, act)()
    for clone in ("a", "b"):  # each owner joins what is left out, and both clones go on
        drawn.run(clone, *drawn.act(clone, "reset"))
        drawn.run(clone, *drawn.act(clone, "mint"))
    assert ALLOC in world.remote_refs(drawn.held.remote)
    assert len(drawn.given) >= before + 4, "the draw gave too few numbers to prove anything\n" + drawn.history()
