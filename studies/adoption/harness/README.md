# Adoption trial harness

`trial.py` tries `tessr` on one existing project and writes what happened: one JSON file per step, and the raw output of
every `tessr` command. It judges nothing. Whether a refusal was right is left to a reader, in a `class` field that is
always `null` here.

It needs Python 3.12, git, `tessr` on `PATH`, and Linux (it reads `/proc`). It never runs a project's code.

## Running a trial

```
python3 -I trial.py run --project <id> \
    --config <registries.toml or .tessera folder> --patterns <patterns.json> --out <output folder>
```

`--project` reads `id`, `clone`, `commit` and `window` from `../projects.json` (`--projects` names another file). Without it, give
`--src <bare repository> --commit <sha> --from-sha <sha> --to-sha <sha>`.

`run` does every step in this order. Each can be run alone with the same `--out`, once `prepare` has run; `findings`,
`citations` and `timing` also need `land`.

| Step | What it does | Main files in `--out` |
|---|---|---|
| `prepare` | a clone at the commit, on branch `main`, with one remote: a local bare repository of its own | `prepare.json` |
| `init` | on another copy: `tessr init --plan`, then `tessr init` in a terminal with Enter to every question, then the commit, push and second `init` its `next:` asks for | `init.json`, `init/transcript-*.txt`, `init/drafted/` |
| `land` | validates the configuration, lands it on `main`, converges, plans the adoption, adopts | `land.json` |
| `findings` | every finding of `tessr check` over the tree, and those `check_links = false` hides | `findings.json`, `findings/findings.json` |
| `citations` | counts the project's own ways of citing, and how many `tessr` reads | `citations.json`, `citations/occurrences.json` |
| `timing` | a first check in a fresh clone, then three more | `timing.json` |
| `replay` | runs the commit hook's check on each commit of the window | `replay.json`, `replay/refusals.json`, `replay/commits.jsonl`, `replay/debt_added.json` |

The exit code is 0 when each step completed, whatever `tessr` found, and 3 when one failed or was cut short. A step that
fails still writes its JSON, with `"ok": false` and `error`. A step not run leaves no JSON.

Options:

- `--config init`, the default, lands what `init` drafted. When `init` declared nothing, `land` says so and fails.
- `--max-commits` (150), `--commit-limit` (120 s), `--total-limit` (1800 s) bound the replay; `--limit` (600 s) bounds
  any other `tessr` command.
- `--drop-trees` deletes the clones at the end. They borrow the source's objects, so they are small, and they break if
  the source repository is moved or deleted.

`--patterns` is a JSON list such as:

```json
[{"name": "RFC n", "kind": "token", "prefix": "RFC", "pattern": "\\bRFC[- ]0*(?P<n>\\d+)\\b"},
 {"name": "file name", "kind": "path", "prefix": "RFC", "pattern": "@filenames"}]
```

The group `n` holds the number. `@filenames` matches the file name of any registered document. `kind` is a free word.
Without `--patterns`, both are derived from each declared registry.

## Safety

- git may use only its `file` protocol, and proxies are dropped from the environment. No step can reach the network.
- One step has one engine alive at a time. Three machine-wide slots hold every harness process to three live trees.
- Each step stops its engine when it ends, fails, times out or is terminated, then looks in the process table and kills
  what is left. After a `kill -9`, run `trial.py sweep --out <folder>`; the engine also stops alone after 5 idle minutes.

## What the figures mean

**`init`.** `seconds` includes the harness's 0.25 s of waiting before each Enter;
`seconds_without_the_harness_waits` does not. A folder `init` asked about without proposing it has a `reason` and a
`numbered` count.

**`findings`.** `visibility` is `blocking`, `debt`, `unfinished` (refused by a commit, tolerated in a working tree),
`ignored`, or `hidden`: found only when `check_links = false` is removed, in a second copy. What
`citations.exclude` and `citations.history` leave unjudged is not measured; `not_measured` lists the patterns.

