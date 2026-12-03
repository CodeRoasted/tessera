"""AC-351's fixture: a repository shaped as a real documentation repository, its documentation under
`technical_docs/`, generated from numbers alone. It holds no text of that repository: every title is a counter's
words, every body a sentence of this module.

The shape, as AC-351 states it:

- `technical_docs/adr/`: `README.md` and 40 records `001-<slug>.md` to `040-<slug>.md`, titled `# ADR-<n> — <title>`
  for 1 to 28 and `# ADR-0<nn> — <title>` for 29 to 40, each holding `**En clair :**` (a no-break space before its
  colon) and `**Domain:**`, a `## Context` heading, `1 + n % 3` headings `## ADR-<n>.D<k> — <title>`, and, in the 6
  records of `OPTIONS`, `## ADR-<n>.O1 — <title>`;
- `technical_docs/design_notes/`: the 67 notes of `PRESENT`, `DN-<nnn>-<slug>.md`, numbers 1 to 163, the title of
  `VERSIONED` holding `v0`; the 66 numbers of `DRAINED` added, then deleted, on the first-parent history; DN-13 edited
  after its first commit, so its last text is not its first;
- `technical_docs/history/adr-v1/`: the 20 records of `HISTORY`, `0001-<slug>.md` to `0020-<slug>.md`, numbered 1
  to 20 in a former numbering that overlaps today's 1 to 40: the 17 below `COLON_TITLES_BELOW` titled `# ADR 0001:
  <title>`, the 3 others `# ADR 0018 — <title>`; together they cite their own numbering `HISTORY_CITATIONS` times as
  `ADR-00<nn>`, padded to 4 digits; and beside them, in `technical_docs/history`, the release notes of
  `RELEASE_NOTES`, unnumbered, each citing `RELEASE_CITES`, padded to the template's 3 digits, twice, which a judged
  history would hand to `tessr fix`;
- `technical_docs/studies/001-<slug>.md` and `002-<slug>.md`, the first citing `STUDY_CITES`, the former ADR 15 at 4 digits, twice;
- the 5 sections of `RETITLED`, each cited from a note, retitled and their body edited by the last commit, before the
  first `init`;
- `technical_docs/audits/`: 5 dated `YYYY-MM-DD-vX.md` and 2 `NN-<slug>.md`, citing drained notes;
- `technical_docs/change_requests/`: 10 files `CR-<n>-<slug>.md`;
- `technical_docs/bibles/`: 2 unnumbered files, each with a section title twice;
- `.claude/hooks/edit_check_hook.py` citing a drained note, `scripts/test_fixture.py` citing `DN-9999`;
- `scripts/gate/fixtures.py`, a script of deliberate fixtures: `GATE_PADDED`, the id 6 of `adr` padded to the
  template's 3 digits, three times, and `GATE_FAKE`, the id 9999 of `adr`, never granted, twice;
- across the tree, `D_CITATIONS` citations `ADR-<n>.D<k>`, each of a heading that exists, citations of `ADR-<n>` and
  of present `DN-<n>`, the `PADDED` citations `ADR-0<nn>`, padded to the
  template's 3 digits, outside titles and outside the history, and the root `README.md`
  linking `../sibling-repo/README.md`.

Every commit has a fixed author, committer and date (`COMMIT_DATES`), so two builds give the same objects, the same
commit ids and the same bytes. The history is linear: its first-parent history is all of it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from support.world import run_bounded, write_lf

ADR_DIR = "technical_docs/adr"
NOTES_DIR = "technical_docs/design_notes"
HISTORY_DIR = "technical_docs/history/adr-v1"
HISTORY_ROOT = "technical_docs/history"
RELEASE_NOTES = ("1.9.0.md", "1.9.1.md")
"""The release notes beside the former numbering, unnumbered."""
RELEASE_CITES = f"ADR-{6:03d}"
"""The citation each release note makes twice, padded to the template's 3 digits."""
AUDITS_DIR = "technical_docs/audits"
CR_DIR = "technical_docs/change_requests"
BIBLES_DIR = "technical_docs/bibles"
STUDIES_DIR = "technical_docs/studies"
HOOK_SCRIPT = ".claude/hooks/edit_check_hook.py"
TEST_FIXTURE = "scripts/test_fixture.py"
UNKNOWN_NOTE = "DN-9999"
GATE_FIXTURES = "scripts/gate/fixtures.py"
GATE_PADDED = [f"ADR-{6:03d}"] * 3
"""The script's deliberate padded ids, 6 padded to 3 digits."""
GATE_FAKE = [f"ADR-{9999}"] * 2
"""The script's deliberate fake ids, 9999, above the ledger's counter."""
SIBLING_LINK = "../sibling-repo/README.md"

