"""Throwaway measurement, never merged."""
import os
from pathlib import Path

import pytest

from test_cli_next_from_any_folder import SPECS, junction, linked, specs
from support.declaring import CONFIG
from support.world import write_lf


def folder(path, to):
    path.mkdir()
    for one in to.iterdir():
        write_lf(path / one.name, one.read_text("utf-8"))
    return path


LEADS = {"folder": folder, **({"junction": junction} if os.name == "nt" else {})}


def bytes_of(at: Path) -> dict:
    return {p.relative_to(at).as_posix(): p.read_bytes() for p in at.rglob("*") if p.is_file()}


def scene(world, tmp_path, lead, act):
    repo = specs(world, tmp_path, "a.md")
    write_lf(repo / "docs/specs/a.md", "# a\n\n## 1. One\n\nx\n\n## 2. Two\n\ny\n")
    done = world.tessr(repo, "adopt", "docs/specs/a.md")
    assert done.code == 0, done
    entry = next((repo / "docs/specs").glob("*.md"))
    world.git(repo, "add", "-A"); world.git(repo, "commit", "-q", "--no-verify", "-m", "adopted")
    world.git(repo, "push", "-q", "origin", "main")
    away = world.root / "away"
    away.mkdir()
    write_lf(away / "keep.txt", "k\n")
    place = {"mint": "docs/box", "agents": ".claude", "moves": ".tessera/sub", "global": "docs/box"}.get(act, "docs/specs/out")
    if act == "mint":
        write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8")
                 + SPECS.format(path="docs/box").replace("registries.specs", "registries.box").replace("SPEC", "BOX"))
        world.git(repo, "commit", "-qam", "box", "--no-verify"); world.git(repo, "push", "-q", "origin", "main")
        done = world.tessr(repo, "setup", "converge"); assert done.code == 0, done
        for one in (repo / "docs/box").glob("*"): one.unlink()
    if act == "adopt":
        write_lf(away / "b.md", "# Away\n")
    if act.startswith("fix"):
        write_lf(away / "SPEC-1-c.txt", "")
        write_lf(away / "c.md", "# c\n\nSee SPEC-1.2-two.\n")
    (repo / place).parent.mkdir(parents=True, exist_ok=True)
    if (repo / place).is_dir():
        for one in (repo / place).iterdir(): one.unlink()
        (repo / place).rmdir()
    lead(repo / place, away)
    if act.startswith("fix"):
        world.git(repo, "add", "-A"); world.git(repo, "commit", "-q", "--no-verify", "-m", "cites")
        write_lf(entry, entry.read_text("utf-8").replace("## 2. Two", "## 3. Two"))
    return repo, away, place, entry


ACTS = {
    "adopt": lambda e: ("adopt", "docs/specs/out/b.md"),
    "mint": lambda e: ("mint", "box", "New one"),
    
    "fix": lambda e: ("fix", "docs/specs/out"),
    "fixall": lambda e: ("fix",),
    "relink": lambda e: ("relink", "SPEC-1", "docs/specs/out/" + e.name),
    "global": lambda e: ("setup", "declare", "docs/box/words.md", "--global", "--key", "words", "--prefix", "TERM", "--title", "Words"),
    "agents": lambda e: ("setup", "agents"),
}


@pytest.mark.parametrize("way", ["plain", "other"])
@pytest.mark.parametrize("lead", LEADS)
@pytest.mark.parametrize("act", ACTS)
def test_place(world, tmp_path, act, lead, way):
    repo, away, place, entry = scene(world, tmp_path, LEADS[lead], act)
    if act == "relink":
        world.git(repo, "add", "-A")
        text = entry.read_text("utf-8"); entry.unlink(); write_lf(repo / place / entry.name, text + "\nmore\n")
    at = repo if way == "plain" else (junction if os.name == "nt" else linked)(world.root / "other", repo)
    before, inside = bytes_of(away), bytes_of(repo / place)
    done = world._ran(at, ACTS[act](entry), None, None)
    after = bytes_of(away)
    changed = sorted(k for k in {*before, *after} if before.get(k) != after.get(k))
    now = bytes_of(repo / place)
    local = sorted(k for k in {*inside, *now} if inside.get(k) != now.get(k))
    print(f"\nROW {act:7}{lead:9}{way:6} exit={done.code} away={len(changed)} place={len(local)} "
          f"{((done.err or done.out).splitlines() or [''])[0][:110]}")
    if os.environ.get("PROBE_LONG"): print(done.out[-1500:], done.err[-1500:], local, world.git(repo, "status", "--short"))

