

# -- one history for each case, built fast -------------------------------------------------------------------------

BOOK_FILE = "docs/book.md"
BOOK = """
[registries.book]
prefix = "BOOK"
title = "One file"
counter_start = 1

[registries.book.storage]
kind = "file"
path = "docs/book.md"

[registries.book.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[registries.book.document]
kind = "markdown"

[[registries.book.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
"""A File registry of `pub`, its Entries heading rows whose sections are numbered as those of `@-1` are."""


def row(*sections: Section, entry: str = "BOOK-1 — Engine") -> str:
    """The row `entry` of `pub`'s File registry, holding `sections`."""
    return f"## {entry}\n" + "".join(f"\n### {held.number}. {held.title}\n\n{held.body}\n" for held in sections) + "\n"


def book(*rows: str) -> dict[str, str]:
    """The files of a step that writes `pub`'s File registry with `rows` alone."""
    return {BOOK_FILE: "# Book\n\n" + "".join(rows)}


BESIDE = row(Section(2, "Another"), entry="BOOK-2 — Beside")
"""The other row of the File registry, which holds another section at `.2`."""


def _begun(world) -> None:
    scopes = scopes_fixture(world)
    configured(world, scopes.pub, BOOK, "pub declares a File registry")
    for number, title in enumerate(("Engine", "Beside"), start=1):
        minted = ok(world.tessr(scopes.pub, "mint", "book", title, "--json"), f"mint {title}").json()["id"]
        assert minted == f"BOOK-{number}", minted
    for path, text in book(row(SECOND), BESIDE).items():
        write_lf(scopes.pub / path, text)
    world.commit_all(scopes.pub, "pub: two rows")
    world.git(scopes.pub, "push", "-q", "origin", "main")
    write_lf(scopes.priv / CITING, spelled("See pub::@-1.2.\n"))
    world.commit_all(scopes.priv, "priv cites pub")
    world.git(scopes.priv, "push", "-q", "origin", "main")
    for clone in (scopes.pub, scopes.priv):
        world.git(clone, "config", "core.hooksPath", os.devnull)


def begun(world) -> Scopes:
    """The scopes fixture, its File registry `BOOK` declared beside `@`, before `priv` has fetched `pub`: built once per
    session in a world of its own and copied for each test. The copies keep the URLs of the ones they are copies of,
    which `priv`'s landed configuration holds, and this world's git reads each as its own remote (`insteadOf`)."""
    template = world.templates / "foreign-history"
    names = Scopes(*(Path(name) for name in ("pub-clone", "priv-clone", "pub.git", "priv.git")))
    if not (template / TEMPLATE_DONE).exists():
        template.mkdir()
        builder = type(world)(template)
        try:
            _begun(builder)
        finally:
            builder.stop_all()
        write_lf(template / TEMPLATE_DONE, "")
    for name in vars(names).values():
        runtime = template / name / ".git/tessera"
        shutil.copytree(template / name, world.root / name, symlinks=True, ignore=lambda directory, held: (
            set(held) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()))
    world.git(world.root, "config", "--global", f"url.{world.root.as_posix()}/.insteadOf", f"{template.as_posix()}/")
    world.clones += [world.root / names.pub, world.root / names.priv]
    world.owned |= {world.root / names.pub_remote, world.root / names.priv_remote}
    return Scopes(*(world.root / name for name in vars(names).values()))
