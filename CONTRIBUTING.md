# Contributing to Tessera

## Contributing from a fork

A contributor outside the maintainers never mints: a number is granted only by a push to this repository's ledgers,
which a fork cannot make. You write each new Entry as a Draft, under a Provisional id, and the maintainer grants its
number when your change lands.

1. **Clone this repository, not your fork.** A fork holds the branches and none of the ledgers, so `tessr check` and
   the commit hook find no Ledger to read in a clone of it, and refuse `E-CHECK-LEDGER`. Clone this repository, where
   `tessr` reads the ledgers, add your fork as a second remote, and push your branch there.
2. **Draft every new Entry**: `tessr mint <registry> "<title>" --provisional` (UG-3). It writes the Entry under a
   Provisional id, `<PREFIX>-draft-<clone6>-<k>`, writes nothing on any remote, and spends no number. Cite the
   Provisional id while you write; on your branch the commit hook counts your drafts in one notice and lets the
   commit through.
3. **Open the pull request.** Its Tessera check refuses a Provisional id (`E-CITE-PROVISIONAL`, UG-3): that red
   check is expected, and stays until the maintainer syncs.
4. **The maintainer lands it.** When the change is accepted, the maintainer runs `tessr sync` on its branch: sync
   grants each Draft the next number of its Registry, renames its file, and rewrites every Citation of its
   Provisional id. The maintainer commits those rewrites, and the check passes.

**The contributor licence agreement.** A pull request is accepted only once its author has signed the project's
contributor licence agreement.

## The owner's approval validates

In this repository every branch drafts (`policy.draft = "all"`), and the agents work on branches of this repository,
not forks. A pull request that mints holds Drafts under Provisional ids, so its `tessera` check is red. The owner's
approving review of its head is the validation, and nobody types a command. Nothing merges by itself: the owner presses
Merge.

1. **The review rings a bell.** `.github/workflows/review.yml` runs on every review as the pull request defines it,
   so it holds no permission and names no secret. Its completion starts the two workflows below, which run as the
   Default branch defines them, in the environment `validation`. That environment admits the Default branch alone,
   and it holds the key of the GitHub App `coderoasted-tessera-validator`. No secret may live in the repository's or
   the organization's scope: a workflow a pull request defines receives every one of them.
2. **The validator validates.** `.github/workflows/validator.yml` reads the pull request again from the API. It acts
   only when an account that the Default branch's `.github/CODEOWNERS` names for every owned path the change touches
   has a standing approval that covers the present head, and the branch is of this repository. In a fresh clone of that
   head it runs `tessr system fetch`, `tessr draft stop --plan`, `tessr draft stop --digest` of the plan and `tessr
   check`, with the build of `tessr` that the workflow pins (`TESSR_COMMIT`), never the Default branch's `src/` nor
   anything of the pull request, which may therefore change the gate too (`ci/`, `action.yml`, `.github/` but its
   workflows). It commits the result as the App, `Validate the draft`, signed by GitHub, attests it with the App's check
   `validation`, then moves the branch to it, without force. Just before it grants the first number it reads the
   approvals again. A head that drafts nothing has nothing to validate, and nothing is written.
3. **The checks run again, and `verdict` decides.** The validation commit starts `tessera`, `tests` and `identity`
   like any push. `.github/workflows/verdict.yml` posts the check `verdict`, which the ruleset of `main` requires from
   the App. It passes when every other check the rules of `main` require, read from GitHub at each run, is a job that
   ran in this pull request's workflow runs on its head, from the workflow file that defines it, and succeeded; rules
   it cannot read fail it. When the change touches an owned path, an owner's approval must also cover the head: the
   approved commit itself, the App's attested validation of a covered commit, or a clean merge of `main` or of the
   layer below into one. So a push after the approval, a status a branch posts, and a head whose message skips CI all
   leave `verdict` short of success. Once it is green, the owner presses Merge.

**When nothing is validated, the App's comment on the pull request says so:** what was refused in its first line, then
why, then what to do. It is the one comment that also says what the head drafts, edited in place at each run, and it
reads "Validated" once that is true. A refusal is also the App's check `validation`, failed, on the head, in the same
words. When the validator's run itself died, a run of `verdict.yml` that its end starts says it, and whether numbers were
already granted, as the Ledger holds them. On a stack, the layers beside the refused one name it.

A pull request that drafts and changes a file of `.github/workflows/`, itself or in a layer below, is refused before any
number: the App has no permission to write workflows, and whether GitHub lets it move such a branch is not known. Land
the workflow's change in a pull request of its own, which drafts nothing, then update the branch from `main`. The
comment says so as soon as the draft is read, before anybody approves.

