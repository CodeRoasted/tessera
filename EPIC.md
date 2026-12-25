Status: running

Orders read: up to H10

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | closed: its judge's nine text corrections are made (0b382bac) and read by the lead; merged here | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | red tests written; builder of numbers, TOML, Moves file and patterns at work (`--limits`), builder of the markdown readers at work (`--markdown`); one file's failure last | `--linear-tests`, `--depth-tests`, `--limits`, `--markdown` |
| 3 | Underscores and `find` | `find`: main satisfies it already, closed by its judge, its guard tests being strengthened; underscores: tester at work | `--underscore-tests`, `--find-tests` |
| 4 | The knowledge folder | contract reviewed twice and closed; red tests written (82 red, 24 guards); builder at work | `--kb-tests`, `--kb` |
| 5 | Writes through links | small; tester at work | `--writes-tests` |
| 6 | The owner of a folder on Windows | after 5, small; its contract is written, not tried on Windows | |

The short branch names above begin with `epic/hostile-files`.

## Decisions

- The testers of pieces 2 and 3 began before the join ended: the contract is reviewed already, and tests go in files of
  their own. They merge the join before they commit.
- `find` follows main (ADR-22.2.5, AC-560), which landed after the contract was written: no partial answer, no
  `not_read`. Nothing of it is left to build.
- Answered by the Product Owner (H1 to H9): the owner of a folder on Windows is read by the system's own call, as the
  last piece, proved on a Windows runner; `safe.directory` is not honoured for an ordinary account; root's knowledge
  folder is read by every account; one of the account's own is read whoever can write in it; the owner that the system
  reports is trusted; accounts that the system does not map share a cache at their risk; `find` stays as on main.
- RUL-212, point 3, first sentence, is changed in the words that the owner agreed to (H10).
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.

## Questions for the owner

1. **`find` in the Global registry after a plain `git pull`.** Somebody declares the Global registry and binds two names,
   then removes the row of the first. A clone that pulls, and fetches no Ledger, reads the names from the file alone:
   `find` answers with the wrong number for one name and nothing for the other, exit 0, until the next `tessr system
   fetch`. Main does it today. ADR-22.2.5 lets it, since a names row states no number, and yet says that the Global
   registry is read the same. Recommendation: treat it as a Ledger that is missing, so that the query fetches first; a
   small piece of its own, after piece 5 or after the release, as you choose. It stops nothing.

## Found beside the pieces, for the owner

- `tessr system fetch` of a Ledger commit that is none exits 0 and prints `ledger unchanged`; `check`, `brief` and
  `mint` then refuse, and no number is lost. ADR-34 says that any command that fetches refuses it. The row or the
  command should change.

## What main already satisfies

What is not listed is open. T: run in a throwaway repository at main 9fdc7dc7. C: read in the code.

| Clause | Already so on main | Evidence |
|---|---|---|
| ADR 2.7, AC-9 | whole, as rewritten to ADR-22.2.5: one fetch in a fresh clone, none after; refused offline, the Registry whose Ledger is there answers | T, git's fetches counted; AC-560. Not run: Local mode, the remote back |
| ADR 2.6, own files | the files Tessera names itself are written through no link | C `foundation/ownfiles.py`; ADR-39, AC-634, AC-635 |
| AC-6 | `setup hooks` in the account's own folder outside; a clone reached through a link; the skills written at the true path of a linked folder (what is printed is not) | T |
| AC-7 | its second bullet: once the true folder is declared, `check` exits 0 and a mint writes there | T |
| ADR 2.9, AC-15 | `.tessera/kb/trust.toml` a link, no option or variable naming the folder: `status` and `brief` exit 2, `E-ENGINE-UNREACHABLE` | T; C `doors/client.py` |
| AC-15 | its last two bullets: outside git, links are served and merged; in a git tree, a folder with no link is served, ignored or not | T |
| AC-2 | 32 levels and a fenced block give no finding; both new codes are refused `E-IGNORE-CODE`; an id in the text of a link with 33 parentheses is a Citation | T |
| AC-4 | leading zeros under the relaxed policy; 32 nested arrays parse | T |
| AC-5 | none: one file's failure still ends the whole read | T |
| AC-8 | the third and fourth bullets: names, a lone or escaped underscore, code, a file that is not markdown cite nothing | T, but for HTML, link destination, front matter |
| AC-10 | the third bullet: the same forms give no Citation of a name | T, but for HTML, link destination, code block |
| AC-11 | a NUL after 8,000 bytes; `data.txt`, `logo.png` and a link named `.md` give no finding; the code is refused in the ignore list | T |

`foundation/pattern.py` is linear, but it serves `tessr find` alone. The patterns of the configuration go through
`config/wildmatch.py`: section 2.2 and AC-3 are open there. No reader's time was measured for AC-3.

## Next step

When `--limits` and `--markdown` are done: join them, build one file's failure on top, then a judge of piece 2. The
underscores follow on the new markdown parser. Merge the newer main (72030e9c) at the end of a piece.
