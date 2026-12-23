# swift-evolution: Swift proposals

This is a project `tessr` was made for: its numbers are its own, it has given one number to two documents six times, and
`tessr` reads 1261 of its 1509 citation places. Fit: **good**, once a trap is stepped over: with the configuration that
`tessr` itself advises, the next number is 832 in place of 576.

Tried at `d0aae69c`, build 3a7544fe983f. Everything is a command's output unless marked *inferred*.

## What init said
Enter at every question declares and writes nothing.

```
proposals: 576 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
proposals/testing: 30 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
nothing declared
```

It sees the second series and misses the third, `policies/0001-…`, one file. The prefix is left blank although over
1000 `SE-n` tokens show it.

## Decisions
| Question | Does the guide answer it? | Settled |
|---|---|---|
| Three series, one inside the other's folder | yes, UG-15.4; the command proposes it | `SE`, `ST`, `SP` |
| 50, 87, 184, 187, 354, 396 had an earlier document | yes, UG-18.5, which favours `reused` | the Horizon |
| **The counter starts at 831** | **no** | the Horizon |
| Two files state 519 | the command marks one "a redirect" | excluded it |

**The trap.** On 2017-07-18 a file was called `0831-substring-affordances.md`, and a second commit the same day removed
it. With the six `--reused` options that `next:` gives, adoption ends with this line, after the numbers are granted:

```
skipped SE-576 to SE-830: tessr mint never grants them; a file that states one is still adopted at it
$ tessr mint proposals "My feature"
SE-832	proposals/0832-my-feature.md
```

With `[horizon] start = "ce2888ea…"`, the commit the `history:` line names, the six old numbers and the 831 all go away, and
the same mint gives `SE-576`. The guide offers the Horizon for numbers given twice, not for this symptom.

## Findings: 41 (22 true, 11 false, 0 noise, 8 undecided)
| Code | True | False | Undecided |
|---|---|---|---|
| `E-LINK-ANCHOR` | 18 | 0 | 8 |
| `E-LINK-TARGET` | 4 | 7 | 0 |
| `E-CITE-UNKNOWN` | 0 | 4 | 0 |

- **True (22)**: 18 section links that match no heading when I recompute the anchors, and 4 links to no file. One is the
  `Proposal:` field of ST-0030, which the process requires to hold the proposal's own file name.
- **False (11)**: all in templates, such as `NNNN-filename.md` and "Supersedes SE-1234".
- **Undecided (8)**: the heading exists in another case. How GitHub treats a capital is not in the tree.

No citation of a proposal is broken: 575 numbers without a hole, and every `SE-n` outside the templates resolves.

## Citations: 1509 places, 1261 read
| Form | Example | Citing | Read |
|---|---|---|---|
| `SE-n` | `[SE-0196]` | 1268 | 1242 (the other 26 are mostly in code) |
| file URL on GitHub | `…/blob/main/proposals/0362-…` | 760 | 0; most stand beside an `SE-n` that is read |
| relative link | `0296-async-await.md` | 285 | 279 (5 others start on the line above) |
| review thread on the forum | `…/t/returned-for-revision-se-0095-…` | 42 | 0 |
| `ST-n` | `[ST-0009]` | 23 | 23 |
| ST file URL | `…/proposals/testing/0009-…` | 16 | 0 |

Lower-case `se-n` (50, 1 read) is almost the same places as the forum row. My pattern for relative links counts 33 links
between ST files under `SE`; `tessr` reads those as `ST`.

## Replay: 35 commits, 27 passed, 6 refused, 2 refused for older findings only
- All 6 give a proposal its number (570 to 575), and all are counted as wrongly refused: number, name and text are what
  the project wants. `tessr adopt` clears each. Each is refused twice, once for citing its own id.
- With `policy.adopt_on_commit = true`, tried by hand, the same step passes and prints `adopted SE-581`. That is the
  configuration I would land here, since a maintainer usually gives the number. The replay ran without it.
- `db7d9281` also shows one right finding: `#oneway-is-a-declaration-attribute` is dead, and still is at the tip.
- The 2 others touch files whose dead links are older. As debt they would pass. The 3 drafts `NNNN-…` pass.
- Unseen in the window: none found. In the whole tree, 2 of 780 absolute URLs to own files are dead (`0537-section.md`,
  `0535-swiftpm-global-mirrors-cli.md`), and `tessr` does not judge URLs.

By hand at the tip:
- A mint writes `# SE-576 — My feature`; proposals carry the title alone and state the id in a `Proposal:` field.
- Renaming SE-296 and deleting SE-447 are refused, and the files that link to them are named.
- **Two clones take 580.** `tessr adopt` refuses the second. But the hook tells the second author
  `next: tessr relink SE-580 proposals/0580-second.md`. In the same case with 577 I ran it: that clone then bound
  `SE-577` to the second document, and its commit passed. I did not merge the two.

## Needs
| Need | Count |
|---|---|
| `other:history-counter` | 1 file of 2017; a wrong next number |
| `existing-duplicate` | 1 redirect; 6 numbers in history |
| `citation-form`, `false-alarm` | 248 places unread; 11 findings, all in templates |
| `fork-contributor` | 155 of the last 216 pull request merges; 3 of 6 proposals arrived already numbered |
| `house-form`, `first-minutes`, `named` | every mint; init declares nothing; 9 documents in `visions/` |

## What would make its maintainers refuse
A next number of 832. After that, little: the cost is one command when a review starts, and the gain is that the
renumberings of 2016 to 2023 stop (*inferred*), if the `relink` advice above is corrected.

## Not covered
No CI run, no hosted fork. Time to reach the configuration was not measured. Times are from a shared machine: first
check 27 s, warm check 1.2 s, engine 254 MB.
