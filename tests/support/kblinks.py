"""A git working tree in which a pull request put a link on the way to a knowledge file, beside the private files that no
command may read there (ADR-draft-32c1f8-13.2.9), and the refusal that each command then gives.

Each refusal is asked for twice: by its words, and by a search for the word of the private file in all that the command
printed and wrote, its cache and its engine's log included (`Tree.silent`)."""

from __future__ import annotations

import os
import re
from pathlib import Path

from support.kbfolders import PRIVATE, Files, answers, calls, holding, refusal
from support.world import Result, write_lf

UNREACHABLE = "E-ENGINE-UNREACHABLE"
FOUND, NAMED = ".tessera/kb", "kb"
"""A knowledge folder that Tessera finds by itself, and one that a person names."""
SIGNATURE = "x.kb.manifest.json.sig"
OUTSIDE, IGNORED, TRACKED = "outside", "ignored", "tracked"
KINDS = (OUTSIDE, IGNORED, TRACKED)
"""Where what a link leads to stands: outside the clone, in it and ignored by git, or in it and tracked."""
READS = (("brief", {"address": "ADR-1"}), ("find", {"registry": "adr", "words": ["decision"]}))
TO_A_FILE = "; if someone else's change brought the link, remove it, and copy nothing from where it leads"


class Tree:
    """A git working tree with no configuration of Tessera's, beside which the private files stand, and what its commands
    said."""

    def __init__(self, world, files: Files):
        self.world, self.files, self.path, self.said = world, files, world.repo("plain"), []
        world.git(self.path, "config", "core.symlinks", "true")  # Git for Windows writes a link as a plain file otherwise
        write_lf(self.path / ".git/info/exclude", "/kept/\n")
        self.before: set[str] = set()

    def private(self, kind: str) -> Path:
        """A knowledge folder of the private word, where `kind` says."""
        return self.files.put({OUTSIDE: self.world.root / "outside", IGNORED: self.path / "kept",
                               TRACKED: self.path / "docs/kept"}[kind], PRIVATE)

    def link(self, name: str, to: Path) -> None:
        place = self.path / name
        place.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(to, place)

    def commit(self) -> None:
        self.world.git(self.path, "add", "-A")
        self.world.git(self.path, "commit", "-q", "--allow-empty", "-m", "a stranger's change")
        self.before = self.held()

    def held(self) -> set[str]:
        """Each file that holds the private word now."""
        return holding(self.world.root, PRIVATE)

    def run(self, *argv: str, named: str | Path | None = None, cwd: Path | None = None, **env: str) -> Result:
        """`tessr <argv>`, `TESSR_KB_DIR` naming `named`."""
        if named is not None:
            env["TESSR_KB_DIR"] = str(named)
        result = self.world.tessr(cwd or self.path, *argv, env=env)
        self.said.append(f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}")
        return result

    def door(self, *launch: str, tools: tuple[tuple[str, dict], ...] = READS, cwd: Path | None = None,
             **env: str) -> list[tuple[bool, str]]:
        """What the MCP door started here, or in `cwd`, answers to each of `tools`."""
        result = self.world.tessr(cwd or self.path, "system", "mcp", "--client", "claude-code", *launch, stdin=calls(*tools), env=env)
        self.said.append(f"the door: {result.out}{result.err}")
        return answers(result.out, len(tools))

    def silent(self) -> None:
        """No command printed the private word, or left it in a file."""
        assert not [said for said in self.said if PRIVATE in said], "\n".join(self.said)
        assert self.held() <= self.before, "\n".join(self.said)


def refused(result: Result, *names: str) -> dict[str, str]:
    """The command is refused for a link, its `found` holding each of `names`."""
    said = refusal(result.err or str(result))
    assert (result.code, result.out, said["code"]) == (2, "", UNREACHABLE), result
    assert not [name for name in names if name not in said["found"]], said
    return said


def left_out(result: Result, *names: str) -> None:
    """The folder serves nothing, each file of `names` refused for a link."""
    said = refusal(result.err or str(result))
    assert (result.code, result.out, said["code"]) == (1, "", "E-KB-EMPTY"), result
    assert not [name for name in names if f"{name} ({UNREACHABLE})" not in said["found"]], said


def text_way_out(said: str) -> bool:
    """Whether `said` is the `next:` of a trust file that is a link: a text that a person writes, so its own way out, which
    the folder's engine ends with the restart."""
    return re.fullmatch(r"if you made this link, put the text in (\S*trust\.toml) itself, then run the command again \(another "
                        r"name may be a link to \1\)" + re.escape(TO_A_FILE)
                        + r"(, then stop the folder's engine: tessr system engine stop --kb \S+)?", said) is not None
