Status: running

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | merged, being refined | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | testers at work | `--linear-tests`, `--depth-tests` |
| 3 | Underscores and `find` | testers at work | `--underscore-tests`, `--find-tests` |
| 4 | The knowledge folder | contract reviewed once, being corrected | `--kb-contract` |
| 5 | Writes through links | last, small; not begun | |

The short branch names above begin with `epic/hostile-files`.

## Decisions

- The testers of pieces 2 and 3 began before the join ended: the contract is reviewed already, and tests go in files of
  their own. They merge the join before they commit.
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.

## Questions for the owner

1. **Windows, knowledge folder of another account.** Python gives no owner there. Recommendation: the same rule through
   the system's own call, as a piece of its own, tested on Windows.
2. **`safe.directory` for an ordinary account.** Recommendation: not honoured, since it is often `*`.
3. **A knowledge folder of root's is read by every account.** Recommendation: yes; images and deployments need it.
4. **A knowledge folder of the account's own that others can write.** The rule asks the owner, not the mode.
   Recommendation: keep it so, and say it in the guide; containers with an open umask would break.
5. **RUL-212, point 3** says that the nearest `.tessera/kb/` is served, with no condition. It needs the condition of
   the owner of the folder. The old and the new sentence follow when the contract is corrected.

## Next step

Piece 1: the join is pushed, then a reviewer of the knowledge reads it. A builder of piece 2 follows the red tests.
