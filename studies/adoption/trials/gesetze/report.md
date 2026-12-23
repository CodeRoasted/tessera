# Trial: `gesetze` (bundestag/gesetze, commit `77abca2`)

**Verdict: poor fit, though not by weakness.** One configuration registers all 6636 federal acts and gives § 433 of the
civil code an address, on 443 MB of repository. But the acts already have names and the law already has its citations,
and `tessr` reads none of the 350,937 it holds.

## What init said
Enter at every question, 144 s (`tessr init --plan` took 375 s; both on a loaded machine):

```
a/adr: 0 files. Declare it as a registry? [Y/n]
  key [adr]
  prefix [ADR]
  title [Architecture decision records]
drafted adr at a/adr: 0 files, {PREFIX}-{n}.md
held: 4 tokens write ADR <n> with a space; Tessera reads an id written with a dash, so they cite nothing
```

**Wrong.** `a/adr` holds the *Europäisches Übereinkommen über die internationale Beförderung gefährlicher Güter auf der
Straße (ADR)*, the treaty on carrying dangerous goods by road. The folder's name alone made it a set of architecture
decisions, "0 files" notwithstanding. Enter leaves a bad state: that registry, committed, with its ledger. The other
6635 acts are not mentioned.

## Decisions on the way to a configuration
| Question | Does the guide answer? | Settled |
|---|---|---|
| Is `a/adr` decision records? | No: nothing says init can be wrong | No |
| How to register files all named `index.md`? | UG-15.4: `include`, exact paths | 6636 lines, and one more for each new act |
| One registry per act, or one for all? | No | Both tried, below |
| How to address § 433? | UG-16.3, `syntax = "§ {label} "` | Its `shape = "number"` loses § 312a and 352 more; `"section"`, only in the in-depth guide, reads them |
| Articles as well? | No | `Art {label}` gives `Art 2` and `§ 2` one address: 271 findings in place of 210. Left out |

- `config/registries.toml`: the civil code alone, `BGB-1.433`. The harness ran this one.
- `config/all-acts.registries.toml`: every act, `LAW-768.433`. Tried by hand: 6636 adopted in 49 s, peak 1.6 GB. The
  numbers follow the alphabet and mean nothing. The constitution has articles, so it has no section address.

## Findings
The civil code alone: **0**, with every link of the tree checked. 3550 images and annexes resolve. Five chemical names,
such as `[1-(4-Methoxyphenyl)propan-2-yl](methyl)azan`, look like dead links; a markdown parser agrees with `tessr` that
they are code.

All acts: **210**, all `E-FORM-LABEL` ("two nodes reach one address"), in 20 acts. By a script on the two headings:

| Class | Count | Rule |
|---|---|---|
| false | 198 | the act uses the number twice: sections inside articles (133 of the 210 are in `b/bgbeg`), or two versions |
| false | 6 | the act writes `§ 22 a`, and the label is read as `22` |
| undecided | 6 | both headings have the same words: the source may repeat one |

They block, debt does not cover a form defect, and a law cannot be corrected: the 20 acts must stay out. **They appear
too late:** the check before landing says `✓ 0 findings`, and the 210 come once the numbers are granted for good.

## Citations
| Form | Occurrences | Read |
|---|---|---|
| `§ <n>` (about 89,000 are headings) | 317,783 | 0 |
| `Art. <n>`, `Artikel <n>` | 33,154 | 0 |
| Relative link to an image or annex | 3,559 | 0, but checked |

About 40,000 of the `§` name another act within a few words (`§ 31 des Bürgerlichen Gesetzbuchs`, `§ 5 des Fünften Buches`).
The rest mean the act they stand in, or need a lawyer. No act links another.

## Replay
38 commits, 38 passed, 0 refused, with the civil code alone. Hook: median 1.1 s, 11 s at worst. The window adds 48 acts, and
nothing said that they were not registered. Nothing that broke was found. The window's one change to the civil code
adds § 1631d; it passed.

By hand on the tip:

| Act | Result |
|---|---|
| Cite `BGB-1.433`, `BGB-1.312a`, `BGB-1.99999` | The third alone is refused: right |
| Add a new act as the project does | Passes in silence: `include` does not list it |
| `tessr mint laws "Neues Gesetz" --plan` | `LAW-6637.md` at the root, `# LAW-6637 — Neues Gesetz`; the project has `<letter>/<slug>/index.md` and front matter |
| Repeal the narcotics act | `E-ENTRY-UNBOUND`, then `tessr retire`: right |

## Size
First check 137 s (up to 399 s after the adoption of all acts), warm 1.4 s, engine 1.4 GB. No engine came near 5 GB.
Defect: `tessr adopt . --plan` ended in `E-ENGINE-LOST ... no answer within 90 seconds`; run again without `--plan`, it
worked. Moving the hand clone from one configuration to the other gave the same five times, then `tessr system engine
stop` failed (`E-ENGINE-STOP`), and I had to kill the engine.

## Needs
| Need | Count |
|---|---|
| `named`, `citation-form` | 6636 of 6636 acts; 350,937 references unread |
| `own-heading-number` | 92,711 numbered headings; largely met by the `§` rule |
| `outside-number` | every number is the legislator's |
| `existing-duplicate` | 20 acts |
| `false-alarm` | 204 of 210 |
| `first-minutes`, `house-form`, `no-fit` | init's treaty; every mint; the whole set |

## What would make its maintainers refuse
The texts are generated from an official source by a script: nobody writes an id here, so nothing would ever cite one.

## Verified and inferred
Verified by running or by script: every output and count. Inferred: that the 198 are right as printed; the official text was not opened.

## Not covered
The harness ran only the first configuration. Time to a configuration was not measured.