**A stack.** Pull requests may be stacked, each one's base the branch of the one below, and linked, which GitHub does on
request: `gh api repos/CodeRoasted/tessera/stacks -F 'pull_requests[]=<bottom>' -F 'pull_requests[]=<next>'`. Link them
before the push whose tests are to count, since a run started earlier tests the layer without `main`. The owner approves
the layers in any order, and merging the top lands them all.

- **One run validates the whole stack,** from the bottom up, once every layer is approved. Written earlier, the
  validation of a layer would put the next one in conflict, and GitHub starts no workflow for a review of a pull request
  in conflict. `verdict` names on each layer what the stack waits for. A layer that is still a GitHub draft holds back
  itself and the layers above it, not those below.
- **To validate only the lower layers,** run **Actions → validator → Run workflow** with the number of the highest one
  wanted; each must be approved. The layer above may then show a conflict: once it is approved, run the workflow again
  with its number.
- **A layer must hold what the layer below holds.** When a lower layer changes, merge its branch into the next one, and
  so on up. The approvals above stand when each merge is clean. Never force-push a layer once it, or the layer above it,
  is approved: the approval of the layer above then counts no more, because it was given on another diff. Never press
  "Rebase stack", which drops the validations.
- **`verdict` is green on a layer only when it is green on the one below,** and it is posted again on every layer when
  any of them changes. A stack nobody linked is never green above its first layer: merged, that layer would land in the
  branch below, not in `main`.
- **When only the lower layers are merged,** GitHub makes `main` the base of the next. A layer that holds a validation
  keeps its head and its approval. GitHub rebases any other under the name of who merged, `identity` refuses that
  commit, and the lane pushes the layer again for a new approval.

A base changed by hand, a layer above another reopened, or a layer below landed by squash, ends every approval and every
run given before it: push, and approve the new head. A pull request into `main` keeps its approval when it is reopened. Only the Merge method keeps a stack's validations.

What a head drafts is said on the pull request before anyone reviews it. On each new head, when its first workflow
completes (`tessera`, within about a minute of the push), `verdict.yml` reads the head's plan with the pinned build, in
a job that holds no credential, and the App posts it twice: its check `drafts` on the head, and one comment on the pull
request, edited in place on each push, that names the acts the head drafts and the numbers approving it grants
(`AC-draft-386625-1 → AC-494`) and the names it binds, each counted as one act (`"Portal" → TERM-42`), or says that
it drafts none. A layer's count is its own, without the drafts of the layers below. On a head that holds drafts, the `tests` workflow runs no test: its job `drafting` reads the App's
`drafts` from the Default branch's `ci/validator.py`, and `linux` is skipped, with the notice "drafting head, tests run
after validation". `verdict` reads such a head as waiting (`waiting for the owner's approval: 1 draft`), never as a
success, and on any other head it reads a skipped `linux` as failed, so the tests that let a pull request land are
always those of its validated head.

A drafted ending, a line of `.tessera/moves` that retires, releases, restores or relinks, is no such act: no
validation writes it (ADR-34.2.11.7), so it never holds a head. The comment and the check `drafts` name it, it lands
with the branch under the owner's review of `.tessera/`, and `main` reads it at once. The first validation of any pull
request after the landing records it in the Ledger, its commit and its check `validation` naming it (`Recorded:
retire AC-532 in acceptance`); the line, recorded, is deleted by the first validation of a branch that holds it.

An approval that a later push leaves behind is dismissed. When it no longer covers the head, `verdict` dismisses it as
the App, with the message `dismissed: <commit> came after this approval`, and the pull request waits for a new review.

A run that stopped part way is run again: the run's "Re-run", or **Actions → validator → Run workflow** with the number
of the highest pull request to validate. A number already granted stays granted, and the next run takes the stack where
the one before left it. Moving `TESSR_COMMIT` is a change to an owned file, and so it is the owner's to approve.

## The command /mnemosyne

The owner comments `/mnemosyne`, that word alone, on an open pull request. Mnemosyne, one agent on the Claude Platform,
reads what the pull request changes in the knowledge files (`docs/`, `src/tessr/manual/`, the readme, this file and
`AGENTS.md`) and answers in one comment: where the changed texts contradict each other or the records. It is advice: it
approves nothing, blocks nothing and writes nothing in the repository. An eye on the comment says that it reads, and the
answer comes within a quarter of an hour. Anybody else's comment starts nothing and gets no answer.