ADRS = range(1, 41)
PADDED_TITLES = range(29, 41)
"""The records whose title pads their number, `# ADR-0<nn> — …`."""
OPTIONS = (3, 9, 15, 21, 27, 33)
"""The records holding a `## ADR-<n>.O1` heading."""
HISTORY = range(1, 21)
COLON_TITLES_BELOW = 18
"""History records below it are titled `# ADR 0001: …`, the others `# ADR 0018 — …`."""
HISTORY_CITATIONS = 30
"""Each history record cites the next, the last the first, and the first 10 also cite the one after that."""
STUDY_CITES = f"ADR-{15:04d}"
RETITLED = ((2, 1), (7, 2), (11, 3), (17, 3), (25, 2))
"""The sections `## ADR-<n>.D<k>` retitled and edited before the first `init`, each cited from a note."""

NEVER = tuple(range(5, 151, 5))
"""The 30 design-note numbers below the counter no file ever held."""
_HELD = [n for n in range(1, 164) if n not in NEVER]
PRESENT = tuple(_HELD[0::2])
"""The 67 notes of the last commit, 163 the highest."""
DRAINED = tuple(_HELD[1::2])
"""The 66 numbers added, then deleted, on the first-parent history."""
VERSIONED = 21
"""The note whose title holds `v0`."""
EDITED = 13
"""The note edited after its first commit."""
HOOK_CITES = DRAINED[0]
AUDIT_CITES = (DRAINED[1:4], DRAINED[4:6], DRAINED[6:7], DRAINED[7:9], DRAINED[9:10], DRAINED[10:12], DRAINED[12:13])
"""The drained notes each audit cites, in the order of `AUDITS`."""
AUDITS = ("2025-02-03-v1.md", "2025-03-10-v2.md", "2025-04-14-v1.md", "2025-05-19-v3.md", "2025-06-23-v1.md",
          "01-scoring-pass.md", "02-ingest-pass.md")

WORDS = ("anchor", "basin", "cobalt", "delta", "ember", "fjord", "garnet", "harbor", "islet", "juniper", "kestrel",
         "lumen", "meadow", "nimbus", "orchard", "prism", "quarry", "ridge", "summit", "tundra", "umber", "vale",
         "willow", "yarrow", "zephyr")
NBSP = " "

