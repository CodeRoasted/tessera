"""The README's terminal animation, `docs/readme/tessera-cast.svg`, from a real run of the build beside this script.

    python3 tools/readme_cast.py [--check]

It builds tools/readme_demo.py's repository in a temporary folder, with a bare remote beside it, a home of its own,
no system git configuration, fixed identities and dates, UTC and a UTF-8 locale, every `tessr` the `src/` beside this
script; then it runs the scene, each command at a pseudo-terminal `COLUMNS` wide, so `tessr` colours what it prints
as it does for a person:

1. `tessr brief DEC-1`: the record's text, what it cites, and what cites it, its section `Decision` among them;
2. an edit that renames that heading in place, and a commit the hook refuses `E-CITE-STALE`, its `next:` the fix;
3. `tessr fix`, which rewrites both citations, and the same commit, which passes.

Each command must exit as the scene says, or nothing is written. The SVG shows the run as a dark terminal, two
screens, each command typed then its output, looping; a line longer than `COLUMNS` wraps as a terminal wraps it. The
run is deterministic, so two runs write the same bytes: the commits are dated and signed alike, and the temporary
folder's path appears in no output; the one value that differs, the digest of the Ledger heads a stamp read, is shown
masked, `ledgers xxxxxxxxxxxx`.

Run with `--check`, it writes nothing and exits 1 when the SVG it would write differs from the one in the tree. That
check is the release step's, run before a release: the suite does not judge whether the SVG in the tree is this build's
run (tests/system/test_readme_cast.py holds only that a run's SVG shows what the run printed), so a change to what
`tessr` prints lands without the README, and the release brings the SVG up to date, `python3 tools/readme_cast.py`,
when `--check` finds it differs.
Exit 0: written, or the same. Exit 1: a step or a command exited other than expected, or `--check` found a
difference; standard error says which."""

from __future__ import annotations

import argparse
import fcntl
import os
import pty
import re
import select
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
from dataclasses import dataclass
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from readme_demo import IDENTITY, Failed, build, run

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
SVG = REPO / "docs/readme/tessera-cast.svg"
COLUMNS = 100
"""The terminal's width, in characters: a longer line wraps."""
COMMAND_SECONDS = 120


@dataclass(frozen=True)
class Step:
    command: str
    exits: int


SCREENS = (
    (Step("tessr brief DEC-1", 0),),
    (Step("sed -i.bak 's/^## Decision$/## Store/' docs/decisions/DEC-1.md", 0),
     Step('git commit -am "Rename the decision"', 1),
     Step("tessr fix", 0),
     Step('git commit -am "Rename the decision"', 0)),
)
"""The scene: each screen's commands, in the order typed, each with the exit it must have."""


@dataclass(frozen=True)
class Shot:
    """One command of the scene as it ran: what was typed, its exit, and what the terminal showed, each line's end LF,
    its colour kept as the escape sequences `tessr` wrote; `render` masks its Ledger digests."""

    command: str
    exits: int
    shown: str


LEDGERS = re.compile(r"(?<=\bledgers )[0-9a-f]{12}(?![0-9A-Za-z])")
"""The digest of the Ledger heads a stamp read (ADR-26.2.8): each Ledger commit names the clone that wrote it, by an id
drawn at random when the clone was made, so this digest differs on every run, and the SVG shows it as `MASK`."""
MASK = "x" * 12

SGR = re.compile("\x1b\\[([0-9;]*)m")
"""A Select Graphic Rendition sequence: the only escape sequence `tessr` writes (its `_Paint`), and git none here."""


def environment(root: Path) -> dict[str, str]:
    """The run's fixed environment under `root`: a `tessr` on the `PATH` that runs the build beside this script."""
    bin_ = root / "bin"
    bin_.mkdir()
    shim = bin_ / "tessr"
    shim.write_bytes(f"#!/bin/sh\nPYTHONPATH={shlex.quote(str(SRC))} exec {shlex.quote(sys.executable)} -m tessr "
                     '"$@"\n'.encode("utf-8"))
    shim.chmod(0o755)
    (root / "home").mkdir()
    git = Path(shutil.which("git") or "/usr/bin/git").parent
    return {"HOME": str(root / "home"), "GIT_CONFIG_NOSYSTEM": "1", "TZ": "UTC", "LC_ALL": "C.UTF-8",
            "TERM": "xterm-256color", "PATH": os.pathsep.join([str(bin_), str(git), "/usr/bin", "/bin"]), **IDENTITY}


