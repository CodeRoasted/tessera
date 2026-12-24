"""Is a retitled document the same one? The rule tried: it is another one when, of the lines that the landed text alone
held in its folder, the new text keeps none. Read-only.

    python3 -I binding_replaced.py <git dir> <tip> <folder> <regex of a document's path>

First count, false alarms: every landed document retitled in place on the first-parent history. Second, what it would
catch: each document of the tip put at the place of each of its 20 neighbours by path, as a rebase that keeps the
wrong side does. A landed text with no line of its own is not judged. Lines are compared whole, blanks at the ends removed; headings are no line of the text,
nor is a line that states the document's own number: another document at its place states it too."""
import collections
import re
import subprocess
import sys

GIT, TIP, PLACE, PATTERN = sys.argv[1:]
PATTERN = re.compile(PATTERN)
batch = subprocess.Popen(["git", "-C", GIT, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
known = {}


def git(*args):
    return subprocess.run(["git", "-C", GIT, *args], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def read(blob):
    if blob not in known:
        batch.stdin.write(blob.encode() + b"\n")
        batch.stdin.flush()
        size = int(batch.stdout.readline().split()[2])
        text = batch.stdout.read(size).decode("utf-8", "replace")
        batch.stdout.read(1)
        lines = [line.strip() for line in text.splitlines()]
        head = next((line.lstrip("#").strip() for line in lines if re.match(r"#{1,6}\s+\S", line)), "")
        known[blob] = head, frozenset(line for line in lines if line and not re.match(r"#{1,6}\s", line))
    return known[blob]


def folder(commit):
    out = {}
    for line in git("ls-tree", "-r", commit, "--", PLACE).splitlines():
        meta, path = line.split("\t", 1)
        if PATTERN.match(path):
            out[path] = meta.split()[2]
    return out


def counted(held):
    """For each line, how many documents of the folder hold it."""
    count = collections.Counter()
    for blob in held.values():
        count.update(read(blob)[1])
    return count


def another(count, path, old, new, elsewhere=None):
    """`elsewhere` is the text of a document that `count` holds and that the landed folder would not."""
    number = re.findall(r"\d+", re.sub(r"/README\.md$", "", path).rsplit("/", 1)[-1])
    states = re.compile(rf"(?<!\d)0*{int(number[0])}(?!\d)") if number else None
    beside = read(elsewhere)[1] if elsewhere else frozenset()
    own = {line for line in read(old)[1] if count[line] - (line in beside) == 1
           and (states is None or not states.search(line))}
    return bool(own) and not own & read(new)[1]


log = git("log", "--first-parent", "--diff-merges=first-parent", "--raw", "--no-renames", "--no-abbrev",
          "--format=%x01%H %P", TIP, "--", PLACE)
retitled, wrong = 0, []
for part in log.split("\x01")[1:]:
    head, *rest = part.strip("\n").split("\n")
    parents, held = head.split()[1:], None
    for line in rest:
        if not line.startswith(":"):
            continue
        meta, path = line[1:].split("\t", 1)
        _, _, old, new, status = meta.split()
        if status != "M" or not PATTERN.match(path) or read(old)[0] == read(new)[0]:
            continue
        retitled += 1
        held = held or counted(folder(parents[0]))
        if another(held, path, old, new):
            wrong.append(f"{head[:12]}\t{path}\t{read(old)[0]}\t{read(new)[0]}")
tip = folder(TIP)
whole = counted(tip)
order = sorted(tip)
tried = caught = 0
for at, path in enumerate(order):
    for near in order[max(0, at - 10):at] + order[at + 1:at + 11]:
        if tip[near] != tip[path]:
            tried += 1
            caught += another(whole, path, tip[path], tip[near], tip[near])
print(f"retitled in place {retitled}, called another document {len(wrong)}")
print(f"another document put in place {tried}, called so {caught} ({100 * caught / max(tried, 1):.1f} %)")
print("\n".join(wrong))
