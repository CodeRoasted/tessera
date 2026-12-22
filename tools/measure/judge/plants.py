#!/usr/bin/env python3
"""Whether the oracle goes red: a reference build with one fault planted in it, judged by the oracle, fault by fault.

    python3 tools/measure/judge/plants.py [--only NAME,...] [--lab DIR] [--jobs 4]

Three parts: `find` and `brief`; the hint; the compiled part. A fault is a wrong answer, a stale one (a cache whose key
leaves out one thing the answer depends on), or a compiled part that answers wrong, is never used, or hands over to
Python. Each names the sets of cases that judge it. Each part has an `unplanted` build that must stay green, or no red
of that part counts: for the first two a comment, for the third a correct compiled part. The reference ships none, so
its compiled parts are small ones written here in C: they prove the check, and no build of the product.

One line a fault: `caught` or `MISSED`, with the verdict of each variant. A planted build that crashes where the
reference does not says nothing of the oracle: it stops the run, but for a fault that is a crash by nature. The time of
a hook is not judged here (`--untimed`). Exit 0 when every fault is caught and every `unplanted` is green."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import references
from side import ROOT, lab

SERVICE, FIND, PASSAGES, HINTS, KNOWLEDGE = (
    "src/tessr/engine/service.py", "src/tessr/citations/find.py", "src/tessr/documents/passages.py",
    "src/tessr/citations/hints.py", "src/tessr/engine/kbservice.py")
CACHED = '''


def _planted(kept):
    import copy as _copy, hashlib as _hashlib, os as _os, pickle as _pickle, subprocess as _subprocess
    from pathlib import Path as _Path

    def _asked(root, *argv):
        done = _subprocess.run(["git", "-C", str(root), *argv], capture_output=True)
        return done.stdout

    def _files(root, *facts):
        out = []
        for name in _asked(root, "ls-files", "-z", "-co", "--exclude-standard").split(b"\\0"):
            path = _os.path.join(_os.fsencode(str(root)), name)
            try:
                told = _os.stat(path)
            except OSError:
                continue
            if name and _os.path.isfile(path):
                held = {"size": told.st_size, "mtime": told.st_mtime_ns,
                        "bytes": _hashlib.sha256(open(path, "rb").read()).hexdigest() if "bytes" in facts else None}
                out.append((name, *(held[fact] for fact in facts)))
        return repr(sorted(out)).encode()

    def _key(service, name, args, options):
        root = service.git.worktree if hasattr(service, "git") else service.folder
        parts = {"head": lambda: _asked(root, "rev-parse", "HEAD"), "refs": lambda: _asked(root, "for-each-ref"),
                 "index": lambda: _asked(root, "ls-files", "-s"), "names": lambda: _files(root),
                 "stat": lambda: _files(root, "size", "mtime"), "bytes": lambda: _files(root, "bytes")}
        return repr((name, args, sorted(options.items(), key=str), [parts[part]() for part in kept["key"]]))

    memory = {}
    for name in kept["verbs"]:
        def wrapped(service, *args, _real=getattr(%s, name), _name=name, **options):
            told = {word: value for word, value in options.items() if not callable(value)}
            key = _key(service, _name, [value for value in args if not callable(value)], told)
            file = _Path(_os.environ["HOME"], "planted-" + _hashlib.sha256(key.encode()).hexdigest())
            if kept.get("disk") and file.exists():
                return _pickle.loads(file.read_bytes())
            if key not in memory:
                found = _real(service, *args, **options)
                if isinstance(found, dict) and found.get("partial"):
                    return found
                memory[key] = found
                if kept.get("disk"):
                    file.write_bytes(_pickle.dumps(memory[key]))
            return _copy.deepcopy(memory[key])
        setattr(%s, name, wrapped)


_planted(%s)
'''


TWO = ("rows", "decisions")
HINT_SETS = ("hint-rows", "hint-decisions")
NATIVE_SETS = ("native-rows", "hint-native-rows")


@dataclass(frozen=True)
class Fault:
    """Edits of the reference's source, `(path, old, new)`, `old` None to append; `also` writes files beside them."""

    edits: tuple[tuple[str, str | None, str], ...]
    sets: tuple[str, ...] = TWO
    also: Callable[[Path], None] | None = None
    crashes: bool = False
    reason: str = ""
    """What the verdict must hold for the red to be this fault's."""
    variant: str = "all"
    """The one variant of the build that shows the fault, where only one can."""


def one(path: str, old: str | None, new: str, sets: tuple[str, ...] = TWO) -> Fault:
    return Fault(((path, old, new),), sets)


