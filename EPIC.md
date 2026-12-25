Status: running

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | merged, being refined | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | testers at work | `--linear-tests`, `--depth-tests` |
| 3 | Underscores and `find` | `find`: main satisfies it already, 20 guard tests written, waits for a judge; underscores: tester at work | `--underscore-tests`, `--find-tests` |
| 4 | The knowledge folder | contract reviewed twice and closed; tester at work | `--kb-contract`, `--kb-tests` |
| 5 | Writes through links | last, small; not begun | |

The short branch names above begin with `epic/hostile-files`.

## Decisions

- The testers of pieces 2 and 3 began before the join ended: the contract is reviewed already, and tests go in files of
  their own. They merge the join before they commit.
- `find` follows main (ADR-22.2.5, AC-560), which landed after the contract was written: no partial answer, no
  `not_read`. Nothing of it is left to build.
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.

## Questions for the owner

1. **Windows, knowledge folder of another account.** Python gives no owner there. Recommendation: the same rule through
   the system's own call, as a piece of its own, tested on Windows.
2. **`safe.directory` for an ordinary account.** Recommendation: not honoured, since it is often `*`.
3. **A knowledge folder of root's is read by every account.** Recommendation: yes; images and deployments need it.
4. **A knowledge folder of the account's own that others can write.** The rule asks the owner, not the mode.
   Recommendation: keep it so, and say it in the guide; containers with an open umask would break.
5. **RUL-212, point 3, first sentence.** Recommendation: change it as follows.
   - Old: "**Outside a clone, the engine serves a knowledge folder** (ADR-30.2.7): the folder `--kb` names on the
     command, else `TESSR_KB_DIR`, else `.tessera/kb/` in the working directory or its nearest ancestor holding one."
   - New: the same, ending "its nearest ancestor holding one, refused where it is neither the account's nor root's (the
     draft record on hostile files, section 2.9)."
6. **A file system that invents the owner**, as FAT and some network shares do. Recommendation: trust the owner that it
   reports; `tessr` sees no other.
7. **The cache of an account that the system does not map**, in a sandbox or a container. All such accounts show one
   number, so another one that shares the cache folder passes too. Recommendation: accept it; refusing would leave the
   account no knowledge folder at all.

## Found beside the pieces, for the owner

- ADR-22.2.5 says that `find` answers `"fetched": null` after a fetch, UGD-6.3.3 that a command line answer says
  `"run"`. `find` has no such key.
- UGD-21.13.20 says that a refusal of `find` reads nothing else. In a fresh clone it fetches once first.

## Next step

Piece 1: the join is pushed, then a reviewer of the knowledge reads it. A builder of piece 2 follows the red tests.