It reads the commit that is the head when the run starts, and the answer names it: a push made between the comment and
that moment is read too. The same commit is not read twice. A call that is refused, too dear or failed says so in the
same comment, with what it spent or may have spent. If GitHub takes no comment, the run's log holds the answer: read it
there, and do not pay for it again.

`ci/mnemosyne.md` is what the agent is told. `.github/workflows/mnemosyne.yml` holds the two caps.

**What it can cost.** The caps stop the next request to the model, never the one in flight, and the platform has no
setting that bounds what one request reads or writes. A text written to make the agent spend could reach the worst case.

| | The cap | The worst case |
|---|---|---|
| A call, `USD_PER_CALL` | $1.50 | $5.28: the cap, then one request that reads a whole context ($2.50) and writes the longest answer ($1.28) |
| A day, `USD_PER_DAY` | $5.00 | $8.78: $3.50 already spent, then one call at its worst |

These are the prices of Claude Sonnet 5.6 in December 2026; the time a session runs adds two or three cents. A day
begins at midnight UTC, so two days' money can go in one hour. The day's worst case supposes that no earlier reading
still runs: one that could not be stopped, which its comment says, counts for $1.50 until it ends. **The real ceiling is
the monthly limit of step 1.**

### Set it up

Once, by the owner, in this order: the limit on the money comes first, the switch last. There is no key to keep: GitHub
signs who runs, and the platform admits that run alone. Until step 4 is done, a call answers "turned off" and spends
nothing.