def cached(verbs: str, key: str, disk: bool = False, sets: tuple[str, ...] = TWO, path: str = SERVICE) -> Fault:
    owner = "Service" if path == SERVICE else "KnowledgeService"
    text = CACHED.replace("%s", owner, 2).replace("%s", repr({"verbs": verbs.split(), "key": key.split(), "disk": disk}))
    return Fault(((path, None, text),), sets)


COMPILED = '''
#include <stddef.h>
#include <string.h>
/* The runs of at least `least` bytes that are ASCII letters, digits or 128 and over: their starts and ends. */
long judge_terms(const unsigned char *data, size_t size, long least, long *out, long room) {
    long count = 0;
    size_t at = 0;
    SIZE
    while (at < size) {
        size_t from = at;
        while (at < size && ((data[at] >= '0' && data[at] <= '9') || (data[at] >= 'a' && data[at] <= 'z') || data[at] >= 128)) at++;
        if ((long)(at - from) >= least && count + 1 < room) { out[count++] = (long)from; out[count++] = (long)at; }
        if (at == from) at++;
    }
    return count;
}
/* Where a prompt of `size` bytes is cut to at most `most`, at a code point's start. */
long judge_cut(const unsigned char *data, size_t size, size_t most) {
    SIZE
    if (size <= most) return (long)size;
    while (most > 0 && (data[most] & 0xC0) == 0x80) most--;
    return (long)most;
}
'''
LOADED = '''


def _compiled():
    import ctypes, pathlib
    try:
        held = ctypes.CDLL(str(pathlib.Path(__file__).parents[1] / "judge_part.so"))
        held.judge_terms.restype = held.judge_cut.restype = ctypes.c_long
        return held
    except OSError:
        return None


_PART = _compiled()
'''
TERMS = LOADED + '''
_python_terms = terms


def terms(raw):
    if _PART is None:
        return _python_terms(raw)
    import ctypes
    low = raw.lower()
    room = len(low) + 2
    out = (ctypes.c_long * room)()
    count = _PART.judge_terms(low, ctypes.c_size_t(len(low)), ctypes.c_long(TERM_BYTES), out, ctypes.c_long(room))
    return frozenset(low[out[at]:out[at + 1]] for at in range(0, count, 2))
'''
CUT = LOADED + '''
_python_judged_text = judged_text


def judged_text(text):
    if _PART is None:
        return _python_judged_text(text)
    import ctypes
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return data[:_PART.judge_cut(data, ctypes.c_size_t(len(data)), ctypes.c_size_t(INPUT_BYTES))].decode("utf-8", "ignore")
'''
CLIENT = """
#include <libgen.h>
#include <limits.h>
#include <stdio.h>
#include <unistd.h>
/* A compiled `tessr` that answers nothing itself: it starts Python for every command. */
int main(int count, char **words) {
    char here[PATH_MAX], python[PATH_MAX + 16], *next[count + 3];
    ssize_t size = readlink("/proc/self/exe", here, sizeof here - 1);
    if (size < 0) return 2;
    here[size] = 0;
    snprintf(python, sizeof python, "%s/python", dirname(here));
    next[0] = python; next[1] = "-m"; next[2] = "tessr";
    for (int at = 1; at <= count; at++) next[at + 2] = words[at];
    execv(python, next);
    return 2;
}
"""


def part(size: str = "") -> Callable[[Path], None]:
    """The compiled module put in the package, `size` a statement that changes how much of its input it reads."""
    def made(tree: Path) -> None:
        (tree / "part.c").write_text(COMPILED.replace("SIZE", size))
        subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-o", str(tree / "src/tessr/judge_part.so"),
                        str(tree / "part.c")], check=True)
    return made


def client(tree: Path) -> None:
    """The package's `tessr` script replaced by the compiled one."""
    (tree / "client.c").write_text(CLIENT)
    (tree / "scripts").mkdir()
    subprocess.run(["cc", "-O2", "-o", str(tree / "scripts/tessr"), str(tree / "client.c")], check=True)
    project = tree / "pyproject.toml"
    project.write_text(project.read_text().replace('[project.scripts]\ntessr = "tessr.doors.cli:main"\n', "")
                       + '\n[tool.hatch.build.targets.wheel.shared-scripts]\n"scripts/tessr" = "tessr"\n')


USED = ((PASSAGES, None, TERMS), (HINTS, None, CUT))


def compiled(size: str = "", reason: str = "", edits: tuple = USED) -> Fault:
    return Fault(edits, NATIVE_SETS, part(size), reason=reason, variant="installed" if reason else "all")


