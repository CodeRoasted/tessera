# UGD-11 — CI: the Action's steps, inputs and log

In depth for UG-11: the Action's inputs, each of its steps in order, how findings decide the job, and every line it
prints in the job's log.

## 1. The Action and its runners

`action.yml`, at the root of Tessera's source repository, is a composite GitHub Action. Every step is `shell: bash`.

The Action is tested on Linux runners: Tessera's source repository runs it on every pull request. Its steps are
written for Git Bash on a Windows runner, which no live run has tested. There, a workflow runs `actions/setup-python`
before the Action, since the runner's own `python` may be the Microsoft Store alias, which runs no Python. No macOS
runner has tested it.

## 2. Its inputs

| Input | Default | What it sets |
|---|---|---|
| `remote` | `origin` | the name `.tessera/registries.toml` declares as `allocator.remote` |
| `tree` | `HEAD` | the tree `tessr check` judges: the commit the checkout produced |
| `on-findings` | `fail` | `fail` or `report`: whether findings fail the job (section 4) |

## 3. Its steps, in order

Each step fails the job on a non-zero exit, except the last.

1. Inputs. Any value of `on-findings` but `fail` or `report` fails the job before anything is installed, with
   `tessr: on-findings is fail or report; found '<value>'.`
2. Install. The Action installs `tessr` from its own checkout into a fresh virtual environment, with the runner's
   Python: `python3` on Linux and macOS, `python` on Windows.
   - A missing command, or one that runs no Python, fails naming the command and its exit code. A Store alias exits
     9009, which bash reads as 49.
   - A Python older than 3.12 fails naming the version found.
   - The build that judges is the Action's pinned ref. The step prints `tessr <version>, build <digest>` (UGD-21).
3. Remote. When `remote` is not `origin`, the Action first adds it as a second name for the checkout's remote URL,
   since `allocator.remote` must name a configured remote (UGD-15). Then, for every name, `origin` included:
   1. It asks the remote which branch its HEAD names. The step fails, naming the remote, when that HEAD names no
      branch.
   2. It fetches that branch into `refs/remotes/<remote>/`. A pull request's checkout holds only the pull request's
      own ref, and the Desired state is read from your Default branch (UG-15.1).
   3. It runs `git remote set-head <remote> --auto`, so that `check` reads that branch as the Default branch.

   A pull request whose configuration adds `project.default_branch` fails with `E-CONFIG-SCHEMA`: with a remote, the
   configuration names no Default branch.
4. Ledgers. `tessr system fetch` (`tessr help system fetch`) brings the Default branch, the ledgers, the reset refs and
   the floor refs in one `git fetch --prune`. A default fetch does not bring the Ledger refs, and `check` refuses to
   judge where nothing fetched them (`E-CHECK-LEDGER`, UGD-7.2). A Registry whose Ledger the remote does not hold yet is
   judged from its files (UGD-7.1.19).
5. Judge. The Action runs `tessr check --tree <tree> --fetched`. It passes `--fetched` because step 4 has just
   fetched the ledgers (UGD-7.1), so the stamp's line ends `ledgers <12 hex> (stated fetched)`.
   - Each finding is printed again as a GitHub workflow command, in `check`'s order (section 6).
   - Each Ledger that may be missing is printed as a warning (section 6).
   - The step's exit code is `check`'s, except under `on-findings: report` (section 4).
   - When `check` names a `baseline_candidate` (UGD-7.1), the step also prints a notice offering that commit as the
     identity baseline (section 6).
6. Stop. The Action runs `tessr system engine stop` whatever the judge step's outcome, so that no Tessera engine
   outlives the job on a self-hosted runner. This step never fails the job: a failure is printed as a workflow warning
   (section 6), and the step succeeds. The job's verdict is the judge step's.

The Action never pushes, never converges, never adopts and never mints. `contents: read` suffices, and it runs
unchanged on pull requests from forks, whose token is read-only.

## 4. Findings and the job: `on-findings`

| `check` exits | `fail`, the default | `report` |
|---|---|---|
| 0: no finding | the job passes | the job passes |
| 1, findings, none `E-CONFIG-*` | the job fails | the job passes, after `tessera: N findings reported, not failing (on-findings: report)` |
| 1, with an `E-CONFIG-*` code: a configuration or a `.tessera/ignore.toml` that `check` refuses | the job fails | the job fails |
| 2: it cannot judge (a shallow or a partial clone, ledgers never fetched, a missing one its files do not decide) | the job fails | the job fails |

