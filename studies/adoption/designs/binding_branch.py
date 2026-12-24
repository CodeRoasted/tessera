"""What a branch does to a document before and after it lands. Read-only.

    python3 -I binding_branch.py <git dir> <tip> <folder> <regex of a document's path>

First part, each document a merge commit of the default branch brought: its title where the branch first held it (what a
mint would have been granted) against its title at the landing. A squash or an amend leaves one addition with the second
title: `stopped` counts those that neither bytes nor title prove. Second part, each step of the first-parent history: a
landed document retitled in place, whether the two texts share a line (blank lines, headings and lists of dashes left
out), and a document whose old text stands, byte for byte, at one new path while its own path got other bytes."""
import re
import subprocess
import sys

GIT, TIP, PLACE, PATTERN = sys.argv[1:]
PATTERN = re.compile(PATTERN)
batch = subprocess.Popen(["git", "-C", GIT, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
texts = {}


def git(*args):
    return subprocess.run(["git", "-C", GIT, *args], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def text(blob):
    if blob not in texts:
        batch.stdin.write(blob.encode() + b"\n")
        batch.stdin.flush()
        size = int(batch.stdout.readline().split()[2])
        texts[blob] = batch.stdout.read(size).decode("utf-8", "replace")
        batch.stdout.read(1)
    return texts[blob]


def titles(blob):
    """(the only first-level heading, as `tessr status` prints it; the first heading of any level)"""
    lines, fence = [], False
    for line in text(blob).splitlines():
        if re.match(r" {0,3}(```|~~~)", line):
            fence = not fence
        elif not fence and re.match(r"#{1,6}\s+\S", line):
            lines.append(line.strip())
    ones = [line for line in lines if re.match(r"#\s", line)]
    return ones[0][1:].strip() if len(ones) == 1 else "", lines[0].lstrip("#").strip() if lines else ""


def kept(old, new):
    def body(blob):
        return {line.strip() for line in text(blob).splitlines()
                if line.strip() and not re.match(r"\s*(#|---|\.\.\.|```|~~~|\|[-|: ]+$)", line)}
    return body(old) & body(new)


def steps(*args):
    """(commit, parents, [(status, old, new, path)]) of each commit of `git log`, documents alone."""
    out = git("log", "--reverse", "--topo-order", "--raw", "--no-renames", "--no-abbrev", "--format=%x01%H %P", *args,
              "--", PLACE)
    for part in out.split("\x01")[1:]:
        head, *rest = part.strip("\n").split("\n")
        commit, *parents = head.split()
        found = []
        for line in rest:
            if line.startswith(":"):
                meta, path = line[1:].split("\t", 1)
                _, _, old, new, status = meta.split()
                if PATTERN.match(path):
                    found.append((status, old, new, path))
        yield commit, parents, found


n = {}
shown = []


def add(kind, *what):
    n[kind] = n.get(kind, 0) + 1
    if what:
        shown.append("\t".join((kind,) + what))


for commit, parents, found in steps("--first-parent", "--diff-merges=first-parent", TIP):
    added = {path: new for status, _, new, path in found if status == "A"}
    if len(parents) > 1 and added:
        first = {}
        for _, _, inner in steps("--no-merges", f"{parents[0]}..{parents[1]}"):
            for status, _, new, path in inner:
                if path in added and status == "A":
                    first.setdefault(path, new)
        for path, new in added.items():
            if path not in first:
                add("landed by a merge, added inside a merge commit: left out")
                continue
            add("landed by a merge")
            (one, head), (one2, head2) = titles(first[path]), titles(new)
            if first[path] == new:
                continue
            add("  of them, text changed on the branch")
            if head != head2:
                add("  of them, first heading changed on the branch")
            if not one or one != one2:
                add("  stopped if squashed: neither bytes nor the title tessr prints", commit[:12], path, one, one2)
                if not one:
                    add("    of those, tessr prints no title")
    olds = {old: path for status, old, _, path in found if status == "M"}
    copies = {}
    for path, new in added.items():
        copies.setdefault(new, []).append(path)
    for status, old, new, path in found:
        if status != "M":
            continue
        add("a landed document edited")
        if len(copies.get(old, ())) == 1:
            add("old text at one new path, other bytes at the old", commit[:12], path, copies[old][0], titles(new)[1])
        if titles(old)[1] != titles(new)[1]:
            add("a landed document retitled")
            if not kept(old, new):
                add("  of them, no line in common", commit[:12], path, titles(old)[1], titles(new)[1])
for kind, count in n.items():
    print(f"{count:6} {kind}")
print("\n".join(shown))
