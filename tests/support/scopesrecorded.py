"""The scopes fixture as a published release built it (AC-draft-6e5bb0-1): `scopes.tar.gz.b64` and `scopes.json` of
`tests/fixtures/schema_upgrade`, recorded from `tessr` 0.1.0.dev6 of the package index by its `record.py`, so no test
runs the release or needs the network. `pub` and `priv` are at the release's schema N; the stores of `pub` are the ones
that release fetched, with the record it wrote beside a store of a tip it kept out. `priv` names `pub` at a URL that git
rewrites, in the world's configuration, to the bare repository the test unpacked."""

from __future__ import annotations

import base64
import io
import json
import shutil
import tarfile
from dataclasses import dataclass
from pathlib import Path

from support.scopes import CITING, spelled
from support.upgrade import (CONFIG, RECORDED, RELEASED, TOOL as T, committed, identity, located, rewrite_schema)
from support.view import ok
from support.world import package_copy, write_lf
from tessr.registries.ledger import fetch_refspecs

SAID = json.loads((RECORDED / "scopes.json").read_text("utf-8"))
"""What the release said: its version, its schema N and the later one, T, of the tip it kept out, its answers."""
N = SAID["schema"]
"""The released schema of the fixture. T, the schema this tool reads, K, a newer one, and U, an older one no release
carried, are those of `support.upgrade`."""
assert N in RELEASED
URL = "https://pub.invalid/pub.git"
STORE = ".git/tessera/scopes/pub.git"
HELD, HELD_KEPT_OUT, EMPTY_KEPT_OUT = "held", "held-kept-out", "empty-kept-out"
"""The stores the release left: `pub` at N; the same once it kept out `pub` at T; one it never fetched but at T."""
FINDINGS = located(SAID[HELD])
VERDICTS = SAID[HELD]["scopes"]["pub"]["citations"]
"""What the release answers in `priv` with both repositories at N."""
UNVERIFIED = [{**item, "verdict": "unverified"} for item in VERDICTS]


@dataclass
class Recorded:
    """The unpacked fixture: the two bare remotes, their `main` at N, and the directory of the release's stores."""

    pub: Path
    priv: Path
    stores: Path


def recorded_scopes(world) -> Recorded:
    root = world.root / "recorded"
    packed = io.BytesIO(base64.decodebytes((RECORDED / "scopes.tar.gz.b64").read_bytes()))
    with tarfile.open(fileobj=packed) as archive:
        archive.extractall(root, filter="data")
    pub = root / "remotes/pub.git"
    world.git(world.root, "config", "--global", f"url.{pub.as_posix()}.insteadOf", URL)
    return Recorded(pub, root / "remotes/priv.git", root / "stores")


def tip_of(world, remote: Path) -> str:
    return world.git(remote, "rev-parse", "refs/heads/main")


def landed(world, clone: Path, message: str) -> None:
    """Everything of `clone` committed and pushed with no hook, as a repository on another build commits it."""
    committed(world, clone, message)
    world.git(clone, "push", "-q", "origin", "HEAD:main")


def moved_to(world, remote: Path, schema: int, extra: str = "") -> str:
    """The Default branch of `remote` moved by one commit whose configuration states `schema`, `extra` added at its
    end, and holds no other change; its new tip."""
    clone = world.root / f"{remote.stem}-at-{schema}"
    world.git(world.root, "clone", "-q", str(remote), str(clone))
    rewrite_schema(clone, schema)
    path = clone / CONFIG
    write_lf(path, path.read_text("utf-8") + extra)
    landed(world, clone, f"schema {schema}")
    return tip_of(world, remote)


def baseline_at_tip(world, remote: Path) -> None:
    """The identity baseline declared at `remote`'s tip, alone, in a commit of its own."""
    clone = world.root / f"{remote.stem}-baseline"
    world.git(world.root, "clone", "-q", str(remote), str(clone))
    path = clone / CONFIG
    write_lf(path, path.read_text("utf-8") + identity(tip_of(world, remote)))
    landed(world, clone, "the identity baseline")


def moved_to_the_kept_out_tip(world, scopes: Recorded) -> str:
    """`pub`'s Default branch moved to the commit of the later schema that the release fetched and kept out."""
    world.git(scopes.pub, "update-ref", "refs/heads/main", "refs/recorded/next")
    return tip_of(world, scopes.pub)