1. **A workspace of its own, with a monthly limit.** In the Claude Console, open
   [Workspaces](https://platform.claude.com/settings/workspaces), **Create workspace**, and name it `mnemosyne`. Put
   nothing else in it: the day's cap counts every session it holds. Copy its id, `wrkspc_…`.

   Then open [Spend limits](https://platform.claude.com/spending/spend-limits). Under **Workspace limits**, select
   `mnemosyne`, click **Set limit** beside **Monthly spend limit**, and give the most you accept to lose in a month.

   *Right when:* you load that page again, select `mnemosyne`, and read your amount beside **Monthly spend limit**. **Do
   not go on without it:** a workspace with no limit has the organization's.

2. **The agent and its environment.** They are two empty shells: each call sends the prompt, the model and the tools
   this repository holds. Use a terminal of your own, on a machine where no agent works. First see which profile is
   active:

   ```bash
   ant profile list
   ```

   *Right when:* it prints your profiles, a `*` before the active one, most often `default`, or says that there is none.
   Remember that name. Then sign in, with the workspace's id in the place of `wrkspc_…`:

   ```bash
   ant auth login --profile mnemosyne --workspace-id wrkspc_…
   ant --profile mnemosyne beta:agents create --name mnemosyne-command --model claude-sonnet-5-6
   ant --profile mnemosyne beta:environments create --name mnemosyne-command --config '{type: cloud, networking: {type: limited}}'
   ```

   *Right when:* the browser says that you are signed in, the second command prints an `id` that begins with `agent_`,
   and the third one that begins with `env_`. Copy both. Without `--config`, the agent's container reaches the whole
   network. Look at what you made:

   ```bash
   ant --profile mnemosyne beta:environments retrieve --environment-id env_…
   ```

   *Right when:* `networking` says `limited`, with no host in `allowed_hosts` and neither `allow_package_managers` nor
   `allow_mcp_servers` true. Each call checks it again, and refuses to read otherwise.

   **End the sign-in now.** It is the active one for every program of this machine that uses Claude's tools, and what it
   spends counts in no cap but the monthly limit:

   ```bash
   ant auth logout --profile mnemosyne
   ant profile activate default
   ant profile list
   ```

   Write the name you remembered if it was not `default`. *Right when:* the first command says `Logged out of profile
   "mnemosyne"` with no warning above it, and the last shows the `*` before your own profile. A warning that it `could
   not revoke` means that the sign-in still lives on the platform: sign in and log out again. If you had no profile, the
   second command says that `default` doesn't exist, and nothing more is needed.

3. **The rule that admits the run.** On the Console's [Workload
   identity](https://platform.claude.com/keys/workload-identity) page, click **Connect workload**, then **GitHub
   Actions**. Give the workspace `mnemosyne` alone, the scope `workspace:developer`, a lifetime of 600 seconds and this
   match, as it stands. The numbers are the organization's, the repository's and the owner's:

   ```json
   {
     "subject_prefix": "repo:CodeRoasted@285715596/tessera@1482016076:environment:mnemosyne",
     "audience": "https://api.anthropic.com",
     "claims": {
       "actor_id": "268995561",
       "event_name": "issue_comment",
       "workflow_ref": "CodeRoasted/tessera/.github/workflows/mnemosyne.yml@refs/heads/main"
     }
   }
   ```

   *Right when:* the rule, opened again, shows these five values, that scope and that one workspace. Copy its id,
   `fdrl_…`, and the organization's, on the [Organization](https://platform.claude.com/settings/organization) page.

4. **The switch.** First, on each machine where agents work, `gh auth status` lists no login of the owner's; if it does,
   `gh auth logout --hostname github.com --user <the owner's login>`. Whoever holds that login calls as the owner, and
   approves as him.

   In the repository on GitHub, **Settings → Environments**. If `mnemosyne` is not listed, **New
   environment**, with that name. If it is, open it: a call made too early has GitHub create it, with no rule. Either
   way, under **Deployment branches and tags**, choose **Selected branches and tags** and add the branch `main`. Then,
   under **Environment variables**, not secrets, add the four:

   | Name | Value |
   |---|---|
   | `ANTHROPIC_ORGANIZATION_ID` | the organization's id |
   | `ANTHROPIC_FEDERATION_RULE_ID` | `fdrl_…` |
   | `MNEMOSYNE_AGENT_ID` | `agent_…` |
   | `MNEMOSYNE_ENVIRONMENT_ID` | `env_…` |

   They are names, not keys, and a public log may show them. *Right when:* the page, loaded again, shows `main` as the
   one branch allowed, and the four variables.

5. **A first call,** which is paid. Comment `/mnemosyne` on a small pull request that changes a file of `docs/`. *Right
   when:* an eye appears on your comment, then an answer that says what it cost, and the Console shows one session in
   the workspace. "Does not admit this run" means that step 3 is not right; the comment links the page that says why.

   An answer does not prove the rest: it comes just as well with no monthly limit, a rule that admits too much, or an
   environment open to every branch. Load the pages of steps 1, 3 and 4 once more.

   **Never re-run a call from the Actions page:** comment again. A run started again can pay for a second reading.

### Turn it off

The first line is enough to stop new calls. To stop everything, do all five, in this order:

1. **The workflow:** on GitHub, **Actions → mnemosyne → Disable workflow**. *Right when:* the page says that the
   workflow is disabled. The runs it had already started, or put in the queue, go on.
2. **The runs:** on the same page, open each run that is queued or in progress, and **Cancel workflow**. A run that is
   cancelled while it reads stops its session and says so in its comment. *Right when:* no run is queued or in progress.
3. **The rule:** on the Console's [Workload identity](https://platform.claude.com/keys/workload-identity) page, archive
   it. No run is admitted from then on; one admitted before keeps its access for ten minutes at most.
4. **A session still running,** if the comment of a cancelled run does not say that it was stopped. It would go on to
   its cap. Sign in as in step 2 of the setup, then:

   ```bash
   ant --profile mnemosyne beta:sessions list --status running --status rescheduling
   ant --profile mnemosyne beta:sessions:events send --session-id sesn_… --event '{type: user.interrupt}'
   ```

   *Right when:* the first command, run again a minute later, lists nothing.
5. **The sign-in:** log out and make your own profile active, with the three commands that end step 2 of the setup.
   *Right when:* they show what they show there.

## Where the code lives, and how to run the tests

`src/tessr/` holds `__init__.py` (the version constants), `__main__.py` (`python -m tessr` runs the CLI) and nine
domain packages (ADR-19). A domain's `__init__.py` is empty, so importing a domain imports nothing and every import
names its module; a module's file name is unique across the package. A domain imports only the domains below it in
this order: `engine`, `recovery`, `migrations`, `citations`, `registries`, `config`, then `documents` and
`foundation`, which import no other domain; `doors` imports `foundation` only, because a door is a fresh process
per call and must not pay for the engine (ADR-3). The console script is `tessr.doors.cli:main`, the engine starts
as `python -m tessr.engine.engine`, and the configuration schema, the draft's head and the presets are resources of
`config` (`config/schema/`, `config/draft.toml`, `config/presets/`). The build digest covers the whole package directory
(UG-21.1).

`tests/` mirrors the domains: one directory per domain, each test file named `test_<module>.py` or
`test_<module>_<aspect>.py` after a module of its domain, plus `system/` (the product as a whole: the repository
checking itself, installation, locality, the Action, the layout), `measure/` (the scorers of `tools/measure/`),
`support/` (what test files share; no test file imports another) and `fixtures/`. `tests/system/test_layout.py`
checks every rule of this section from the tree (AC-136 to AC-139).

A developer's fast run needs `pytest-xdist` and leaves the `slow` criteria out:

```
pytest -n auto --dist worksteal -m "not slow" -p no:cacheprovider
```

Without `-m` the same command runs everything; the `slow` criteria alone run serially, `pytest -m slow -p no:cacheprovider`,
so that their latency and fairness figures are not read under the load of other tests. On a parallel run the workers take
the longest tests first, one each (`tests/support/order.py`); a serial run keeps the collection order, and both run the
same tests. A test still running after 600 s, the `thread_stacks_seconds` bound, writes every thread's stack to the run's
standard error, and again each 600 s more; a failing test's report carries every thread's stack at the failure
(`tests/support/stacks.py`).

| Domain | Subject | Modules |
|---|---|---|
| `engine/` | the engine process, its operations, its response bounds, its limits, its connections, and its answers read from a folder above the clone | `engine`, `service`, `bounds`, `limits`, `connections`, `folder` |
| `recovery/` | the red buttons (ADR-13) | `reset`, `purge` |
| `migrations/` | form migrations and moves that keep every id | `migrate`, `move` |
| `citations/` | the Citation definition and everything judged from it | `citations`, `identity`, `rollout`, `links`, `resolution`, `brief`, `suggestions`, `hints`, `navigation`, `ignore`, `naming`, `scopes`, `horizon`, `check` |
| `registries/` | a Registry's state: judged trees, the Ledger, Entry states, convergence | `trees`, `history`, `index`, `ledger`, `granted`, `allocator`, `entries`, `changed_names`, `names`, `adoption`, `converge`, `agents` |
| `config/` | the declaration: parse, validate, name files, propose; its schema and presets | `config`, `wildmatch`, `template`, `detect` |
| `documents/` | a document's bytes read into addressable text | `markdown`, `anchors`, `address`, `forms`, `rows`, `shapes` |
| `foundation/` | what every process shares: errors, git, the locks, the log's stamp, per-clone state, the wire, the hint's note, and the pinned text functions every reader of a word applies: the one slug and case folding, over the Unicode 15.0 tables, and the edit distance | `errors`, `gitio`, `lock`, `logstamp`, `runtime`, `wire`, `notes`, `unicode15`, `slug`, `spelling` |
| `doors/` | the thin clients (ADR-3) and the LSP and MCP doors' log | `cli`, `client`, `doorlog`, `hint`, `lsp`, `mcp` |

Each module's docstring states its responsibility.

A request flows `cli` → `client` → HTTP → `engine` → `service` → (`config`, `converge`,
`allocator` → `ledger`, `gitio`). Reads (`status`, `setup validate`, `resolve`, `adopt --plan`,
`registry migrate --plan`) run on the request thread;
every side effect runs on the engine's single worker thread, one at a time; the mint requests
waiting at the head of the queue when the worker reaches the first of them run as one operation.

## The tests workflow

`.github/workflows/tests.yml` runs Tessera's own test suite on GitHub-hosted runners, its Linux leg, on every pull
request and every push to the Default branch; its verdict `linux` is a required check.
`.github/workflows/tests-windows.yml`, the Windows leg, and `.github/workflows/tests-macos.yml`, the macOS leg, run
every 6 hours on the Default branch (from 00:17 UTC for Windows and 00:37 UTC for macOS) and on a dispatch, never on a
pull request or a push: their parts, 32 on Windows and 27 on macOS, over half an hour each, held the
runners every pull request waited for. On 2026-12-29 a whole run took 57 min on Windows, and 5 h on macOS, where GitHub
gives us five machines at once at most, and gave fewer. Their verdicts `windows` and `macos` are not required checks, and `verdict` never
waits for them: a rule that requires either one makes `verdict` fail, naming the check to remove from the rule. To test
a pull request's branch on Windows or macOS before it lands, dispatch the leg on it,
`gh workflow run tests-windows --ref <branch>` or `gh workflow run tests-macos --ref <branch>`. Each leg installs its
tools pinned: the Python ones from `.github/test-requirements.txt` under `--require-hashes`, and Claude Code as the
native binary at the version `tests/fixtures/validated-claude-code-version.json` records, checked against its sha256
before it runs. That fixture records the version `claude plugin validate --strict` last passed at, and the suite fails
when the workflow installs another one.

**The scheduled legs tell.** No pull request waits for Windows or macOS, nor for Linux's nightly run, the only one that
starts every process of the tests for real. So `.github/workflows/nightly.yml` says when one is red on the Default
branch: it keeps one open issue for each system, edited after each run, with the first red commit, the count and the
tests that are new since the run before, and closes it on a green run. To judge a repair on the Default branch before
the next schedule, `gh workflow run tests-macos --ref main` or `tests-windows`, with its default inputs, or
`gh workflow run tests --ref main -f starts=real`: a dispatch counts as a scheduled run does. A part that has run for 75
minutes fails the test it is on, by its name, and stops.

**A release waits for Linux with real starts, Windows and macOS on its own code.** The release workflow publishes nothing
unless the newest whole run of each system on the head of the release pull request is green: that head is the tagged
commit but for the line that states the version, and what `main` says is of other code. The pull request's own Linux run
does not count, since it forks the processes of its tests. macOS has taken 5 h, so start the three before you ask for the
tag, and push nothing to that branch after:

```
gh workflow run tests --ref <release branch> -f starts=real
gh workflow run tests-macos --ref <release branch>
gh workflow run tests-windows --ref <release branch>
```

Once all three have ended, ask what the release workflow will ask:

```
GH_TOKEN="$(gh auth token)" REPOSITORY=CodeRoasted/tessera DEFAULT_BRANCH=main \
  python3 -I ci/nightly.py release <head of the release branch> <release branch>
```

When the tag is already there, start the missing run as the refusal says, then re-run the refused job. A red release is
not repaired by another run: repair `main` and cut a new release, with a new number. Re-run the red run only when its
machine failed, and no test.

**The preflight runs first.** On every event, the job `preflight` runs `python3 tools/suite.py --preflight` on two
runners, half on each, and no other test job starts unless both are green. It holds the tests that go red most: the test
functions your branch adds or changes, every test marked `reads_repository` or `runs_scripts`, and the tests of
`tools/preflight.tsv`, which caught the most planted faults and the most red runs for each second they take. After the
linter, it runs first what was red in the most runs, and it stops at ten failures. A green preflight lets nothing land:
the whole suite still runs after it. When you rename or delete a test that the list names as `caught`, the preflight
refuses to run until you correct its line. When such a test skips, or the preflight outgrows its time, the job is red:
make the list again with `tools/preflight_select.py`, which reads the seconds of a recent green run, the faults of
`tools/mutation/` and the last red runs.
A branch that changes hundreds of tests does not fill it: one case of each changed function runs first, and after
7 minutes the changed tests that are in for no other reason are left to their parts, with their count printed.
The tests of the validator are left to their part, since they alone would outgrow it (`LATER`,
`tests/support/preflight.py`), and so is every test marked `slow`, changed or not.

**The linter runs before the suite.** The first check of the preflight, and of each part, is
`ruff check src tests tools ci`, at the version `.github/test-requirements.txt` pins and with the rules `pyproject.toml` states: defects only (an unused import or
variable, an undefined name, a redefinition, an f-string with no placeholder, an invisible character written
unescaped, a `noqa` that silences nothing), never style. Any finding fails the job before the suite starts. The
configuration names its ruff version (`required-version`), so a ruff of another version refuses it on a desk too.
The same step, at the same pin, closes the job of Tessera's own gate, `.github/workflows/tessera.yml`, which runs on every pull request
and every push to the Default branch: it runs whatever the check before it found, and any finding fails that job.

**A landing runs the tests its change can break.** A landing runs the suite through
`python3 tools/suite.py --base <the main it lands on>`, which reads the paths the change names
(`git diff --name-only --no-renames`) and runs the parallel half, every test not marked `slow`, over what they select:

- every test, when a path is under `src/`, `tests/support/` or `tests/fixtures/`, is a `conftest.py` or an
  `__init__.py` under `tests/`, is pytest's configuration (`pyproject.toml`, and at the root `pytest.ini`, `tox.ini`,
  `setup.cfg`, `conftest.py`), `.github/test-requirements.txt` or `tools/suite.py` itself: a change under `src/`
  reaches about 96 % of the suite's time through the CLI and the engine (measured 2026-11-19), so no finer rule pays;
- a changed `test_` file: that file;
- any other file under `tests/`: every test file of its directory;
- a path under `tools/` or `ci/`: the tests marked `runs_scripts` and those marked `reads_repository`;
- any other path, a document, the agent files, the editor extensions, the action, a workflow: the tests marked
  `reads_repository`.

The script prints the rule each path met. Its parallel half runs 8 workers with `--dist worksteal`, its scratch
(`--basetemp`) a fresh directory on the memory filesystem `/dev/shm`, removed after the run; `--workers` and
`--scratch disk` change either.

**A test that reads the repository says so, or it fails.** A test that reads a file of the repository outside `src/`
and `tests/` (a document, `editors/`, `action.yml`, the repository's history), or runs git or `tessr` in it, carries
`@pytest.mark.reads_repository`, on the test itself. One that reads only `tools/` and `ci/` carries
`@pytest.mark.runs_scripts`: a better sentence in a document cannot turn it red. A test reads this repository's
documents only where the promise is about the document users receive, or is a rule on our own files; it proves what
a command does on a small repository of its own. The audit in `tests/support/reads.py`,
loaded by `tests/conftest.py`, fails at its teardown any test that does so unmarked, and names what it read: a
file opened or a directory listed in the test process, a process started in the repository, or one whose arguments
name such a file (`git clone <the repository>`, `bash ci/action.sh`). It charges a test with what its wider fixtures
read when they were built (a module's clone of the repository) and with what its module imports of the repository
(a scorer of `tools/measure/`). A process the test starts elsewhere reads unseen, which is why its arguments are
read. So the selection of a documents-only landing cannot go stale silently: a new test that reads a document fails
until it is marked.

**The slow criteria run where they can change.** Four tests are marked `slow`, each because what it reports reads
time or the CPUs, which the load of other tests would skew: the single-client latency, whose figure is its point; the
fairness between two clones, whose verdict compares their mints over a fixed real time; AC-250's check during a cold
full build, on an engine held to a few CPUs; and AC-323's warm graph against a warm check, a ratio of two times. So
they run serially, never under pytest-xdist, after the parallel half. A test that only takes long runs in the parallel
half, split where it can be: AC-43's round trip, pure computation, as one test per table template and slug policy;
AC-8 and AC-9, which assert no time and keep under two cores busy; and AC-244's two-minute flood, which waits on the
clock with 1 s of CPU (measured 2026-11-20). A change whose selection holds the tests of a mark runs the slow ones
so marked (`runs_scripts`: AC-250's and the validation of three drafts, which build their corpus with a script of
`tools/measure/`);
every slow test runs when the change names a path that can change their outcome:

- anything under `src/`, because the criteria start the CLI and the engine, which load the whole package;
- `tests/support/` and `tests/fixtures/`, their harness and its fixtures;
- every `conftest.py` and `__init__.py` under `tests/`, because pytest loads each conftest on a test's path and an
  `__init__.py` changes how its directory's modules are imported;
- every file other than a `test_` file in a directory holding a slow-marked file, because pytest puts that directory
  first on `sys.path`, so a module there shadows what the criteria import, the standard library's included;
- `pyproject.toml`, and at the repository's root `pytest.ini`, `tox.ini`, `setup.cfg` and `conftest.py`, pytest's
  configuration (a `pytest.ini` replaces pyproject's whole table) and its root conftest; and
  `.github/test-requirements.txt`, the tools' pins;
- any file under `tests/` that holds a `slow` mark before or after the change.

`.github/workflows/tests.yml` runs every test, both halves, on every pull request, every push to the Default branch,
every dispatch by default and every night at 03:23 UTC, as `tools/suite.py --full` runs them. There the slow half is
divided over four runners, `slow-1` to `slow-4`, by the seconds of `SLOWEST` (`tests/support/order.py`), each test still
alone on its machine. A new slow test joins with no list to edit: it counts as the mean of the others. The parallel half
is cut in twenty parts, `1` to `20`. Any part that reaches 40 min fails the test that runs on each of its workers, by
its name, with the seconds it took (`--limit`, `tests/support/limit.py`), before the job's limit of 50 min cancels it
without a word. Do what its `next:` line says: split a test that fills the part alone, or raise `SHARDS` or
`SLOW_SHARDS` and name one more part in the matrix.

**The full suite runs every 20 commits or 4 hours, and a red one stops the landings.** The full run is both halves
over every test, its scratch on disk, the filesystem users have. `tools/suite.py` records its verdict, by the commit
it ran on, in `tessera-full-suite.json` in the clone's git directory, which every worktree of the clone shares. A
`--base` run is that full run, instead of a selection, when it is due:

- no full run is recorded on the main the change lands on or on the 19 commits before it (a landing carries one
  commit or more, so this is 20 landings at most); a run on a commit that never reached main, a builder's or a
  stopped landing's, is in no main's history and counts for nothing;
- the nearest recorded run in that history was red: every landing then runs the full suite, so none lands until one
  is green;
- the main it lands on has a commit time 4 hours or more past that run's commit. The period is read on commit times,
  never on a clock: a main that has not moved has nothing new to judge.

So the periodic run lives in the landing itself, with no scheduler to keep alive: the landing that finds it due runs
it, on the commit about to become main. `python3 tools/suite.py --full` runs and records one by hand, on the
commit checked out; `--decide` with either form prints what would run and runs nothing. It is not a hosted
workflow: while the repository is private, hosted minutes are scarce, and a hosted run could not stop a landing
on the desk.

**How long the suite takes.** Measured on 2026-11-19 (4 448 tests, 10 of them `slow`), on the
8-core desk the landings run on, Python 3.12.3, pytest 9.1.1, pytest-xdist 3.8.0, each run under the suite lock and a
10 GB memory cap, one at a time, the load average at its start between 1.2 and 4.0. Times are pytest's own, and in
brackets the script's whole run:

| Run | Its runs |
|---|---|
| A documents-only landing: the 386 tests then marked `reads_repository` in parallel, then the one slow test so marked | 90.7 s, 88.3 s, 88.9 s; then 19.4 s, 19.5 s, 20.1 s (111 s, 109 s, 111 s) |
| A landing under `src/`: the parallel half, 8 workers, `worksteal`, scratch in `/dev/shm` | 543.3 s, 484.6 s, 478.4 s (with the slow half: 975 s, 908 s, 904 s) |
| The full run: the parallel half on disk, 8 workers, `worksteal`; then the slow half | 543.8 s; then 446.3 s |
| The parallel half as landings ran it before: 4 workers, xdist's default `load`, on disk | 933.3 s |

Two identical runs on this desk have differed by 92 s, so a single figure carries that much doubt.

**On Linux, the commands a test runs are forked.** Starting Python and importing `tessr` each time took 18 % of
the tests' processor time. So each process that runs tests keeps eight others that have imported it, four for the commands of
`World.tessr` and four for the engines they start, and forks them (`tests/support/forks.py`). A start that the test
changes is real, without asking: another `PYTHONPATH`, a `sitecustomize` of its own, a variable that Python reads, a
limit, an ignored signal, a niceness, a module in the folder. So is every process a test starts itself with `subprocess`, every
`tessr` a git hook runs, every process of a test marked `slow`, and all of them on Windows and macOS. Mark a test
`real_start` when its verdict reads the time or the memory of a start that `World.tessr` makes.

When a test fails here and you doubt the fork, run it again with `TESSERA_TESTS_REAL_STARTS=1`: a test that then passes
has found a defect of the harness. A forked process differs from a started one in six things:

- `/proc/<pid>/environ` shows the environment of the process that forked it. A test that looks there for a secret finds
  none, leaked or not: mark it `real_start`.
- The process that forked it is its parent, and takes its status as soon as it ends. A started engine that ends stays a
  zombie until the command that started it waits for it or ends.
- Its modules were imported earlier, so none may read the environment, the folder or the clock as it is imported
  (`tests/harness/test_forks.py` refuses one).
- Its hash seed is that of the process that forked it, since Python cannot change one after it starts. Commands take the
  four in turn, and so do engines, for the whole run of a worker: an order that follows a set's can show in a test of
  two commands, and a run meets four orders where real starts meet as many as there are commands.
- A slower import costs it nothing.
- If a process that forks is killed, the commands that follow in that worker and ask it fail too, and the error names it.

**A missing tool skips on a desk and fails in CI.** A test that needs a tool a developer may not have (`claude`, the
`pre-commit` framework) skips, naming the tool, so a developer without it still runs the suite. The workflow sets
`TESSERA_TESTS_REQUIRE` to the tools it installs (`claude pre-commit`), and there the same test fails instead: a tool
the job lost never turns its tests into green skips. A name in that variable that no test requires fails as well.
Only the workflow sets it; a developer who wants the CI rule on a desk sets it by hand.

**A run tests the commit it runs on.** A test that needs this repository as a clone (the dogfood tests,
the record cache's, the extension's install and preview) clones the checkout's `HEAD` and makes it the clone's
Default branch, local and remote-tracking, so `--tree default` reads it too; the registries' ledgers are fetched into
the clone's `refs/tessera/fetched/*` and never into its allocator refs. Where the local `main` points never matters:
a run on a branch, or on a merge commit before `main` moves to it, judges that commit. Only committed bytes are
cloned, so a change those tests read is judged once it is committed.

**The Change Date is no date.** The `Change Date:` line of the root `LICENSE`, and of its two copies below
`editors/`, reads four years from the date each version is first publicly distributed, so a release writes nothing
in the licence; AC-239 keeps the three copies byte-identical.