COMMIT_DATES = tuple(f"2025-01-{day:02d}T09:00:00+00:00" for day in range(6, 13))
IDENTITY = {"GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}


def words(n: int, count: int = 2) -> list[str]:
    return [WORDS[(n * 7 + i * 11) % len(WORDS)] for i in range(count)]


def title(n: int) -> str:
    return " ".join(words(n)).capitalize()


def slug(n: int) -> str:
    return "-".join(words(n))


def decisions(n: int) -> int:
    """How many `## ADR-<n>.D<k>` headings record `n` holds."""
    return 1 + n % 3


def d_citation(i: int) -> str:
    """The `i`-th citation of a decision heading, always one that exists."""
    n = ADRS[i % len(ADRS)]
    return f"ADR-{n}.D{1 + (i // len(ADRS)) % decisions(n)}"


class Citations:
    """Hands out the `ADR-<n>.D<k>` citations in order, so the tree holds exactly the number written."""

    def __init__(self) -> None:
        self.given = 0

    def take(self, count: int) -> str:
        cited = ", ".join(d_citation(self.given + i) for i in range(count))
        self.given += count
        return cited


def section(n: int, k: int, retitled: bool) -> str:
    if retitled and (n, k) in RETITLED:
        return f"## ADR-{n}.D{k} — {title(n * 10 + k + 5)} revised\n\nThe decision {k}, restated with its reasons.\n\n"
    return f"## ADR-{n}.D{k} — {title(n * 10 + k)}\n\nThe decision {k} of this record.\n\n"


def adr(n: int, retitled: bool = False) -> str:
    number = f"0{n}" if n in PADDED_TITLES else str(n)
    sections = "".join(section(n, k, retitled) for k in range(1, decisions(n) + 1))
    option = f"## ADR-{n}.O1 — {title(n * 10 + 9)}\n\nAn option weighed and set aside.\n\n" if n in OPTIONS else ""
    previous = f"It follows ADR-{n - 1}.\n" if n > 1 else "It is the first record.\n"
    return (f"# ADR-{number} — {title(n)}\n\n**En clair{NBSP}:** {' '.join(words(n, 4))}.\n\n**Domain:** "
            f"{words(n)[0]}\n\n## Context\n\n{previous}\n{sections}{option}")


def note_name(n: int) -> str:
    return f"{NOTES_DIR}/DN-{n:03d}-{slug(n)}{'-v0' if n == VERSIONED else ''}.md"


def note(n: int, cited: Citations, edited: bool = False) -> str:
    heading = f"{title(n)} v0" if n == VERSIONED else title(n)
    earlier = [m for m in PRESENT if m < n][-1:]
    also = f" It builds on DN-{earlier[0]}." if earlier else ""
    tail = "\nRevised: the second text of this note.\n" if edited else ""
    return (f"# DN-{n} — {heading}\n\nThis note applies ADR-{ADRS[n % len(ADRS)]}.{also}\n\n"
            f"Decisions read: {cited.take(4)}.\n{tail}")


def drained_note(n: int) -> str:
    return f"# DN-{n} — {title(n)}\n\nA note later drained into a record.\n"


def history(n: int) -> str:
    cited = [n % len(HISTORY) + 1] + ([(n + 1) % len(HISTORY) + 1] if n <= HISTORY_CITATIONS - len(HISTORY) else [])
    separator = ":" if n < COLON_TITLES_BELOW else " —"
    return (f"# ADR {n:04d}{separator} {title(n + 300)}\n\nThe first numbering of a decision; see "
            f"{' and '.join(f'ADR-{m:04d}' for m in cited)}.\n")


def release_note(name: str) -> str:
    return f"# Release {name.removesuffix('.md')}\n\nIt ships {RELEASE_CITES}, and amends {RELEASE_CITES}.\n"


def study(n: int) -> str:
    cites = f" It weighs {STUDY_CITES}, and {STUDY_CITES} again." if n == 1 else ""
    return f"# Study {n}: {title(n + 400)}\n\nA measured comparison.{cites}\n"


def change_request(n: int, cited: Citations, padded: list[str]) -> str:
    return (f"# CR-{n} — {title(n + 200)}\n\nIt amends {cited.take(2)}.\n\nPadded mention: {padded[n - 1]}.\n"
            if n <= 6 else f"# CR-{n} — {title(n + 200)}\n\nIt amends {cited.take(2)}.\n")


def bible(name: str, cited: Citations, padded: list[str]) -> str:
    return (f"# {name.capitalize()} bible\n\n## Overview\n\nReads {cited.take(6)}.\n\n## Rules\n\nSee "
            f"{', '.join(padded)}.\n\n## Overview\n\nThe same title again.\n")


def audit(name: str, drained: tuple[int, ...]) -> str:
    return f"# Audit {name.removesuffix('.md')}\n\nFindings: {', '.join(f'DN-{n}' for n in drained)}.\n"


PADDED = [f"ADR-0{n}" for n in PADDED_TITLES]
"""The 12 padded citations written outside titles: 6 in change requests, 3 in each bible."""
D_CITATIONS = len(PRESENT) * 4 + 10 * 2 + 2 * 6
"""The 300 `ADR-<n>.D<k>` citations: 4 in each present note, 2 in each change request, 6 in each bible."""


def commits() -> list[tuple[str, dict[str, str], tuple[str, ...]]]:
    """The fixture's history, in order: each commit's message, the files it writes, and the files it deletes."""
    cited = Citations()
    first = {"README.md": f"# Project\n\nThe [sibling repository]({SIBLING_LINK}) holds the client.\n",
             f"{ADR_DIR}/README.md": "# Decision records\n\nOne file per record.\n"}
    first |= {f"{ADR_DIR}/{n:03d}-{slug(n)}.md": adr(n) for n in ADRS}
    notes_a = {n for n in (*PRESENT, *DRAINED) if n <= 80}
    notes_b = {n for n in (*PRESENT, *DRAINED) if n > 80}
    second = {note_name(n): note(n, cited) if n in PRESENT else drained_note(n) for n in sorted(notes_a)}
    third = {note_name(n): note(n, cited) if n in PRESENT else drained_note(n) for n in sorted(notes_b)}
    third |= {f"{HISTORY_DIR}/{n:04d}-{slug(n + 300)}.md": history(n) for n in HISTORY}
    third |= {f"{HISTORY_ROOT}/{name}": release_note(name) for name in RELEASE_NOTES}
    third |= {f"{STUDIES_DIR}/{n:03d}-{slug(n + 400)}.md": study(n) for n in (1, 2)}
    fourth = {f"{CR_DIR}/CR-{n}-{slug(n + 200)}.md": change_request(n, cited, PADDED[:6]) for n in range(1, 11)}
    fourth |= {f"{BIBLES_DIR}/scoring.md": bible("scoring", cited, PADDED[6:9]),
               f"{BIBLES_DIR}/ingest.md": bible("ingest", cited, PADDED[9:])}
    assert cited.given == D_CITATIONS, cited.given
    fifth = {f"{AUDITS_DIR}/{name}": audit(name, drained) for name, drained in zip(AUDITS, AUDIT_CITES)}
    fifth[note_name(EDITED)] = note(EDITED, first_cited(EDITED), edited=True)
    sixth = {HOOK_SCRIPT: f'"""Refuses an edit that breaks DN-{HOOK_CITES}."""\n',
             TEST_FIXTURE: f'"""A fixture naming {UNKNOWN_NOTE}, a note that never existed."""\n',
             GATE_FIXTURES: gate_fixtures()}
    drained_a = tuple(note_name(n) for n in DRAINED if n <= 80)
    drained_b = tuple(note_name(n) for n in DRAINED if n > 80)
    return [("Decision records", first, ()), ("Design notes, first half", second, ()),
            ("Design notes, second half, and the first numbering", third, ()),
            ("Change requests and bibles, first drain", fourth, drained_a),
            ("Audits, DN-13 revised, second drain", fifth, drained_b),
            ("Agent hook and test fixture", sixth, ()),
            ("Five decisions retitled", {f"{ADR_DIR}/{n:03d}-{slug(n)}.md": adr(n, retitled=True)
                                         for n in sorted({n for n, _ in RETITLED})}, ())]


def gate_fixtures() -> str:
    """`GATE_FIXTURES`: a script whose ids are deliberate fixtures, each on a line of its own."""
    lines = ['"""Fixtures of the gate tests: ids a test feeds the parser, none of them a citation."""', "PADDED = ["]
    lines += [f'    "{token}",' for token in GATE_PADDED] + ["]", "FAKE = ["]
    lines += [f'    "{token}",' for token in GATE_FAKE] + ["]"]
    return "\n".join(lines) + "\n"


def first_cited(n: int) -> Citations:
    """The citations note `n` was first written with, handed out again, so its edit keeps its `ADR-<n>.D<k>` count."""
    replay = Citations()
    replay.given = PRESENT.index(n) * 4
    return replay


def tree() -> tuple[dict[str, str], set[str]]:
    """The files of the fixture's last commit, by path, and every path its history added then deleted."""
    files: dict[str, str] = {}
    gone: set[str] = set()
    for _, written, deleted in commits():
        for rel in deleted:
            del files[rel]
            gone.add(rel)
        files |= written
    return files, gone - set(files)


def build(repo: Path, git: Callable[..., str]) -> list[str]:
    """`repo`, an empty repository, given the fixture's history; `git(repo, env, *args)` runs git there with `env`
    added to its environment. The commit ids, in order."""
    made = []
    for (message, written, deleted), date in zip(commits(), COMMIT_DATES):
        for rel in deleted:
            (repo / rel).unlink()
        for rel, text in written.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(repo / rel, text)
        env = {**IDENTITY, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        git(repo, env, "add", "-A")
        git(repo, env, "commit", "-q", "-m", message)
        made.append(git(repo, env, "rev-parse", "HEAD"))
    return made


REPLAY_DATE = "2025-01-13T09:00:00+00:00"
"""The date of every commit the replay's commands write, the Ledgers' included."""
ROUTE_LIMIT = 12
"""More `next:` lines than a route from `tessr init` to its end prints: a route still printing one past it stalls."""


@dataclass(frozen=True)
class Step:
    """One command of the replay, as run, and what it printed."""
    command: str
    code: int
    out: str
    err: str

    def shown(self) -> str:
        return f"$ {self.command}\nexit {self.code}\nstdout:\n{self.out}\nstderr:\n{self.err}"


def next_line(out: str) -> str | None:
    """The command the last `next: ` line of `out` names, as printed; None when no line names one."""
    named = [line[len("next: "):] for line in out.splitlines() if line.startswith("next: ")]
    return named[-1] if named else None


def step_next(step: Step) -> str | None:
    """The command a step names next, as printed: its last `next: ` line on standard output when it exits 0, else its
    refusal's `  next: ` line on standard error, the step a refusal names (`tessr init` over a draft not landed names
    its landing)."""
    if step.code == 0:
        return next_line(step.out)
    named = [line[len("  next: "):] for line in step.err.splitlines() if line.startswith("  next: ")]
    return named[-1] if named else None


def replay(repo: Path, env: dict[str, str]) -> list[Step]:
    """`tessr init` run in `repo`, then each command the step before names next (`step_next`), as printed, with `sh`
    from `repo`'s root, until a step names none. `env` is the whole environment, `tessr` first on its `PATH`. The
    replay stops at a step that names nothing, and at the step past `ROUTE_LIMIT`: either is the route's end that the
    caller judges."""
    steps: list[Step] = []
    command: str | None = "tessr init"
    while command is not None and len(steps) <= ROUTE_LIMIT:
        ran = run_bounded(["sh", "-c", command], cwd=repo, env=env, capture_output=True, encoding="utf-8")
        steps.append(Step(command, ran.returncode, ran.stdout, ran.stderr))
        command = step_next(steps[-1])
    return steps