**`citations`.** `tessr`'s own list is `tessr system graph --json`: the citations and links in registered documents, and
each document's `outside_citers`. `tessr brief --list cited-by` gives the same one document at a time. The graph leaves
out a refused id in a file outside every registry, so the refused ones of `tessr check` are added. An occurrence is
`read` when one of these overlaps its characters on its line. `own_document` counts a document naming itself, left out of
`citing`. `places` counts distinct file, line and target over all patterns.

**`replay`.** Each commit gets one verdict:

| Verdict | Meaning |
|---|---|
| `pass` | the hook accepts the commit |
| `refused` | the hook refuses it for at least one finding this commit introduced |
| `refused_for_older_findings` | the hook refuses it only for findings that were already there |
| `not_judged` | `tessr` could not judge, for the reason in `problem`; neither a pass nor a refusal |
| `timeout` | over `--commit-limit`; neither a pass nor a refusal |

`refusals.json` holds each new finding once, at the commit that introduced it. A finding is the same as before when its
code, file and target are the same, or its code, file and line text, renames followed. Further fields:

- `followed`: the commands run from the printed `next:`, and whether they worked;
- `cleared_by_following`: whether the finding was gone afterwards;
- `seen_by_hook`: false when only the check of the whole tree found it. `missed_by_hook` counts these;
- `or_introduced_by`: earlier commits that were not judged and may be the true origin;
- `origin`: `following next:` when the finding appeared only after the `next:` was run.

`debt_added.json` holds new findings in debt files, which block nothing. `closing_check` judges the last commit afresh
and says whether it agrees with the state the replay carried. `stopped` says how many commits were replayed.

**`timing`.** `first_check` includes starting the engine, fetching the ledgers and building the index. The machine is
shared: read `load_average_before` with it.

## Where the replay differs from life

- **Merges are flattened.** Each first-parent step is judged as one ordinary commit. In life, the hook ran on each branch
  commit, and a merge made on GitHub ran no hook. Findings introduced and repaired inside a branch are not seen.
- **Nobody reacts.** A refused author would have corrected the commit. Here the project's commit is made as it was, so
  a finding stays open until the project repairs it. `refused_for_older_findings` is therefore inflated.
- **Only three things are followed**: `adopt` and `relink` for an unregistered file, and `fix` for a stale debt item in
  the configuration. A deleted document stays unbound, where a person would retire it.
- **Every author is up to date.** Each commit is pushed before the next, so conflicts between two clones never appear.
- **The configuration is of another day.** It was written for the tried commit and lands on the older start of the
  window. When it does not land, `replay` fails and says why. A debt item for a file that does not exist yet stays, as
  an `E-DEBT-STALE` in `baseline`. Findings already present there are in `baseline` and are
  never counted as refusals.
- **The first commits are chosen.** In a window longer than `--max-commits`, the later ones are not replayed.
  `selection` says how many.
- **Without the installed hook.** The harness runs `tessr system pre-commit`, the command that hook runs, with the index
  git names. `selftest.py` compares the two outputs on one refused commit.

## Other known biases

- A pattern can match text that is no citation, and `@filenames` also matches a file of the same name in another
  repository. A citation written in a form no pattern names is not counted. `tessr_reads.no_pattern_matched` shows the
  places `tessr` read that no pattern did.
- In `[RFC 10][ten]` with `[ten]: 0010-x.md` below, `tessr` reads the definition's line, so `RFC 10` counts as unread.
- `in_markdown_code` is an approximation, used only to explain an unread occurrence.
- Two runs give the same findings and verdicts. Times, ledger commit ids in messages and `next:` lines, and process
  counts differ.

## Proving that it detects

```
python3 -I selftest.py --src <alphagov__govuk-aws.git> --out <folder>
```

It plants, among others, a broken citation, a deleted cited document, a duplicate number and a rename in a copy, replays
them, and checks that each is recorded at its own commit and nowhere else. It takes about a minute.