def cloned(world, scopes: Recorded, name: str, store: str | None = None) -> Path:
    """A clone of `priv`: a fresh one, or with `store` the one whose store of `pub` the release left so, with the
    record beside it and `priv`'s ledgers fetched, as the same `tessr system fetch` left them. Without them a `check`
    fetches everything on its way, for the ledgers, and would hide a store it does not fetch by itself."""
    clone = world.clone(scopes.priv, name)
    if store is not None:
        ledgers_fetched(world, clone)
        (clone / STORE).parent.mkdir(parents=True)
        shutil.copytree(scopes.stores / f"{store}.git", clone / STORE)
        record = scopes.stores / f"{store}.git.unread"
        if record.exists():
            shutil.copyfile(record, record_of(clone))
    return clone


def ledgers_fetched(world, clone: Path) -> None:
    world.git(clone, "fetch", "-q", "--no-tags", "origin", *fetch_refspecs("origin"))
    assert world.git(clone, "for-each-ref", "refs/tessera/fetched/"), "the clone holds its ledgers"


def record_of(clone: Path) -> Path:
    """The record beside the store of `pub`: the tip its last fetch kept out, and its schema."""
    return clone / f"{STORE}.unread"


def fetched_by_another_build(world, scopes: Recorded, clone: Path) -> None:
    """`clone`'s store of `pub` as a build that reads its tip's schema leaves it: the release's store with its tip
    moved to `pub`'s, its Ledgers unchanged, and no record beside it. No published build reads such a schema, so git
    moves the ref."""
    ledgers_fetched(world, clone)
    if not (clone / STORE).exists():
        (clone / STORE).parent.mkdir(parents=True)
        shutil.copytree(scopes.stores / f"{HELD}.git", clone / STORE)
    world.git(clone / STORE, "fetch", "-q", "--depth=1", str(scopes.pub), "+HEAD:refs/tessera/tip")
    assert store_tip(world, clone) == tip_of(world, scopes.pub)


def store_tip(world, clone: Path) -> str | None:
    if not (clone / STORE / "HEAD").is_file():
        return None
    return world.git(clone / STORE, "for-each-ref", "--format=%(objectname)", "refs/tessera/tip") or None


def cites_only_what_holds(world, scopes: Recorded) -> None:
    """`priv`'s Default branch without its wrong id: every Citation left resolves, so `check` finds nothing."""
    clone = world.root / "priv-corrected"
    world.git(world.root, "clone", "-q", str(scopes.priv), str(clone))
    correct(clone)
    landed(world, clone, "priv corrects its wrong id")


def correct(clone: Path) -> None:
    path = clone / CITING
    text = path.read_text("utf-8")
    wrong, right = spelled("pub::@-9"), spelled("pub::@-1")
    assert text.count(wrong) == 1, text
    write_lf(path, text.replace(wrong, right))


def upgraded(world, schema: int) -> dict[str, str]:
    """The environment of the next build: a copy of the package under test whose one difference is the schema it
    reads."""
    source = package_copy(world.root / f"build-{schema}")
    config = source / "tessr/config/config.py"
    text, line = config.read_text("utf-8"), f"SCHEMA_VERSION = {T}\n"
    assert text.count(line) == 1, line
    write_lf(config, text.replace(line, f"SCHEMA_VERSION = {schema}\n"))
    held = source / f"tessr/config/schema/tessera-config-{T}.json"
    stated = held.read_text("utf-8")
    assert stated.count(f'"const": {T}}}') == 1, "the schema states its number once"
    write_lf(held.with_name(f"tessera-config-{schema}.json"), stated.replace(f'"const": {T}}}', f'"const": {schema}}}'))
    held.unlink()
    return {"PYTHONPATH": str(source)}


def checked(world, clone: Path, *argv: str, env: dict[str, str] | None = None) -> tuple[int, list, list, dict]:
    """`tessr check --json` in `clone`: its exit, its findings by code and location, `pub`'s Citations with their
    verdicts, and `pub`'s whole answer."""
    found = world.tessr(clone, "check", *argv, "--json", env=env)
    answer = found.json()
    assert "scopes" in answer, f"check judged no scope, exit {found.code}:\n{found.out}\n{found.err}"
    return (found.code, located(answer), answer["scopes"]["pub"]["citations"], answer["scopes"]["pub"])


def notices(out: str) -> list[str]:
    return [line for line in out.splitlines() if "notice[scope]" in line]


def after(out: str, line: str) -> str:
    """The `next:` on the line below `line`, which `out` prints once, whole."""
    lines = out.splitlines()
    assert lines.count(line) == 1, f"expected once: {line}\nprinted:\n{out}"
    below = lines[lines.index(line) + 1:][:1]
    assert below and below[0].startswith("  next: "), f"no next: below: {line}\nprinted:\n{out}"
    return below[0].removeprefix("  next: ")


def fetched(world, clone: Path, env: dict[str, str] | None = None) -> str:
    return ok(world.tessr(clone, "system", "fetch", env=env), "tessr system fetch").out
