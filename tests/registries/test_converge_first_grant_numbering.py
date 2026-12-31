"""AC-464 (ADR-2.2): the first grant of a prefix whose working tree shows another numbering of it is refused
`E-MINT-NUMBERING`, its `next:` numbers those records in the Registry and runs as printed, and classifying them lifts
it; ADR-8.2: a Registry whose Ledger has granted no number is judged as its initialisation when a tree redeclares it,
and the first convergence after the landing adopts its candidates; `tessr setup detect` carries a `citations.debt`
path over an exact `git mv`, and drops an entry its configuration leaves with no finding, or that its own
`citations.exclude` or `citations.history` matches.

Fixtures write the prefix `DEC` (Tessera's own tree declares no such prefix), its records named as adr-tools' lowercase
form names them, `dec-001-…md`."""

from __future__ import annotations

import tomllib
from pathlib import Path

from support.check import shim
from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
REGISTRY = ('schema = 15\n\n[project]\nname = "numbering"\n\n[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n'
            'cite_policy = "strict"\n\n'
            '[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n')
RECORDS = {"dec-001-use-git.md": "# 1. Use git\n", "dec-002-use-markdown.md": "# 2. Use markdown\n\nAfter DEC-001.\n",
           "dec-003-cache.md": "# 3. Cache\n"}
"""Three records of another numbering of `DEC`, the second citing the first padded, as that tool writes it."""