- `N` is the number of findings `check --json` lists under `errors`. The line reads `1 finding` for one.
- Ignored findings (`.tessera/ignore.toml`, UG-7.3 and UGD-7.3) are no findings in either mode. They are listed with
  their reasons and never counted. A stale ignore item (`E-IGNORE-STALE`) is a finding like any other.

## 5. Which events run it

The `on:` block of your workflow decides. With the block of UG-11.1, the Action runs on every pull request update,
every merge queue run (`merge_group`) and every push to the Default branch. Each job is one full-history checkout, one
install and one `check`. To run fewer, narrow the block to pull requests only or to the Default branch only.

## 6. The lines it prints in the job's log

Read this section when a program reads the job's log.

The install line is `tessr <version>, build <digest>`: the installed package's version and its build digest whole, 64
hex digits, where `tessr --version` prints the first twelve.

When the pull request stops judging something (UGD-7.1.11), the first annotation tells the reviewer. It is one
`::warning`, at the first place that changed:

<!-- replay: not run: the log of a GitHub job, which the replay does not run -->

```
::warning file=.tessera/registries.toml,line=14,title=this pull request stops judging::2 changes: citations.exclude += drafts/** (3 files); ignore += E-CITE-UNKNOWN of DEC-41 in docs/history/2019-notes.md, reason: A quotation of a former project's numbering, kept verbatim.
```

GitHub shows it in the pull request's **Files changed** tab. The Action also gives an output, `look`, such as `stops
judging 2 things: citations.exclude`: the name of the red job that UG-11.2.1 explains. It is empty when there is nothing
to look at: a note that the pull request adds and excludes is in the warning alone. Neither needs a right to write, so a
fork's pull request can show both. A runner keeps 4,096 characters of it. A longer list stops at a whole part and ends
`and <n> more, which tessr check prints`.

A finding's annotation is `::error file=<path>,line=<line>,col=<col>,title=<code>::<message>`.

- `line` and `col` appear only when the finding's location carries them.
- In the message, `%` is written `%25`. In a property's value, `:` and `,` are written `%3A` and `%2C` too.
- A control or a format character, a separator of lines or paragraphs and a byte that is no UTF-8 are written as their
  escape, such as `\n` or `\x1b`, in the message and in a property.
- A finding located in no file, such as `E-CHECK-LEDGER`, names its location as the `file`. A shallow checkout,
  located at `.git/shallow`, prints:

  <!-- replay: not run: the log of a GitHub job, which the replay does not run -->

  ```
  ::error file=.git/shallow,title=E-CHECK-SHALLOW::this clone is shallow, so the identity of cited sections cannot be judged
  ```

The last line of the judge step is `tessr check --tree <tree> exited <code>`. Under `on-findings: report` with
findings, `tessera: N findings reported, not failing (on-findings: report)` follows it.

The identity baseline notice appears when `check`'s `--json` names a `baseline_candidate` (UGD-7.1): `::notice
title=identity baseline::<commit> can be the identity baseline: [identity] baseline = "<commit>"`, where `<commit>` is
the full commit id.

A missing Ledger's warning appears for each Registry that `check`'s `--json` lists under `missing` (UGD-7.1.19): the
remote holds no Ledger of it, though a number landed after its declaration, or it is the Global registry. The job stays
green when `check` finds nothing else:

<!-- replay: not run: the log of a GitHub job, which the replay does not run -->

```
::warning title=missing ledger::adr: this job found no ledger of adr: it judged the files alone, where a retired entry or name reads as bound; with a network: tessr system fetch; if a fetch finds no ledger, whoever owns these numbers: tessr setup converge; see tessr explain E-ALLOC-ABSENT
```

The stop step's warning appears when `tessr system engine stop` fails, whether a Tessera engine keeps its lock
(`tessr explain E-ENGINE-STOP`) or for any other cause:
`::warning title=tessr system engine stop::tessr system engine stop exited <code>: <its output>`.
Its output is escaped as a message is.
