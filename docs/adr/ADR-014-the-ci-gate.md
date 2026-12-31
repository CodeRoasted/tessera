# ADR-14 — The CI gate

## 1. Context

The commit hook is the first gate, and it is bypassable (`git commit --no-verify`). A gate that
cannot be skipped runs where the change lands: on the pull request and on the default branch.

## 2. Decision

- **A GitHub Action**, `action.yml` at this repository's root, versioned with `tessr` (one ref, one
  build), built beside the MCP door (RUL-52). Its steps, each failing the job on a non-zero exit:
  refuse an `on-findings` value other than `fail` or `report`;
  install `tessr` from the Action's own checkout, so
  the tool judging is exactly the pinned build (its version and build digest logged); add the
  declared remote name when it is not `origin`; record the remote's default branch; run `tessr system fetch`, which brings
  the default branch, the Ledgers, the reset witnesses and the floors in one fetch, the projection of an absent Ledger
  reading the floors (ADR-2.2, ADR-8), so CI never judges a Ledger after a reset without its witness; run `tessr check
  --tree <tree> --fetched`, so an unknown id is called a wrong id there rather than sent to a fetch the job just made; stop
  the engine whatever happened.

  *Amended* on 2026-12-06 (RUL-116; AC-117, AC-192): the Action refuses no platform. The list opened with a step
  that refused a Windows runner until the signed binary. RUL-116 made Windows a track of its own, ahead of the
  signed binaries, and the same steps run under Git Bash on a Windows runner.
- **Inputs**: `remote` (default `origin`), `tree` (default `HEAD`), and `on-findings` (RUL-86; default
  `fail`).
- **It judges the merge commit** on a pull request (RUL-63): the checkout's `HEAD`, the tree the
  default branch would hold if it merged now; on a push to the default branch, the pushed commit.
  That tree is judged with its own configuration, as every tree is (ADR-8.2), so a pull request gets
  the verdict its merge will get.
- **It shows the reviewer what the pull request stops judging** (AC-draft-2b4b1f-2). Where `check`'s `--json`
  holds a `configuration.loosens` that is not empty (ADR-8.2), the Action prints one `::warning` at its first line in
  `.tessera/registries.toml`, before every other annotation and under both values of `on-findings`. GitHub shows it on
  the pull request, under that line in the files that it changes.
  - **A red check that says "look" stands on the conversation tab**, which does not show the warning. On a pull request,
    the Action gives one output, `look`: `stops judging 60 things: citations.exclude`, the number of parts that the
    branch left judged (`judged_before`, ADR-8.2) and the key of the first. It is empty where there is none: what the
    change itself adds, and leaves out, is in the warning alone. The documented workflow has a second job, `look`, that
    runs where the output is not empty, has it for its name, and fails. Nobody requires that job. Its own page says
    `Look before you approve. Nothing is broken.`, then what to look at and where.
    - It has more than one cause: findings added to a debt file (ADR-8.2) are the second, after `; `. A cause is a
      number, a noun and one key or path. Nothing else that a contributor wrote enters it, and it is one line of 100
      characters at most.
    - A repository that keeps the workflow of one job has the warning alone.
  - **One warning holds every part**, an accepted finding with its reason among them. A runner sends ten warnings a step
    and 4,096 characters of each, and drops the rest in silence. So the text opens with the number of its parts, stops at
    the last whole one that fits, and says how many it leaves: `and 3 more, which tessr check prints`. It names keys and
    files, since a line of the merge commit may stand elsewhere in the branch.
  - **It needs no token that writes**, so a pull request from a fork shows it too. Where a forge holds the workflow of a
    first contributor until a person starts it, no verdict of any kind shows before.
  - **What breaks if this is wrong.** Said in the job's log alone, or in the changed files alone, a reviewer who approves
    from the conversation tab never reads it. Required, the job would stop each honest change of the configuration. Red
    for each note that a pull request adds and excludes, it would teach the reviewer to pass over it.
- **Full history**: the documented checkout sets `fetch-depth: 0`, and `check` in any shallow
  repository exits 2 `E-CHECK-SHALLOW` before judging (RUL-62).
- **Severity** (RUL-82, RUL-86): `on-findings: fail` (the default) makes `check`'s exit code the
  job's; `report` prints the findings and a count line and exits 0 on findings; a run that cannot
  judge (exit 2) always fails; any other value fails before installing; ignored findings are never
  counted, and a stale ignore entry is a finding.
- **A missing Ledger warns**: each `missing` entry of `check`'s `--json` (ADR-2.2) is printed as a `::warning`, and
  the job's result stays `check`'s. A green job would else hide that it read the files alone. One sentence serves a
  Registry and the Global registry, so it names no landed number, which a names file never states, and it names both
  ways out: the fetch, and the start of the numbers by their owner.
- **Read-only**: it never pushes, converges, adopts or mints; `contents: read` suffices, and it runs
  unchanged on pull requests from forks.
- **Branch protection on this repository** (RUL-81, RUL-89): the default branch requires the
  `tessera` check for everyone, administrators included, with no bypass list; getting past it is a
  visible act (protection off, the change, protection on). It is enabled once the documentation
  refactor is done.
- **This repository's workflow** runs on pull requests and on pushes to the default branch only
  (RUL-88).
- **Publication**: published with the repository, pinned by commit SHA in the documentation, never
  by a moving tag.

## 3. Why

- Judging the head of a pull request passes a pull request whose citations break only when merged
  (a section renamed or removed on the base meanwhile); the merge commit is the tree the default
  branch receives.
- Under the former rule (exit 2 only when a cited line needed missing history), a shallow CI passed
  for weeks and failed one day on an innocent pull request; refusing every shallow repository makes
  the verdict independent of which citations happen to need history.
- Severity as an Action input governs CI only; as a desired-state key, choosing `report` for CI would
  also stop the commit hook from refusing.
- A gate that cannot judge is never green.
- No standing exemption: a bypass list would make the required check optional for exactly the people
  who can change it.

## 4. Consequences

- **The job is a gate only once branch protection requires it**, a repository owner's setting
  documented beside the Action.
- **A fresh CI clone cannot detect a Ledger regression** that happened before it fetched; CI judges
  the Ledger it is given.
- **A full-history checkout costs time** proportional to the history; the scale test measures it,
  and a partial clone is the candidate remedy, unmeasured.
- **A fresh CI clone pays the full attribution build** each run unless it restores the Derived index.
- **The trigger set is the cost driver**: one checkout, one install and one `check` per job; a
  repository narrows its `on:` block or runs its own runner.
- **Non-goals**: no pull request comments, which need a token that writes, no other CI system (they run the
  same commands by hand).

## 5. Alternatives rejected

- **Judge the pull request's head commit.**
- **Keep the former shallow rule.**
- **A desired-state key for severity** (`[ci] on-findings`).
- **Converge or mint in CI.** The gate would become a writer, and fork pull requests could not run it.
- **Trigger on pushes to every branch** for this repository: minutes spent for no merge judged.

## 6. Acceptance criteria

- AC-113 — The gate
- AC-114 — Full history
- AC-115 — Ledgers and permissions
- AC-116 — One build
- AC-117 — Platforms
- AC-123 — CI severity
- AC-draft-2b4b1f-2 — The Action shows on the pull request itself what the change stops judging