def remote_clone(world, name: str, files: dict[str, str], citations: str = "") -> tuple[Path, Path]:
    """A clone of a remote whose `main` declares `dec` at `docs/dec`, converged, its Ledger with no row, and holds
    `files`; the clone and the remote."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    world.write_config(seed, REGISTRY + citations)
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "records and their registry")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    repo = world.clone(remote, name)
    converged = world.tessr(repo, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    assert world.tessr(repo, "setup", "hooks").code == 0
    return repo, remote


def run_line(world, repo: Path, line: str, tmp_path: Path):
    """`line` run as printed with `sh` from the repository root, `tessr` on PATH."""
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def ran(result) -> str:
    return f"exit {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


SPREAD = {"dec-001-use-git.md": RECORDS["dec-001-use-git.md"], "dec-002-use-markdown.md": RECORDS["dec-002-use-markdown.md"],
          "notes/dec-003-cache.md": "# 3. Cache\n", "notes/dec-004-queue.md": "# 4. Queue\n"}
"""Four records of another numbering of `DEC` spread over two folders, the root and `notes`: no one folder to move the
Registry to, so they are moved into it."""
ROUTE = ("number those records in dec, each under the number its name states: mkdir -p docs/dec && git mv "
         "dec-001-use-git.md dec-002-use-markdown.md notes/dec-003-cache.md notes/dec-004-queue.md docs/dec/ && tessr "
         "setup detect dec && git add "
         '.tessera/registries.toml && git commit -m "Number the DEC records in dec" -- .tessera/registries.toml docs/dec/dec-001-use-git.md '
         "docs/dec/dec-002-use-markdown.md docs/dec/dec-003-cache.md docs/dec/dec-004-queue.md dec-001-use-git.md "
         "dec-002-use-markdown.md notes/dec-003-cache.md notes/dec-004-queue.md && git push origin main && "
         "tessr setup converge")


def test_ac464_the_first_grant_beside_another_numbering_is_refused_and_its_next_adopts_the_records(world, tmp_path):
    repo, remote = remote_clone(world, "rooted", SPREAD, '\n[citations]\ndebt = ["dec-002-use-markdown.md"]\n')
    before = world.remote_refs(remote)
    for plan in ((), ("--plan",)):
        refused = world.tessr(repo, "mint", "dec", "Use Postgres", *plan)
        assert refused.code == 1, shown(refused)
        assert refused.err == (
            "tessr: error[E-MINT-NUMBERING]: dec: DEC has no grant yet, and the working tree holds another numbering of "
            "it: a first grant would start a second numbering beside it, for good; expected no other numbering of DEC "
            "before its first grant, found 4 numbered files (dec-001-use-git.md …); 1 padded id in 1 file (DEC-001 in "
            f"dec-002-use-markdown.md).\n  next: {ROUTE}\n"), shown(refused)
    assert world.remote_refs(remote) == before, "a refused first grant moved a ledger ref"
    route = run_line(world, repo, ROUTE.split(": ", 1)[1], tmp_path)
    assert route.returncode == 0, ran(route)
    assert "adopted 4 in dec" in route.stdout.splitlines(), ran(route)
    written = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    assert written["registries"]["dec"]["storage"]["file_name"] == "dec-{n:03}-{title}.md", written
    assert written["citations"]["debt"] == ["docs/dec/dec-002-use-markdown.md"], written
    for entry_id, path in (("DEC-1", "docs/dec/dec-001-use-git.md"), ("DEC-4", "docs/dec/dec-004-queue.md")):
        resolved = world.tessr(repo, "resolve", entry_id, "--json")
        assert (resolved.code, resolved.json()["path"]) == (0, path), shown(resolved)
    minted = world.tessr(repo, "mint", "dec", "Use Postgres")
    assert (minted.code, minted.out) == (0, "DEC-5\tdocs/dec/dec-005-use-postgres.md\n"), shown(minted)


def test_ac464_records_listed_as_history_lift_the_refusal_and_padded_ids_alone_name_the_classification(world):
    repo, _ = remote_clone(world, "history", RECORDS, '\n[citations]\nhistory = ["dec-*.md"]\n')
    minted = world.tessr(repo, "mint", "dec", "Use Postgres")
    assert (minted.code, minted.out) == (0, "DEC-1\tdocs/dec/DEC-1.md\n"), shown(minted)
    cited, _ = remote_clone(world, "cited", {"README.md": "# Acme\n\nDecided in DEC-005.\n"},
                            '\n[citations]\ndebt = ["README.md"]\n')
    refused = world.tessr(cited, "mint", "dec", "Use Postgres")
    assert refused.code == 1 and refused.err.endswith(
        "found 1 padded id in 1 file (DEC-005 in README.md).\n  next: if they cite another numbering kept elsewhere, add "
        "the files that cite them to citations.history in .tessera/registries.toml (README.md), then mint again: tessr "
        'mint dec "Use Postgres"\n'), shown(refused)
    write_lf(cited / CONFIG, (cited / CONFIG).read_text("utf-8").replace('debt = ["README.md"]',
                                                                         'history = ["README.md"]'))
    again = world.tessr(cited, "mint", "dec", "Use Postgres")
    assert (again.code, again.out) == (0, "DEC-1\tdocs/dec/DEC-1.md\n"), shown(again)


def test_ac464_a_batch_mint_refused_names_its_whole_command_with_every_also_title(world):
    cited, remote = remote_clone(world, "batch", {"README.md": "# Acme\n\nDecided in DEC-005.\n"},
                                 '\n[citations]\ndebt = ["README.md"]\n')
    before = world.remote_refs(remote)
    refused = world.tessr(cited, "mint", "dec", "Use Postgres", "--also", "Cache reads")
    assert refused.code == 1 and refused.err.endswith(
        'then mint again: tessr mint dec "Use Postgres" --also "Cache reads"\n'), shown(refused)
    assert world.remote_refs(remote) == before, "a refused batch moved a ledger ref"


def test_ac464_a_registry_with_a_grant_is_never_refused(world):
    repo, _ = remote_clone(world, "granted", {"docs/dec/DEC-1.md": "# DEC-1 — One\n", **RECORDS})
    minted = world.tessr(repo, "mint", "dec", "Two")
    assert (minted.code, minted.out) == (0, "DEC-2\tdocs/dec/DEC-2.md\n"), shown(minted)


PLAIN = {name: text.split("\n", 1)[0] + "\n" for name, text in RECORDS.items()}
"""The three records, citing nothing: ADR-8.2's fixture."""


def redeclared(world, repo: Path) -> None:
    """ADR-8.2's fixture: the three records moved by `git mv` into `records`, the Registry moved there and its
    template detected, every change staged."""
    for name in PLAIN:
        (repo / "records").mkdir(exist_ok=True)
        world.git(repo, "mv", name, f"records/{name}")
    assert world.tessr(repo, "registry", "move", "dec", "--path", "records").code == 0
    assert world.tessr(repo, "setup", "detect", "dec").code == 0
    world.git(repo, "add", CONFIG)


def test_adr8_a_registry_that_granted_no_number_is_judged_as_its_initialisation_when_a_tree_redeclares_it(world):
    """ADR-8.2: the staged check passes, the hook accepts the commit, and after the push one convergence adopts DEC-1 to
    DEC-3 in one Ledger commit."""
    repo, remote = remote_clone(world, "redeclared", PLAIN)
    redeclared(world, repo)
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 0 and "staged (redeclares dec)" in staged.out, shown(staged)
    world.git(repo, "commit", "-q", "-m", "Number the records")
    world.git(repo, "push", "-q", "origin", "main")
    converged = world.tessr(repo, "setup", "converge")
    assert converged.out.splitlines() == ["adopted into ledger dec refs/tessera/alloc/dec", "adopted 3 in dec"], \
        shown(converged)
    log = world.git(remote, "log", "--format=%s", "refs/tessera/alloc/dec").splitlines()
    assert log[0] == "Adopt DEC-1, DEC-2, DEC-3 into dec" and len(log) == 2, log
    assert world.tessr(repo, "check", "--tree", "default").code == 0


