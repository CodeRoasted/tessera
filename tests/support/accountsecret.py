"""A file of root's that root alone may read, and what of it another account can read once root's `tessr` has run (ADR-3.2.2)."""

from __future__ import annotations

import json
import secrets

from support.accounts import PYTHON, ROOT, Accounts, refused
from support.linked import way_out

DOCUMENT, CONFIGURATION, MOVES = "docs/notes.md", ".tessera/registries.toml", ".tessera/moves"
SHALLOW, MARKS, FOLDER = ".git/shallow", ".git/tessera/high-water.json", "docs/dec"
FOUND = r"""import json, os, subprocess, sys
root, git, sought, found = sys.argv[1], sys.argv[2], sys.argv[3:], []
for folder, folders, files in os.walk(root):
    for name in files:
        path = os.path.join(folder, name)
        try:
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as file:
                text = file.read()
        except OSError:
            continue
        found += [[path, line] for line in sought if line.encode() in text]
    if "objects" in folders and "HEAD" in files:
        said = subprocess.run([git, "-c", "safe.directory=*", "--git-dir", folder, "cat-file", "--batch-all-objects", "--batch"],
                              capture_output=True).stdout
        found += [[folder + ", an object", line] for line in sought if line.encode() in said]
print(json.dumps(found))
"""
"""Each file, and each git object, that this account can read below a folder and that holds one of the lines."""


class Secret:
    """A file of root's that root alone may read, with a heading, a Citation and a line of random text, and the user's
    clone, which root's `safe.directory` names, in which `place` holds a file or a folder of the user's."""

    def __init__(self, two: Accounts, place: str):
        self.two, self.user = two, two.user
        self.clones = two.root / f"clones-{two.user}"
        self.clone = clone = two.clone(two.user)
        two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-1.\n")
        if place in (MOVES, SHALLOW, MARKS) and not (clone / place).exists():
            two.write(two.user, clone / place, "{}" if place == MARKS else "")
        two.ok(two.user, two.git_program, "add", "docs/notes.md", ".tessera", cwd=clone)
        two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-1.\n\nNot staged yet.\n")
        two.ok(two.user, "rm", str(clone / "docs/dec/DEC-7.md"))
        two.trusts(clone, self.clones / "clone.git")
        self.folder = two.root / "of-root"
        two.as_root("mkdir", "-m", "0700", str(self.folder))
        self.file = self.folder / "secret"
        self.told = (f"Alone {secrets.token_hex(8)}", "DEC-77777", secrets.token_hex(24))
        self.text = f"# {self.told[0]}\n\nSee {self.told[1]}.\n\n{self.told[2]}\n"
        two.write(ROOT, self.file, self.text)
        two.write(ROOT, self.folder / "DEC-1.md", self.text)
        two.as_root("sh", "-c", 'chmod 0600 "$1"/*', "sh", str(self.folder))

    def put(self, place: str, kind: str) -> str:
        """The shell line that puts root's file in the place of the user's, which it sets aside."""
        at, aside = self.clone / place, self.clones / "aside"
        make = {"a link": f'ln -s "{self.file}" "{at}"', "a second name": f'ln "{self.file}" "{at}"',
                "a link to its folder": f'ln -s "{self.folder}" "{at}"'}[kind]
        return f'[ ! -e "{aside}" ] && mv "{at}" "{aside}" && {make}'

    def back(self, place: str) -> str:
        """The shell line that puts the user's own file back."""
        return f'if [ -e "{self.clones / "aside"}" ]; then rm -f "{self.clone / place}"; mv "{self.clones / "aside"}" "{self.clone / place}"; fi'

    def shown(self, said) -> list[str]:
        text = (said.out + said.err).decode("utf-8", "replace")
        return [line for line in self.told if line in text]

    def held(self) -> list:
        """Where the user reads a line of root's file, once root's engine has ended."""
        self.two.kill_engines()
        found = self.two.ok(self.user, PYTHON, "-I", "-c", FOUND, str(self.clones), self.two.git_program, *self.told)
        return json.loads(found)

    def judged(self, said, place: str, kind: str, stands: bool = False) -> bool:
        """Whether the command was refused for what is at `place`; an answer, or that refusal, is all it may give. The line
        of a link at a file that Tessera names is every account's where it `stands` there; where it comes during the
        command, the line of a link of root's passes too, which a test of its own judges."""
        assert not self.shown(said), f"root's command shows a line of root's file, {self.shown(said)}: {said}"
        text = (said.out + said.err).decode("utf-8", "replace")
        assert "E-ENGINE-INTERNAL" not in text and "Traceback" not in text, said
        if "E-ENGINE-UNREACHABLE" not in text:
            return False
        at = self.clone / place
        if kind == "a second name":
            refused(said, found=(str(at), "root"), following=f"run it as {self.user}")
        else:
            following = refused(said, found=str(at))
            own = place in (CONFIGURATION, MOVES)
            if own and (stands or following == f'have {self.user} run this: {way_out(str(at))}'):
                assert following == f'have {self.user} run this: {way_out(str(at))}', said
                return True
            line = f"make {at} a {'folder' if kind == 'a link to its folder' else 'file'} of the clone, not a link, then run the command again"
            assert following in (line, f"have {self.user} run this: {line}"), said
        return True
