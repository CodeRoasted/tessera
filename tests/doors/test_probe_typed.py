"""Throwaway measurement, never merged."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

from test_cli_next_from_any_folder import specs
from support.world import run_bounded, write_lf


def link(p, to):
    p.symlink_to(to, target_is_directory=True)


def test_typed(world, tmp_path):
    repo = specs(world, tmp_path, "a.md")
    root = repo.parent
    write_lf(root / "beside.md", "# Beside\n")
    away = world.root / "away"; (away / "sub").mkdir(parents=True)
    write_lf(away / "b.md", "# Away\n"); write_lf(away / "a.md", "# Away a\n")
    link(repo / "docs/specs/out", away / "sub")
    link(repo / "docs/in", repo / "docs/specs")
    write_lf(repo / "docs/specs/a.md", "# a\n\nSee SPEC-99.\n")
    link(world.root / "other", repo)
    inner = world.clone(Path(world.git(repo, "remote", "get-url", "origin")), "acme/docs/specs/inner")
    tree = world.root / "tree"
    world.git(repo, "worktree", "add", "-q", "-b", "side", str(tree))
    typed = ["docs/specs/a.md", ".", "../beside.md", "../away/b.md", str(root / "beside.md"), str(away / "b.md"), str(repo / "docs/specs/a.md"),
             str(world.root / "other/docs/specs/a.md"), "../other/docs/specs/a.md", "docs/specs/out", "docs/specs/out/../b.md", "docs/specs/out/../a.md",
             "docs/in/a.md", "docs/in/../specs/a.md", "docs/../../beside.md", "docs/specs/inner/docs/specs/a.md", str(inner / "docs/specs/a.md"),
             "../tree/docs/specs/a.md", str(tree / "docs/specs/a.md"), "../acme/docs/specs/a.md", "../ACME/docs/specs/a.md", str(root / "ACME/docs/specs/a.md"), ".git/config"]
    below = ["a.md", "../specs/a.md", "../in/a.md", "out/../a.md", "out", "inner/docs/specs/a.md", "../../../beside.md", "../../../acme/docs/specs/a.md"]
    places = {"top": (repo, typed), "top by link": (world.root / "other", typed), "below": (repo / "docs/specs", below),
              "below by link": (world.root / "other/docs/specs", below), "by inner link": (repo / "docs/in", below),
              "in the outer folder": (repo / "docs/specs/out", ["b.md", "../b.md", "../a.md", str(repo / "docs/specs/a.md")]),
              "inner clone": (inner, ["docs/specs/a.md", "../a.md", str(repo / "docs/specs/a.md")]),
              "worktree": (tree, ["docs/specs/a.md", "../acme/docs/specs/a.md", str(repo / "docs/specs/a.md")])}
    rows = {}
    for name, (at, paths) in places.items():
        for path in paths:
            for argv in (("adopt", path, "--plan"), ("fix", path, "--plan"), ("check", "--path", path), ("check", "--propose", path)):
                done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=at, capture_output=True, env=world.env, input=b"# a\n\nSee SPEC-99.\n" if "--propose" in argv else b"")
                out, err = (x.decode("utf-8", "replace") for x in (done.stdout, done.stderr)); text = out + err
                for one in {str(world.root), os.path.realpath(world.root)}:
                    path_shown, text = path.replace(one, "<root>") if one in path else path, text.replace(one, "<root>")
                shown = path.replace(str(world.root), "<root>")
                first = next(iter(re.findall(r"error\[([A-Z-]+)\]", err)), "served")
                world.clones.extend(one for one in (repo, inner, tree) if one not in world.clones)
                assert "Traceback" not in text, (at, argv, text)
                rows[f"{name} | {shown} | {' '.join(one for one in argv if one != path)}"] = [done.returncode, first, re.sub(r'\b[0-9a-f]{12,40}\b', '<oid>', text)]
    Path(os.environ["TYPED_OUT"]).write_text(json.dumps(rows, indent=1), "utf-8")