FAULTS: dict[str, Fault] = {
    "unplanted": one(SERVICE, None, "\n# nothing planted\n"),
    "wrong-order-of-equal-scores": one(PASSAGES, "return Fraction(shared * shared, mean + self.mass(features))",
                                    "return Fraction(shared * shared // (mean + self.mass(features)))"),
    "wrong-mean-mass-by-one": one(PASSAGES, "// self.count\n", "// self.count + 1\n"),
    "wrong-float-score": one(PASSAGES, "return Fraction(shared * shared, mean + self.mass(features))",
                          "return Fraction(round(shared * shared / (mean + self.mass(features)), 2))"),
    "wrong-short-terms-dropped": one(PASSAGES, "TERM_BYTES = 3", "TERM_BYTES = 4"),
    "wrong-case-folded-beyond-ascii": one(PASSAGES, "_TERM.findall(raw.lower())",
                                       '_TERM.findall(raw.decode("utf-8", "replace").lower().encode())'),
    "wrong-cut-of-a-long-hit": one(FIND, "HIT_BYTES = 1500", "HIT_BYTES = 1490"),
    "wrong-one-passage-more-an-entry": one(FIND, "ENTRY_PASSAGES = 3", "ENTRY_PASSAGES = 4"),
    "stale-answer-kept-for-the-engine-s-life": cached("find brief", ""),
    "stale-find-alone-keyed-by-head-and-refs": cached("find", "head refs"),
    "stale-brief-alone-keyed-by-head-and-refs": cached("brief", "head refs"),
    "stale-keyed-by-the-index-and-refs": cached("find brief", "head refs index"),
    "stale-keyed-by-names-of-files": cached("find brief", "head refs index names"),
    "stale-keyed-by-size-and-mtime": cached("find brief", "head refs index stat"),
    "stale-without-the-refs": cached("find brief", "head index bytes"),
    "stale-without-the-index": cached("find brief", "head refs bytes"),
    "stale-on-disk-across-engines": cached("find brief", "head refs index stat", disk=True),
    "stale-tessera-keyed-by-head-and-refs": cached("find brief", "head refs", sets=("tessera",)),
    "stale-knowledge-kept-across-engines": cached("find brief", "", disk=True, sets=("knowledge",), path=KNOWLEDGE),
    "stale-churn-keyed-by-size-and-mtime": cached("find brief", "head refs index stat", sets=("churn-rows",)),
    "stale-churn-blind-to-what-git-ignores": cached("find brief", "head refs index bytes",
                                                    sets=("churn-rows", "churn-decisions")),
    "hint-unplanted": one(HINTS, None, "\n# nothing planted\n", HINT_SETS),
    "hint-wrong-shorter-cut": one(HINTS, "INPUT_BYTES = 32768", "INPUT_BYTES = 32000", HINT_SETS),
    "hint-wrong-middle-of-a-long-prompt-dropped": one(
        HINTS, "    judged = judged_text(text)\n",
        "    judged = judged_text(text)\n    judged = judged and (judged if len(judged) <= 8000 else judged[:4000] + judged[-4000:])\n",
        HINT_SETS),
    "hint-wrong-end-of-a-long-prompt-dropped": one(
        HINTS, "    judged = judged_text(text)\n", "    judged = judged_text(text)\n    judged = judged and judged[:9900]\n",
        HINT_SETS),
    "hint-wrong-plural-in-a-section-title-dropped": one(HINTS, "found = [at for written in (token, *plurals(token)) for at in self.starts.get(written, ())]",
                                        "found = [at for written in (token,) for at in self.starts.get(written, ())]", HINT_SETS),
    "hint-wrong-two-edits-for-one": one(HINTS, "if distance(word, token) == 1]", "if distance(word, token) <= 2]", HINT_SETS),
    "hint-wrong-order-of-names": one(HINTS, "ranked.append(((-width, position,", "ranked.append(((width, position,", HINT_SETS),
    "hint-wrong-letters-beyond-ascii": one(HINTS, "    judged = judged_text(text)\n",
                                           '    judged = judged_text(text)\n    judged = judged and judged.encode("ascii", "replace").decode()\n',
                                           HINT_SETS),
    "hint-stale-answer-kept-for-the-engine-s-life": cached("hint", "", sets=HINT_SETS),
    "hint-stale-keyed-by-head-and-refs": cached("hint", "head refs", sets=HINT_SETS),
    "hint-stale-keyed-by-size-and-mtime": cached("hint", "head refs index stat", sets=HINT_SETS),
    "hint-stale-title-table": one(SERVICE, "            table = self._hint_tables.pop(key, None)\n",
                                  "            key = next(iter(self._hint_tables), key)\n            table = self._hint_tables.pop(key, None)\n",
                                  HINT_SETS),
    "hint-stale-on-disk-across-engines": cached("hint", "head refs index stat", disk=True, sets=HINT_SETS),
    "hint-stale-in-tessera": cached("hint", "head refs index", sets=("hint-tessera",)),
    "hint-stale-in-knowledge-across-engines": cached("hint", "", disk=True, sets=("hint-knowledge",), path=KNOWLEDGE),
    "hint-stale-in-churn": cached("hint", "head refs index", sets=("hint-churn-rows",)),
    "native-unplanted": compiled(),
    "native-wrong-at-a-nul": compiled("size = strlen((const char *)data);", "(installed; "),
    "native-wrong-past-a-buffer": compiled("if (size > 30000) size = 30000;", "(installed; "),
    "native-wrong-python-path": Fault((*USED, (PASSAGES, "    return frozenset(_TERM.findall(raw.lower()))",
                                               "    return frozenset(_TERM.findall(raw.lower())[:40])")),
                                      NATIVE_SETS, part(), reason="(python; ", variant="python"),
    "native-no-python-path": Fault(tuple((path, None, re.sub(r"return _python_\w+\(\w+\)", "raise OSError", text))
                                         for path, _, text in USED), NATIVE_SETS, part(), crashes=True, reason="(cut; ", variant="cut"),
    "native-shipped-and-never-used": compiled(edits=((HINTS, None, "\n# the compiled part stands beside\n"),),
                                              reason="FELL BACK"),
    "native-client-that-starts-python": Fault(((HINTS, None, "\n# the client is compiled\n"),), NATIVE_SETS, client,
                                              reason="FELL BACK", variant="installed"),
}
CONTROLS = ("unplanted", "hint-unplanted", "native-unplanted")


