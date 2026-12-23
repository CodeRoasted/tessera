# ember-rfcs: Ember RFCs

`tessr` adopts 266 of 272 RFC files, but it cannot give this project a number and it reads 25 of the 607 places where
one RFC names another. Fit: **poor**. The numbers come from the pull requests of two repositories, so a mint competes
with GitHub, and six documents can hold no id because another document has their number.

Tried at `c7841718`, build 3a7544fe983f. Everything is a command's output unless marked *inferred*.

## What init said
Enter at every question declares and writes nothing.

```
text: 272 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
nothing declared
```

True, and it leaves the prefix blank. It says nothing of the duplicates. The printed command, with `RFC` filled in, then
stops on something a maintainer may not know: history gave 1, 3 and 1234 to two documents each.

```
error[E-HISTORY-NUMBER]: RFC-1234: text/1234-deprecated-ember-evented-in-ember-data.md stated 1234 until commit
83960c80c805 of 2018-09-26 deleted it, and text/1234-deprecate-ember-object.md, another document, states it
```

With the `--reused` options of its `next:` line, the command lists the six living duplicates and how to name a record.

## Decisions
| Question | Does the guide answer it? | Settled |
|---|---|---|
| Declare a folder `init` does not know | yes, UG-2.1 | `RFC` over `text` |
| A number history gave twice | yes, UG-18, and `next:` | `reused` for 1 and 1234 |
| 3, 46, 50, 91, 95, 120: one Ember and one Ember CLI file each | only in depth (UGD-2.2.2) | the Ember file is the record |
| A second registry for the CLI RFCs in the same folder | **no**; refused, "storage paths overlap" | left out |
| 17 other CLI RFCs carry CLI numbers | **no** | adopted as `RFC-n` |
| Numbers come from pull requests | **no** | never mint, adopt only |

The fifth has a cost: `0121-remove-ember-cli-eslint.md` becomes `RFC-121`, but its front matter names pull request
121 of `ember-cli/rfcs`. In `emberjs/rfcs`, 121 is some other pull request.

## Findings: 61 (10 true, 7 false, 0 noise, 44 undecided)
| Code | True | False | Undecided |
|---|---|---|---|
| `E-LINK-ANCHOR` | 8 | 0 | 44 |
| `E-LINK-TARGET` | 2 | 7 | 0 |

- **Undecided, rule B (44)**: `[Accepted](#Accepted)` where the heading's id is `accepted`. 8 are in `README.md`, and
  most others in RFC 617. Browsers compare ids exactly, but how GitHub and rfcs.emberjs.com treat a capital is not in
  the tree. The README's table was edited in 2025 and kept these links, so they may well work there (*inferred*).
- **True (10)**: 8 section links that match no heading when I recompute the anchors, and 2 URLs wrapped twice.
- **False (7)**: 6 are `__RFC_RENDERED_URL__` and the like, which `open-advancement-pr.yml` replaces with `sed`. One is
  text drafted for the deprecations site.
- Links inside HTML comments, `(README.md#relevant-teams)` in about 50 RFCs, raise nothing, which is right.

## Citations: 607 places, 25 read
| Form | Example | Citing | Read |
|---|---|---|---|
| pull request URL | `github.com/emberjs/rfcs/pull/432` | 334 | 0 |
| `RFC #n` | `RFC #432` | 150 | 6 (as links on the same line) |
| file URL on GitHub | `…/blob/master/text/0226-named-blocks.md` | 100 | 2 (as links) |
| `rfc-n`, lower case | `[rfc-0779]` | 85 | 0 |
| published site URL | `rfcs.emberjs.com/id/0615-…` | 54 | 0 |
| `RFC n` | `RFC 300` | 32 | 2 (as links) |
| relative link | `./0311-angle-bracket-invocation.md` | 17 | 17 |
| `emberjs/rfcs#n` | `emberjs/rfcs#119` | 11 | 0 |
| `RFC-n` | `[RFC-931]` | 7 | 7 |

`RFC294` occurs 4 times, unread. Forms overlap; the total counts file, line and target once. Reading `RFC #n` would refuse 34 more places: they name 15
numbers with no file here, such as `RFC #1154`, a proposal that RFC 1200 supersedes.

## Replay: 5 commits, 3 passed, 2 refused, both wrongly
- `ef3f1a51` adds RFC 502 and `c7841718` adds RFC 1200, each at the right number. Both are refused
  `E-ENTRY-UNREGISTERED`, and `tessr adopt` clears both. Adopting 502 far below the counter works.
- The three commits that advance an RFC pass. Caught: nothing. Unseen: none found; all 149 absolute URLs to the
  project's own files name a file that exists.

By hand at the tip:
- `tessr mint rfcs "My feature"` gives `RFC-1254` and one line, `# RFC-1254 — My feature`. The project's CI lints front
  matter, which the file lacks. Pull requests that only advance an RFC draw on the same numbers (1151, 1227 and 1250 in
  the window), so the next number cannot be known from the documents.
- `text/0000-my-feature.md`, the name the README asks for, is refused `E-FORM-NAME`.
- Renaming RFC 311 names the three links it breaks. Deleting RFC 931 is refused without naming its citer, RFC 1003.

## Needs
| Need | Count |
|---|---|
| `outside-number` | all 266; blocks minting |
| `citation-form` | 582 places unread |
| `existing-duplicate` | 6 documents left out; 3 numbers reused in history |
| `fork-contributor` | 1 of 2 new RFCs; 97 of the last 338 pull request merges |
| `false-alarm` | 7, and up to 44 more |
| `house-form`, `first-minutes` | every mint; init declares nothing |
| `other:draft-number`, `other:no-title` | the `0000-` name is refused; 76 of 267 entries are listed as `""` |

## What would make its maintainers refuse
They would have to say which of two accepted RFCs loses its id, then run `tessr adopt` for each RFC, for a tool that
reads 4% of their citations and offers a command, `mint`, that they must never use.

## Not covered
No CI run, no hosted fork, no rendering of the site. Time to reach the configuration was not measured. Times are from a
shared machine: first check 9 s, warm check 0.7 s, engine 190 MB.
