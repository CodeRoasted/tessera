# Answers to the review of `address-citation`

"Record" is `ADR-draft-4ba790-1`. Criteria are named by their last number: C2 is `AC-draft-4ba790-2`. Three rules were cut:
judging a bare URL, judging a URL's fragment, and `E-LINK-PAIR`.

## 1. What blocked

| # | Answer | Where |
|---|---|---|
| 1 | Followed. A URL that a template of the id's Registry matches must carry the id's own number. A URL that another template matches, a path or another Registry's, excuses nothing. | Record 2.5, item 4; C5, `NOTE-50`, `NOTE-52`, `NOTE-53` |
| 2 | Followed. Only the verdict `E-CITE-UNKNOWN`. A retired and a pending id are tested refused, a section and a padded id tested excused. A provisional id has another verdict, so item 1 of the rule covers it; it has no line of its own. | Record 2.5, item 1; C5 |
| 3 | Followed in effect, by another rule. Reading one key from the tree and one from the Default branch leaves the removal of a template green on its branch and red after the merge. The gate reads both configurations, and a finding of either stands: it settles additions and removals at once. The first landing may carry its debt. | Record 2.6; C8, which is new |
| 4 | Followed. The `urls` of a Registry that the Default branch does not declare are the tree's. | Record 2.6; C8 |
| 5 | Followed, and further. A bare URL is not rewritten, and not judged either: a `next:` that sends a person to correct it would unbind an Entry moved in the same commit. Cost: 4 true findings in prose. | Record 2.4 and 3; C4, the move with three spellings |
| 6 | Followed by leaving the URL alone. It never leaves a view, under any policy. Its edge is listed between two shown nodes and dropped in silence otherwise. The residue gate is unchanged. | Record 2.7; C6, rewritten |

## 2. What was to repair

| # | Answer | Where |
|---|---|---|
| 7 | Followed: the rule of the script is written out. | Record 2.2; C2, `0005` and `0011` |
| 8 | Not extended to relative links. The answer of `brief` would change for repositories that declare nothing, which rule 3 of the designs forbids. The record says why the two differ, and names `README.md` alone. | Record 2.3; design 5 |
| 9 | Followed: read as a relative link from the root is, the final slash dropped, the empty path the root. | Record 2.1; C2 `0009`, C4 line 7 |
| 10 | Cut: a URL's fragment is never judged. It names a heading's node where it is an anchor, else the edge is to the Entry. Cost: 2 true findings. | Record 2.3, 2.4, 5; C2 `0010`, C4 line 1 |
| 11, 12 | The finding is cut. RUL-200, points 4 and 6, then need no change. | Record 5; design 4 |
| 13 | Followed: an excused id is no Citation for any reader. No item in the graph, so none in a view; no token; no fetch. | Record 2.5; C5, C6 |
| 14 | Accepted in one sentence. | Record 4 |
| 15 | Followed for RUL-202, point 11, RUL-210, point 5, and ADR-7.2. ADR-8.2's "exactly one verdict each" stays true, since the id is no Citation. | Design 7 |
| 16 | Followed: the exact case opens the design, beside the design without the rule. | Design, first lines; record 4 |
| 17 | Followed: the longest among those that match, hosts in lower case. | Record 2.1; C3 |
| 18 | Followed: the bytes are stated. The test uses `+` and a space. | Record 2.4; C4 |
| 19 | Followed: outputs recorded before the change, in the suite. The clause that counted calls is gone. | C7 |
| 20 | Followed. | C2, last point |

## 3. Remarks

- **Section 5's figures**: corrected. `address_rules.py` now holds the lines and counts what they read.
- **A path in a query**: a template that holds `?` or `#` is refused. Record 2.1; C3.
- **A release branch**: one sentence in record 4.
- **A badge**: the text of the link counts, an image's alone does not. Record 2.5; C5, `NOTE-45` and `NOTE-56`.
- **`E-IGNORE-UNUSED`**: record 2.2 says that a matched URL is something a directive takes out. C2.
- **No bump**: record 2.1 says so.
- **`E-LINK-PAIR`**: cut, as above.

## 4. Found while answering

The first count read URLs in raw HTML blocks, which Tessera reads as code (RUL-44). The scripts and every figure are
corrected: 2,345 edges in place of 2,521, 1,501 alone in place of 1,677, 524 of `k8s-keps` in place of 700. Dead paths judged
are 71 in place of 77: 2 stood in such blocks, 4 are bare.

The provisional id of the criterion on the wrong pair now holds the criterion on exports. It was never granted or cited
outside this branch.

## 5. The five points of the tester (`address-citation-tests.md`, section 4)

| Point | Settled | What would change in a test |
|---|---|---|
| 1. `destination` | A range of bytes, in the graph and in `citations.jsonl`, as for every link today. `named_elsewhere` gives the URL as a string. | C2 and C6 accept either; their helpers could take the range alone |
| 2. The graph and links inside one Entry | It lists them, and the links whose text cites the Entry, as AC-517 has it for relative links | C2 could compare the links of `NOTE-1` and `NOTE-7` |
| 3. C6's control | The same tree less the line of `ADR-98` | none |
| 4. Where the stamp ends | The `configuration:` line of `--verbose`, its last words. `--json` has `configuration.both`. The short stamp says nothing. | none; C8 could read `both` |
| 5. C3's `next:`, and one id | The four texts are written in C3, the singular in C5 | none; C3 could compare the texts, C5 the line for one id |

Points 7 and 8 of that list stay without a test: `tessr find --follow` is not built, and a folder's URL left when the new
file is no `README.md` could take one line in C4.

## 6. The judge's reserves (`address-citation-judge.md`)

| Reserve | Settled | Where |
|---|---|---|
| Section 2.5 excuses too much | His smaller rule, pending ids included. It is kept and not cut: two of the three faults go, and what is left of the first is a mint against the declared tracker, which a bare URL meets too | Record 2.5, 4 and 5; C5; the design's first lines |
| A label excused at its definition and refused at its use | Both are excused | Record 2.5; C5 |
| The debt entry paid by a landing | Said in full, and section 3 no longer promises more | Record 3 and 4 |
| `pull/{n}` on k8s-keps does no harm | The example is out of the record; his count is in the design | Design 5 |
| go-proposals, 31 of 53 and not 47 | Corrected | Design 5 |
| Four surviving faults, and the long number | Work for who lands it | Design 10 |

Answers 1, 2, 13, 14 and 16 above speak of the wider rule where they differ: this section replaces them.