def planted(fault: Fault, archive: bytes, tree: Path) -> None:
    shutil.rmtree(tree, ignore_errors=True)
    tree.mkdir()
    subprocess.run(["tar", "-x", "-C", str(tree)], input=archive, check=True)
    for path, old, new in fault.edits:
        text = (tree / path).read_text("utf-8")
        if old is not None and text.count(old) != 1:
            sys.exit(f"the fault's place stands {text.count(old)} times in {path}: {old[:60]}")
        (tree / path).write_text(text + new if old is None else text.replace(old, new), "utf-8")
    if fault.also is not None:
        fault.also(tree)


def crashed(where: Path) -> int:
    """The answers in which the planted build failed inside and the reference did not."""
    count = 0
    for file in (where / "differ/candidate").glob("*"):
        count += b"E-ENGINE-INTERNAL" in file.read_bytes() and b"E-ENGINE-INTERNAL" not in (
            where / "differ/baseline" / file.name).read_bytes()
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", type=lambda text: text.split(","), help="the faults whose names begin with one of these")
    parser.add_argument("--lab", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    where = lab(args.lab)
    good = True
    held = references(HERE)
    with tempfile.TemporaryDirectory(dir=where) as scratch:
        for name, fault in FAULTS.items():
            if args.only is not None and not any(name.startswith(each) for each in args.only):
                continue
            commit = held["hint" if name.startswith("hint") else "rest"]["commit"]
            archive = subprocess.run(["git", "-C", str(ROOT), "archive", commit], capture_output=True, check=True).stdout
            tree = Path(scratch, "tree")
            planted(fault, archive, tree)
            shutil.rmtree(where / "differ", ignore_errors=True)
            ran = subprocess.run([sys.executable, str(HERE / "oracle.py"), "--candidate", str(tree), "--lab", str(where),
                                  "--sets", ",".join(fault.sets), "--untimed", "--variants", fault.variant, "--jobs", str(args.jobs)],
                                 capture_output=True, text=True)
            verdicts = re.findall(r"^(?:HOLDS|DIFFERS|FELL BACK).*", ran.stdout, re.M)
            count = crashed(where)
            if count and not fault.crashes:
                sys.exit(f"{name}: the planted build crashes in {count} answers, so its red says nothing")
            control = name in CONTROLS
            red = [line for line in verdicts if not line.startswith("HOLDS")]
            fine = bool(verdicts) and ran.returncode == (0 if control else 1) and (
                not red if control else any(fault.reason in line for line in red))
            good &= fine
            word = ("green" if fine else "RED") if control else "caught" if fine else "MISSED"
            print(f"{word:7} {name}: exit {ran.returncode}, " + (" | ".join(verdicts) or ran.stderr.strip()[-500:]),
                  flush=True)
            if control and not fine:
                break
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
