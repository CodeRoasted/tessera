Status: running

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | designer at work | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | testers at work | `--linear-tests`, `--depth-tests` |
| 3 | Underscores and `find` | testers at work | `--underscore-tests`, `--find-tests` |
| 4 | The knowledge folder | designer at work | `--kb-contract` |
| 5 | Writes through links | last, small; not begun | |

The short branch names above begin with `epic/hostile-files`.

## Decisions

- The testers of pieces 2 and 3 began before the join ended: the contract is reviewed already, and tests go in files of
  their own. They merge the join before they commit.
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.

## Questions for the owner

None yet.

## Next step

Piece 1: the join is pushed, then a reviewer of the knowledge reads it. A builder of piece 2 follows the red tests.
