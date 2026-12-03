"""The README's terminal animation is a run of the commit under test (tools/readme_cast.py): run once here, in a folder
of its own, every command of its scene exits as the scene says; and the SVG it renders, under 100 KB, shows, row after
row, each command typed and then every line it printed, colour removed, a line wrapped at the terminal's width read
whole again, and the Ledger digest masked, nothing else.
Whether `docs/readme/tessera-cast.svg` in the tree is this build's run is not judged here, so a change to what `tessr`
prints does not wait on the README: the release step judges it, with `tools/readme_cast.py --check`."""

from __future__ import annotations

import importlib.util
import os
import sys
import xml.etree.ElementTree as ElementTree

import pytest

from support.world import REPO

pytestmark = [pytest.mark.reads_repository,
              pytest.mark.skipif(os.name == "nt", reason="the cast runs its commands at a pseudo-terminal")]

NAMESPACE = "{http://www.w3.org/2000/svg}"
LIMIT = 100_000
"""The SVG's size bound, in bytes: it renders inline on the README's first screen."""


def _tool():
    """tools/readme_cast.py as a module, with tools/readme_demo.py, which it imports, beside it; both stay imported."""
    sys.path.insert(0, str(REPO / "tools"))
    try:
        spec = importlib.util.spec_from_file_location("readme_cast", REPO / "tools/readme_cast.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # where its dataclasses look their annotations up
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(REPO / "tools"))


@pytest.fixture(scope="module")
def ran(tmp_path_factory):
    """The tool, and its scene run once in a folder of its own: each screen's shots."""
    tool = _tool()
    try:
        return tool, tool.cast(tmp_path_factory.mktemp("cast").resolve())
    except tool.Failed as failed:
        pytest.fail(f"tools/readme_cast.py's run failed: {failed}")


def shown_in(svg: str) -> list[tuple[str, list[str]]]:
    """Each command the SVG types, in order, with the lines shown after it: a row of class `c` is a command, `o` the
    first row of an output line, `w` a row the line before wrapped onto."""
    found: list[tuple[str, list[str]]] = []
    for text in ElementTree.fromstring(svg).iter(f"{NAMESPACE}text"):
        kind, row = text.get("class"), "".join(text.itertext())
        if kind == "c":
            found.append((row, []))
        elif kind == "o":
            found[-1][1].append(row)
        elif kind == "w":
            found[-1][1][-1] += row
    return found


def test_the_cast_shows_what_each_command_of_its_run_printed(ran):
    tool, screens = ran
    svg = tool.render(screens)
    expected = [(shot.command, tool.lines(tool.plain(tool.masked(shot.shown)))) for screen in screens
                for shot in screen]
    shown = shown_in(svg)
    assert [command for command, _ in shown] == [command for command, _ in expected], (shown, expected)
    for (command, lines), (_, wanted) in zip(shown, expected):
        assert lines == wanted, (f"`{command}`: the SVG shows\n" + "\n".join(lines) + "\nthe run printed\n" +
                                 "\n".join(wanted))
    masks = [line for _, lines in expected for line in lines if tool.MASK in line]
    assert masks and all(line.count(tool.MASK) == 1 and f"ledgers {tool.MASK}" in line for line in masks), masks
    size = len(svg.encode("utf-8"))
    assert size < LIMIT, f"the SVG is {size} bytes, over {LIMIT}"