def at_terminal(command: str, cwd: Path, env: dict[str, str]) -> tuple[int, str]:
    """`command` run under `sh` with its standard streams on a pseudo-terminal `COLUMNS` wide: its exit, and what the
    terminal showed, each line's end LF."""
    main, side = pty.openpty()
    fcntl.ioctl(side, termios.TIOCSWINSZ, struct.pack("HHHH", 40, COLUMNS, 0, 0))
    process = subprocess.Popen(["sh", "-c", command], cwd=cwd, env=env, stdin=side, stdout=side, stderr=side,
                               start_new_session=True)
    os.close(side)
    shown = b""
    started = time.monotonic()
    try:
        while True:
            if time.monotonic() - started > COMMAND_SECONDS:
                process.kill()
                raise Failed(f"{command} had not exited {COMMAND_SECONDS} s after it started; the terminal showed "
                             f"{shown.decode('utf-8', 'replace')!r}")
            ready, _, _ = select.select([main], [], [], 1)
            if not ready:
                continue
            try:
                data = os.read(main, 65536)
            except OSError:
                break
            if not data:
                break
            shown += data
    finally:
        os.close(main)
    return process.wait(timeout=COMMAND_SECONDS), shown.decode("utf-8").replace("\r\n", "\n")


def cast(root: Path) -> tuple[tuple[Shot, ...], ...]:
    """The scene run in `root`, an empty folder: each screen's shots. The engine it started is stopped at the end."""
    env = environment(root)
    clone = root / "acme"
    tessr = ["tessr"]
    try:
        build(clone, root / "acme.origin.git", env, tessr)
        screens = []
        for screen in SCREENS:
            shots = []
            for step in screen:
                exits, shown = at_terminal(step.command, clone, env)
                if exits != step.exits:
                    raise Failed(f"{step.command} exited {exits}, not {step.exits}; the terminal showed:\n{shown}")
                if str(root) in shown:
                    raise Failed(f"{step.command} printed the temporary folder's path:\n{shown}")
                shots.append(Shot(step.command, exits, shown))
            screens.append(tuple(shots))
        return tuple(screens)
    finally:
        if clone.is_dir():
            run([*tessr, "system", "engine", "stop"], clone, env)


def masked(text: str) -> str:
    """`text` with each Ledger digest written `MASK`: the one part of the run that differs from one run to the next."""
    return LEDGERS.sub(MASK, text)


def lines(text: str) -> list[str]:
    """The lines of `text`, a terminal's output whose last line ends LF."""
    return text[:-1].split("\n") if text.endswith("\n") else text.split("\n") if text else []


def plain(text: str) -> str:
    """`text` with every colour sequence removed."""
    return SGR.sub("", text)


# -- the SVG ---------------------------------------------------------------------------------------------------------

FONT = 14
CW = FONT * 0.6
"""A character's advance, in the SVG's units: every row's `textLength` is its characters times this, so columns line
up and the typed command's cursor lands on its character whatever monospace font the viewer has."""
LH = 19
PAD = 16
BAR = 30
TYPE = 0.045
"""Seconds per typed character."""
AFTER_TYPING = 0.45
PER_ROW = 0.025
BETWEEN = 1.0
HOLD = (7.0, 9.0)
"""Seconds each screen stays whole before the next, or the loop's start: the brief is read, the refusal and its fix."""
START = 0.6

THEME = {"bg": "#0d1117", "bar": "#161b22", "edge": "#30363d", "fg": "#c9d1d9", "dim": "#8b949e",
         "prompt": "#3fb950", "31": "#ff7b72", "32": "#3fb950", "33": "#d29922", "36": "#39c5cf"}
"""The dark theme: a colour for each `tessr` colour (red, green, yellow, cyan), bold drawn bold."""