def test_adr8_a_mint_from_another_clone_before_the_push_leaves_each_candidate_to_tessr_adopt(world):
    """ADR-8.2's race: the staged check reads the view this clone fetched, the fetched check after the landing refuses
    each candidate, and the adoption of the number the other clone's mint took is refused."""
    repo, remote = remote_clone(world, "raced", PLAIN)
    redeclared(world, repo)
    assert world.tessr(repo, "check", "--tree", "staged").code == 0, "the staged check reads the view it fetched"
    other = world.clone(remote, "raced-other")
    write_lf(other / CONFIG, (other / CONFIG).read_text("utf-8") + '\n[citations]\nhistory = ["dec-*.md"]\n')
    elsewhere = world.tessr(other, "mint", "dec", "Elsewhere")
    assert elsewhere.code == 0, shown(elsewhere)
    world.git(repo, "commit", "-q", "-m", "Number the records")
    world.git(repo, "push", "-q", "origin", "main")
    assert world.tessr(repo, "system", "fetch").code == 0
    fetched = world.tessr(repo, "check", "--tree", "default")
    assert fetched.code == 1 and fetched.err.count("error[E-ENTRY-UNREGISTERED]") == 3, shown(fetched)
    taken = world.tessr(repo, "adopt", "records/dec-001-use-git.md")
    assert taken.code == 1 and "error[E-ADOPT-NUMBER-TAKEN]" in taken.err, shown(taken)


def test_adr8_an_unnumbered_candidate_leaves_the_ledger_read_as_it_stands(world):
    repo, _ = remote_clone(world, "unnumbered", {**PLAIN, "notes.md": "# Notes\n"})
    world.git(repo, "mv", "notes.md", "records-notes.md")
    redeclared(world, repo)
    write_lf(repo / "records/notes.md", "# Notes\n")
    world.git(repo, "add", "records/notes.md")
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 1 and staged.err.count("error[E-ENTRY-UNREGISTERED]") == 4, shown(staged)


def test_adr8_detect_carries_a_debt_path_over_an_exact_rename_and_never_over_an_edited_one(world):
    files = {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "notes/a.md": "# A\n\nSee DEC-9.\n",
             "notes/b.md": "# B\n\nSee DEC-8.\n"}
    repo, _ = remote_clone(world, "carried", files, '\n[citations]\ndebt = ["notes/a.md", "notes/b.md"]\n')
    (repo / "old").mkdir()
    world.git(repo, "mv", "notes/a.md", "old/a.md")
    world.git(repo, "mv", "notes/b.md", "old/b.md")
    write_lf(repo / "old/b.md", "# B\n\nSee DEC-8 and DEC-7.\n")
    world.git(repo, "add", "old/b.md")
    stale = world.tessr(repo, "check")
    assert ('  next: notes/a.md moved whole to old/a.md, which keeps its debt: tessr setup detect'
            in stale.err.splitlines()), shown(stale)
    detected = world.tessr(repo, "setup", "detect")
    assert "carried debt: notes/a.md -> old/a.md" in detected.out.splitlines(), shown(detected)
    debt = tomllib.loads((repo / CONFIG).read_text("utf-8"))["citations"]["debt"]
    assert debt == ["old/a.md", "notes/b.md"], debt


def test_adr8_detect_drops_a_debt_entry_its_configuration_leaves_with_no_finding(world):
    files = {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "notes/a.md": "# A\n\nSee DEC-9.\n"}
    repo, _ = remote_clone(world, "dropped", files, '\n[citations]\ndebt = ["notes/a.md"]\n')
    write_lf(repo / "notes/a.md", "# A\n\nSee DEC-1.\n")
    detected = world.tessr(repo, "setup", "detect")
    assert "dropped debt: notes/a.md (no finding left)" in detected.out.splitlines(), shown(detected)
    assert tomllib.loads((repo / CONFIG).read_text("utf-8"))["citations"]["debt"] == [], \
        (repo / CONFIG).read_text("utf-8")
    assert world.tessr(repo, "check").code == 0


