Status: running

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch | Commit |
|---|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | running | `epic/hostile-files--join` | |
| 2 | Linear readers, depth, digits, TOML, one file's failure | waits for 1 | | |
| 3 | Underscores and `find` | waits for 1 | | |
| 4 | The knowledge folder | waits for 1 | | |
| 5 | Writes through links | last, small | | |

## Next step

Piece 1: merge the contract, replace its drafts that main already holds in final form.