@dataclass(frozen=True)
class Row:
    """One row of the terminal: its spans, each `(sgr codes, text)`, and how it shows: a typed command (`"c"`), the
    first row of an output line (`"o"`), or a row an output line wrapped onto (`"w"`)."""

    kind: str
    spans: tuple[tuple[frozenset[str], str], ...]

    @property
    def text(self) -> str:
        return "".join(text for _, text in self.spans)


def rows_of(line: str, kind: str) -> list[Row]:
    """`line`, its colour sequences read, as the rows a terminal `COLUMNS` wide shows it on; each sequence `tessr`
    writes opens and closes on its line, so a line starts plain."""
    spans: list[tuple[frozenset[str], str]] = []
    codes: frozenset[str] = frozenset()
    at = 0
    for match in SGR.finditer(line):
        if match.start() > at:
            spans.append((codes, line[at:match.start()]))
        parameters = match.group(1).split(";")
        codes = frozenset() if parameters in ([""], ["0"]) else codes | set(parameters)
        at = match.end()
    if at < len(line):
        spans.append((codes, line[at:]))
    rows: list[Row] = []
    current: list[tuple[frozenset[str], str]] = []
    width = 0
    for style, text in spans:
        while text:
            room = COLUMNS - width
            if room == 0:
                rows.append(Row(kind if not rows else "w", tuple(current)))
                current, width = [], 0
                continue
            current.append((style, text[:room]))
            width += len(text[:room])
            text = text[room:]
    rows.append(Row(kind if not rows else "w", tuple(current)))
    return rows


def _discrete(attribute: str, values: list[str], times: list[float], total: float) -> str:
    """An animation of `attribute` through `values`, each from its time in seconds, looping every `total` seconds."""
    keys = ";".join(f"{time / total:.4f}" for time in times)
    return (f'<animate attributeName="{attribute}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite" '
            f'values="{";".join(values)}" keyTimes="{keys}"/>')


def _spans(row: Row) -> str:
    out = []
    for codes, text in row.spans:
        colour = next((THEME[code] for code in ("31", "32", "33", "36") if code in codes), None)
        attributes = (f' fill="{colour}"' if colour else "") + (' font-weight="bold"' if "1" in codes else "")
        out.append(f"<tspan{attributes}>{escape(text, quote=False)}</tspan>" if attributes else
                   escape(text, quote=False))
    return "".join(out)


def _text(row: Row, x: float, y: float, extra: str = "") -> str:
    length = f' textLength="{len(row.text) * CW:.1f}" lengthAdjust="spacingAndGlyphs"' if row.text else ""
    return f'<text class="{row.kind}" x="{x:.1f}" y="{y:.1f}"{length}>{_spans(row)}{extra}</text>'