def test_adr8_detect_drops_an_entry_its_own_exclude_or_history_matches_and_keeps_one_naming_no_file(world):
    """ADR-8.2: `detect` shares `setup declare`'s rule. An entry naming a file present that the configuration's own
    `citations.exclude` or `citations.history` matches is dropped, though the file still holds its finding, since that
    file is never judged; one naming no file is kept, even where `history` matches it: a move to write or an entry to remove by hand."""
    files = {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "notes/a.md": "# A\n\nSee DEC-9.\n",
             "notes/b.md": "# B\n\nSee DEC-8.\n", "notes/c.md": "# C\n\nSee DEC-7.\n"}
    lists = ('\n[citations]\nexclude = ["notes/a.md"]\nhistory = ["notes/b.md", "notes/gone.md"]\n'
             'debt = ["notes/a.md", "notes/b.md", "notes/c.md", "notes/gone.md"]\n')
    repo, _ = remote_clone(world, "listed", files, lists)
    detected = world.tessr(repo, "setup", "detect", "--json")
    assert detected.code == 0 and detected.json()["debt_dropped"] == ["notes/a.md", "notes/b.md"], (
        f"detect must drop the entries its exclude and history match, in the list's order, and keep the others\n"
        f"{shown(detected)}")
    debt = tomllib.loads((repo / CONFIG).read_text("utf-8"))["citations"]["debt"]
    assert debt == ["notes/c.md", "notes/gone.md"], (repo / CONFIG).read_text("utf-8")


PADDED = "ADR-" "005"
"""A padded id of the prefix `init` drafts by default, written in two literals, so that this file cites nothing."""


def test_ac464_init_states_the_other_numbering_in_its_proposal_and_its_next(world):
    """The padded id is evidence under the cite policy `strict` alone (ADR-2.2), which `init` drafts for `adr` where a
    folder numbers its prefix a second time (ADR-7.2): `docs/history/adr-v1`, its records titled under it, beside
    `docs/adr`, whose one file the template does not number."""
    remote = world.bare("stated.git")
    seed = world.repo("stated-seed")
    write_lf(seed / "README.md", f"# Acme\n\nWe decided it in {PADDED}.\n")
    (seed / "docs/adr").mkdir(parents=True)
    (seed / "docs/history/adr-v1").mkdir(parents=True)
    write_lf(seed / "docs/adr/notes.md", "# Notes\n")
    for number, name in ((1, "a"), (2, "b")):
        write_lf(seed / f"docs/history/adr-v1/000{number}-{name}.md", f"# {PADDED[:3]} {number}: {name.upper()}\n")
    world.commit_all(seed, "readme")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    repo = world.clone(remote, "stated")
    line = (f"another numbering of ADR: 1 padded id in 1 file ({PADDED} in README.md); tessr mint adr refuses its first "
            "grant until they are numbered in it, or listed in citations.history or citations.exclude")
    planned = world.tessr(repo, "init", "--plan")
    assert line in planned.out.splitlines(), shown(planned)
    drafted = world.tessr(repo, "init", "--defaults")
    assert line in drafted.out.splitlines(), shown(drafted)
    assert drafted.out.splitlines()[-1].endswith(
        '; then, before its first mint, number the other ADR records in adr as its refusal names: tessr mint adr '
        '"<title>" --plan'), shown(drafted)


def test_ac464_a_file_the_registry_numbers_is_its_own_numbering_never_evidence(world):
    """A file of the Registry's own folder that its template numbers is no other numbering (ADR-2.2): written in the
    working tree beside an unnumbered one, the first mint passes over the number that its name holds,
    and is never refused `E-MINT-NUMBERING`."""
    repo, _ = remote_clone(world, "own", {"README.md": "# Own\n"})
    write_lf(repo / "docs/dec/DEC-1.md", "# DEC-1 — One\n")
    write_lf(repo / "docs/dec/DEC-2.md", "# DEC-2 — Two\n")
    write_lf(repo / "docs/dec/notes.md", "# Notes\n")
    planned = world.tessr(repo, "mint", "dec", "Two", "--plan")
    assert planned.code == 0 and planned.out.startswith("would mint DEC-3\tdocs/dec/DEC-3.md\n"), shown(planned)


def test_ac464_the_files_that_a_next_does_not_repeat_are_each_named_above_it(world):
    # refs: ADR-26.2.24.14, AC-464
    """Files that cite another numbering, one of them under a name with a dash that is not plain."""
    paths = ["a-first.md", "caf\u00e9 \u2014 notes.md", "z.md"]
    cited, _ = remote_clone(world, "dashed", {path: "# A page\n\nDecided in DEC-005.\n" for path in paths},
                            "\n[citations]\ndebt = [" + ", ".join(f'"{path}"' for path in paths) + "]\n")
    refused = world.tessr(cited, "mint", "dec", "Use Postgres")
    finding, _, step = refused.err.partition("\n  next: ")
    assert refused.code == 1 and "E-MINT-NUMBERING" in finding, shown(refused)
    assert all(path in finding or path in step for path in paths), shown(refused)
