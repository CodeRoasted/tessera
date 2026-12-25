"""Several repositories built once per session and copied for each test, a bare remote and its clones together
(`World.from_template` copies one alone). A copy's clones fetch from the copied remote, and the world owns what it copied
as if it had built it."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from support.world import TEMPLATE_DONE, TEMPLATE_LEFT_BEHIND, World, remove_tree, write_lf


def scene(world: World, key: str, build: Callable[[World], tuple[Path, ...]]) -> tuple[Path, ...]:
    """The repositories `build(world)` returns, each a directory of the world's root, bare ones among them."""
    if world.templates is None:
        return build(world)
    template = world.templates / f"scene-{key}"
    done = template / TEMPLATE_DONE
    if not done.exists():
        remove_tree(template)
        template.mkdir(parents=True)
        builder = World(template)
        try:
            built = build(builder)
        finally:
            builder.stop_all()
        assert all(path.parent == template for path in built), built
        lines = ["repos\t" + "\t".join(path.name for path in built)]
        lines += [f"owned\t{path.name}" for path in builder.owned if path in built]
        lines += [f"word\t{place.name}\t{key}\t{ended}" for place, key, ended in builder.words if place in built]
        write_lf(done, "\n".join(lines) + "\n")
    names: list[str] = []
    for kind, *rest in (line.split("\t") for line in done.read_text("utf-8").splitlines()):
        if kind == "repos":
            names = rest
        elif kind == "owned":
            world.owned.add(world.root / rest[0])
        else:
            world.words.add((world.root / rest[0], rest[1], rest[2]))
    return tuple(_copied(world, template, name) for name in names)


def _copied(world: World, template: Path, name: str) -> Path:
    path, runtime = world.root / name, template / name / ".git/tessera"

    def left_behind(directory: str, held: list[str]) -> set[str]:
        return set(held) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()

    shutil.copytree(template / name, path, symlinks=True, ignore=left_behind)
    if (path / ".git").is_dir():
        world.clones.append(path)
        config = path / ".git/config"
        text = config.read_text("utf-8")
        for spelled in (Path.as_posix, lambda folder: str(folder).replace("\\", "\\\\")):  # git doubles each backslash
            text = text.replace(spelled(template), spelled(world.root))
        write_lf(config, text)
        assert template.name not in text, text
    return path