def render(screens: tuple[tuple[Shot, ...], ...]) -> str:
    """The SVG of `screens`: a terminal window, each screen in turn, each command typed at its prompt and then its
    output, row by row; then the next screen, and the loop again."""
    laid: list[list[tuple[str, Row | None, float, float]]] = []
    """Per screen, each element: ("prompt" | "row", the row, the time it appears, the time its typing ends)."""
    clock = START
    starts, ends = [], []
    for at, screen in enumerate(screens):
        starts.append(clock)
        items: list[tuple[str, Row | None, float, float]] = []
        for shot in screen:
            typed = Row("c", ((frozenset(), shot.command),))
            items.append(("command", typed, clock, clock + len(shot.command) * TYPE))
            clock += len(shot.command) * TYPE + AFTER_TYPING
            for line in lines(masked(shot.shown)):
                for row in rows_of(line, "o"):
                    items.append(("row", row, clock, clock))
                    clock += PER_ROW
            clock += BETWEEN
        items.append(("idle", None, clock - BETWEEN + PER_ROW, 0.0))
        clock += HOLD[at] - BETWEEN
        ends.append(clock)
        laid.append(items)
    total = clock
    height_rows = max(len(items) for items in laid)
    width = COLUMNS * CW + 2 * PAD
    height = BAR + PAD + height_rows * LH + PAD
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
           f'viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="tessr brief, a commit refused '
           f'E-CITE-STALE, tessr fix, and the commit passing">',
           "<title>Tessera in a terminal: brief, a refused commit, fix</title>",
           f'<style>text{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;'
           f'font-size:{FONT}px;fill:{THEME["fg"]};white-space:pre}}.p{{fill:{THEME["prompt"]};font-weight:bold}}'
           f'.t{{fill:{THEME["dim"]};font-size:12px}}</style>',
           f'<rect width="{width:.0f}" height="{height:.0f}" rx="8" fill="{THEME["bg"]}" stroke="{THEME["edge"]}"/>',
           f'<path d="M0 {BAR}V8a8 8 0 0 1 8-8h{width - 16:.0f}a8 8 0 0 1 8 8v{BAR - 8}z" fill="{THEME["bar"]}"/>',
           *(f'<circle cx="{18 + 20 * at}" cy="{BAR / 2}" r="6" fill="{colour}"/>'
             for at, colour in enumerate(("#ff5f57", "#febc2e", "#28c840"))),
           f'<text class="t" x="{width / 2:.0f}" y="{BAR / 2 + 4}" text-anchor="middle">~/acme</text>']
    for at, items in enumerate(laid):
        group = ([_discrete("opacity", ["1", "0"], [0.0, ends[at]], total)] if at == 0 else
                 [_discrete("opacity", ["0", "1", "0"], [0.0, starts[at], ends[at]], total)])
        out.append(f'<g opacity="{1 if at == 0 else 0}">{group[0]}')
        for line, (kind, row, shown, typed) in enumerate(items):
            y = BAR + PAD + (line + 0.75) * LH
            appear = _discrete("opacity", ["0", "1"], [0.0, shown], total)
            if kind == "row":
                out.append(f'<g opacity="0">{appear}{_text(row, PAD, y)}</g>')
                continue
            prompt = f'<text class="p" x="{PAD}" y="{y:.1f}">$</text>'
            if kind == "idle":
                cursor = (f'<rect x="{PAD + 2 * CW:.1f}" y="{y - FONT + 2:.1f}" width="{CW:.1f}" height="{FONT + 2}" '
                          f'fill="{THEME["fg"]}" opacity="0.7"/>')
                out.append(f'<g opacity="0">{appear}{prompt}{cursor}</g>')
                continue
            count = len(row.text)
            clip = f"k{at}-{line}"
            moments = [0.0] + [shown + step * TYPE for step in range(count + 1)]
            widths = ["0"] + [f"{step * CW:.1f}" for step in range(count + 1)]
            out.append(f'<clipPath id="{clip}"><rect x="{PAD + 2 * CW:.1f}" y="{y - LH:.1f}" height="{LH * 1.5:.1f}" '
                       f'width="0">{_discrete("width", widths, moments, total)}</rect></clipPath>')
            cursor_x = [f"{PAD + (2 + step) * CW:.1f}" for step in range(count + 1)]
            cursor = (f'<rect y="{y - FONT + 2:.1f}" width="{CW:.1f}" height="{FONT + 2}" fill="{THEME["fg"]}" '
                      f'opacity="0">{_discrete("x", [cursor_x[0], *cursor_x], moments, total)}'
                      f'{_discrete("opacity", ["0", "0.7", "0"], [0.0, shown, typed + AFTER_TYPING], total)}</rect>')
            out.append(f'<g opacity="0">{appear}{prompt}<g clip-path="url(#{clip})">{_text(row, PAD + 2 * CW, y)}'
                       f"</g>{cursor}</g>")
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tools/readme_cast.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 when the SVG in the tree differs")
    args = parser.parse_args(argv)
    try:
        with tempfile.TemporaryDirectory(prefix="readme-cast-") as scratch:
            svg = render(cast(Path(scratch).resolve()))
    except Failed as failed:
        print(f"readme_cast: {failed}", file=sys.stderr)
        return 1
    held = SVG.read_bytes().decode("utf-8") if SVG.is_file() else None
    if args.check:
        if held != svg:
            print(f"readme_cast: {SVG.relative_to(REPO)} differs from this run's; run tools/readme_cast.py",
                  file=sys.stderr)
            return 1
        return 0
    SVG.parent.mkdir(parents=True, exist_ok=True)
    SVG.write_bytes(svg.encode("utf-8"))
    print(f"readme_cast: wrote {SVG.relative_to(REPO)}, {len(svg.encode('utf-8'))} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
