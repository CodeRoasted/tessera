# ADR-22 — The Prompt hint: declared addresses a prompt names, pointers never answers

## 1. Context

An agent picks a skill by reading a short listing, a name and one line each, that is always in its context, and
loads the skill only when it invokes it. Tessera's brief has no such listing: it is pull-only, so an agent must
already know the Address or the Lexicon term to ask for. When it does not, it guesses: in 17 agent sessions
recorded on 2026-10-26, 11 of the 15 refused calls were `E-BRIEF-TERM`, a term the Lexicon does not hold (ADR-10.3). A
listing of every Entry is not the answer, because its size grows with the repository (RUL-142). The user's prompt
is the one text that already names what the session is about, and it is in hand before the agent's first call.

The cost is paid on every prompt, so the call must be cheap. On 2026-10-29, on a desk with a load average of 13
on 8 cores (two build lanes running), whole CLI processes against this repository measured: interpreter and
import alone 74 to 155 ms; a warm engine's `resolve` 356 to 425 ms and `kinds` 196 to 267 ms; a refused
`brief ledgr`, the "did you mean" path, 840 to 1 398 ms warm and 1 954 to 2 215 ms when the engine had to start.
On 2026-10-26 the door's `brief` measured 34.3 ms median under the protocol of `2025-06-18` and 44.4 ms under that of
`2026-07-28`, with the engine running and no process start. These figures
are indicative only, taken under load; the budget below is judged by its own measurement.

## 2. Decision

- **`tessr system hint`, a thin door** (ADR-3): it sends the prompt's text to one engine read, `POST /v1/hint`, and
  prints the answer. The Claude Code plugin (UG-6.2) declares it as a `UserPromptSubmit` hook, `tessr system hint
  --hook claude-code`, reading the hook's JSON on standard input. It is built now, with no gate (RUL-142).
- **The same read, as a tool** (RUL-157; built on 2026-12-14): the MCP door's `hint` tool sends `POST /v1/hint` and
  returns its JSON answer as the door returns every answer (ADR-12.2), for a client that runs no hook. The answer is
  the one this section defines, a function of the same inputs; the tool has no deadline, since an agent called it and
  waits for it, and it prints no notice, since the agent reads the items itself.
- **A read and nothing else.** The door sends `X-Tessera-Door: hint`, and the engine refuses that door every
  side-effecting endpoint with `E-HINT-READONLY` before it is queued. *Amended* on 2026-12-13:
  the door calls two read rows, `POST /v1/hint` and `POST /v1/session`, the second of which queues the session's fetch
  of a clone that never fetched its ledgers, a write of the clone's view of the remote alone (section 2.5). The
  prompt's text is not written anywhere:
  not to the engine log, the Derived index or any ref.
- **The input is the whole message.** Claude Code gives the hook all of it: on 2026-12-22 a message of 325 011
  characters reached a hook whole (Claude Code 2.1.355). An answer never stands for a message's first part alone. A
  message the engine cannot answer whole by the deadline gets the line that says so (section 2.4). Text that is not
  UTF-8 gives no note. Who wrote the message decides what its hint may say (section 2.6).
- **The tokenisation is the suggestions' own** (ADR-10.2): a text's tokens are the hyphen-separated parts of its
  slug under the project's slug policy, made by the pinned slug and case-folding functions, so `Engine per
  clone`, `engine-per-clone` and `ENGINE PER CLONE` are one token sequence on every Python release.
- **Four classes of match, in this order**, none of them a guess:
  1. **address**: every token of the Citation grammar for a declared prefix in the raw text, markdown code
     included; a bound node is an item; a retired one is an item carrying its successor when one is recorded
     (ADR-5.2); one that does not resolve goes to class 4. A bare id whose prefix no Registry here declares, and a
     declared Scope does, is read there (section 2.7);
  2. **name**: an Entry of the Global registry one of whose names or aliases has tokens that occur,
     contiguous and in order, in the prompt's tokens (ADR-23). The prompt is read from the left, and at each position the longest declared name that matches there
     is taken, so no match overlaps another (ADR-23.2.3, N7). No name matches where the code point just before
     or just after it is `/` or `\`, or where it is followed by `.` and a word character (ADR-23.2.3, N4). An
     Entry's item spans its first match that stands. Case-folding stays (ADR-23.2.1). A token of a name also matches
     its plural (section 2.2);
  3. **title**: an Entry's title (a document's root title or a row's title) of at least 2 tokens, whose slug no
     other bound Entry shares, when the prompt holds a contiguous run of at least max(2, ⌈n/2⌉) of its n tokens,
     contiguous in the title too, that also holds every token of the title's anchor and, when it leaves a token of the
     title out, two words that are not common (ADR-22.2.1); and the title of a
     bound Entry's section, of at least 3 tokens, two of them not common, whose set of tokens no other title of a bound
     Entry or of its sections has, when 2n consecutive tokens of the prompt hold every one of its n tokens, each as
     written or plural (section 2.2), in any order. The item spans the shortest such stretch, the earliest of equals.
     A retired Entry's titles, its sections' included, neither match nor keep a title from matching. The
     item names the section and carries its
     Entry in `entry` (ADR-12.2), its `why` `section title "<title>"`. In the class, an item whose title the prompt
     holds whole comes before one matched by a run that leaves a token of its title out. The title table indexes
     each section's title by its token of least use, so a prompt reads only the titles whose rarest token it holds;
  4. **near**: "did you mean" (ADR-10.2), its candidate function unchanged, applied to each address-shaped
     span of the prompt (`<prefix>-<n>[.<sections>]`, any case, quoted or not) that does not resolve. A span of at
     most 64 bytes between backticks or double quotes that matched nothing above is offered a name only when it
     misspells one (section 2.3), and "did you mean" no longer reads it. Of the prompt's other
     words it reads only those its repository never writes, one edit from a declared name, after the spans above
     (section 2.2): a word at distance 1 from a name that the repository writes is another word.

  A spelling a declaration lists as an alias is matched in class 2; any other variant reaches the hint through
  class 4 only. The
  four classes are all: the catalogue lines once planned as a fifth were retired with the knowledge cache.
- **The project's own Entry is never an item unless its Address is written** (decided and built on 2026-12-11). A
  Global entry one of whose names or aliases has the slug of `project.name`, under the project's slug policy, is the
  project's own Entry: it is no item of the name, title or near classes, nor a candidate of the near class, and an
  address-shaped span that names it is still an item of class 1. The Entry is left out whole, by every name it
  declares, since each of them names the project. A longer name that holds the project's name, such as `Tessera
  engine`, is another Entry and still matches. **Why:** in this repository the name Tessera matched nearly every
  prompt. In a measurement on 2026-12-11 of agent sessions with the plugin, 5 of the 6 sessions on control questions
  whose only item was Tessera briefed it, and no answer used that brief. **Why this rule and not a general one:** a
  citer count would drop the useful items first (`Ledger` and `Address` have more citers than `Tessera`, and ADR-22.2.1
  records that dense citers give no specific signal); a document frequency needs a threshold tuned between `Ledger`
  and `Tessera`; a declared exclusion list is a per-name setting, which section 5 defers until a second case. The
  configuration already declares the project's name. **What breaks if this is wrong:** a prompt about the product
  itself ("What is Tessera?") loses its pointer to the product's definition, and the agent finds the README by
  search; a project named like a term of its own lexicon (a project called `ledger`) loses that term's hint.
- **What it cannot resolve, it names, when the prefix is declared here** (RUL-167.3). An address-shaped span the four
  classes leave with no item is never dropped when a Registry here declares its prefix. A span whose "did you mean"
  offers no candidate, and a padded span, `DN-003`, whose unpadded reading resolves (that reading is then its near
  item, `did you mean, for "DN-003"`), are read as `brief` would read them, and every span still without an item is
  named on one line of the note, after the items, in prompt order, each with what it is. A span in a former prefix
  (ADR-1.2), `DN-2` once `dn`'s prefix is `NOTE`, is read the same way, through its one rewrite: `NOTE-2` is its near
  item, `did you mean, for "DN-2"`, when `NOTE-2` resolves, and otherwise the span is named with what its rewrite is,
  `DN-1 (reads as NOTE-1, removed by b0e0ed8d6882)`, as a padded span is; a former prefix counts as declared. A prompt
  is no tree, so the reason the other readers read no former-prefix token (ADR-7, section 4), that no tree `check`
  passes holds one, does not reach it, and a person writes the prefix they remember:

  ```
  - not resolved here: DN-1 (removed by b0e0ed8d6882), ADR-77 (never granted in adr, counter 41), ADR-5 (released)
  ```

  A number above the clone's Ledger view reads `(above this clone's ledger view at counter 41)` in place of `never
  granted`, as `check` says it, since it may have been granted since the last fetch. The line is outside the 5-item
  bound and inside the 1 024-byte bound: it is cut at the last span that fits, ending
  ` (+<k> more)`, and the items before it give way to it as the near-miss groups do in the notice. The notice adds
  `; not resolved: <span>, …` after its near-miss groups, never cut. `--json` lists each as an item of class
  `unresolved`, its `why` the words above. **What breaks if this is wrong:** an agent that asks about a removed `DN-18`
  or an unknown `ADR-77` takes silence for "nothing to read" and answers from memory.
- **A prefix nobody here declares is another tool's, and the hint is silent about it.** A folder of a path
  (`/tmp/claude-1000/`), a standard (`UTF-8`), a model, a pull request and another tracker's id share one property with
  every token that is no Address: no Registry here declares its prefix. Such a span that gets no item, from the near
  class or from a declared Scope (section 2.7), is named nowhere, `--json` included. Over an imported Knowledge base,
  where a withheld Registry must not be told apart from one never declared, ADR-30.2.6 decides. **Why:** on 1 134
  recorded hints on background notices, 870 named the scratch folder's `claude-1000` as unresolved, and 399 said nothing
  else (2026-12-22). **Not chosen:** leaving out spans inside a path, which keeps `UTF-8` and drops
  `docs/adr/ADR-022-…`, a path that names an Entry; a list of known prefixes, which is never complete. **What breaks if
  this is wrong:** an id in a prefix the repository never declared, `CR-5`, gets no word, and an agent may answer about
  it from memory. `tessr brief CR-5` still refuses it and names the declared prefixes.
- **One item per Address**, its first class. Within a class: addresses in prompt order; names longer name first,
  then by first position; titles held whole first, then longer run first, then by first position; near items in
  "did you mean"'s order.
  Ties by Address in UTF-8 byte order.
- **Bounds**: at most 5 items, and at most 1 024 bytes of UTF-8 for the agent's note, header included. Items are
  added in order while the note fits; a title over 96 bytes is cut at a code-point boundary and ends with `…`; an
  item that does not fit is left out, and the note's last line is `(+<k> not shown)`. **No match, no output**:
  nothing on standard output, no "no match" line, no user notice.
- **Two texts, one for each reader.** For Claude Code the door prints one JSON object. Its `systemMessage` is the
  one-line notice the user sees (RUL-152):
  - **The matches** read `tessr: <N> relevant: <item>; <item>… (+<k> more)`, the items shown in the note's order.
    `<N>` counts every item of the address, name and title classes in the note, shown or not. `<k>` counts those
    the notice leaves out, and ` (+<k> more)` stands only when `<k>` is at least 1. A notice that shows no match
    reads `tessr: <N> relevant`.
  - **The near misses** stand apart as `did you mean <address>, … (for "<span>")`, one group per span in the
    note's order. Two groups or more share one `did you mean`, joined by `, `. They come alone, or after the
    matches, their count included, and `; `, so a near miss never reads as a match. A group is never cut and
    never left out.
  - **An item** is its Address, a space and its label in double quotes. A name item's label is the prompt's words
    that matched it, as written, each run of whitespace one space. An address or title item's label is the
    Entry's title. A label is cut at 32 bytes of UTF-8 at a code-point boundary and ends with `…`. An item with no
    label to give, the Address of a retired Global entry, is never shown.
  - **Items go by need, within 96 bytes.** Items are tried by class, the name class first, then the title class,
    then the address class, each in the note's order. An item is shown only when the notice, counted whole with its
    ` (+<k> more)`, holds at most 96 bytes of UTF-8 with it. Otherwise it leaves the notice, and the next one is
    tried. The near-miss groups are counted before any item, and the items fit in the room they leave.

  ```
  tessr: 2 relevant: UG-5.1 "The LSP door and editors"; TERM-66 "tasks"
  tessr: 1 relevant: TERM-35 "ledger"; did you mean ADR-20, ADR-10, ADR-5 (for "ADR-50")
  tessr: 5 relevant: TERM-60 "acceptance criteria"; TERM-67 "user guide" (+3 more)
  ```

  A name is invisible to the user until the notice shows the word that fired it, so names are tried first. An
  Address the user typed is tried last: the user knows what it was meant to lead to, and its title only confirms
  that it does. A bare Address is a pointer the user cannot read without a lookup, so an item is shown with its
  label or not at all. `<N>` and ` (+<k> more)` keep every match of the note in the user's sight as a count:
  nothing reaches the agent that the user cannot see is there, and the note holds what the notice leaves out. The
  count is measured with the notice, so its matches never take it past 96 bytes. Only the near-miss groups can, and
  they are kept whole because a near miss is the one item that tells the user to correct what was typed. The
  notice is a function of the items alone, never of a terminal's width, which a hook cannot know. Every label is a
  title the note holds, cut shorter, or a span the note's parenthesis quotes, and the note's fixed header is longer
  than the notice's own words, so the notice is never longer than the note.

  Its `hookSpecificOutput` holds `hookEventName` `UserPromptSubmit` and `additionalContext`, the note the agent
  reads:

  ```
  tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or name> shows where each is written; read those lines before you answer.
  - TERM-35 "Ledger" (name "ledger")
  - ADR-3 "One engine per clone, thin doors" (title words "engine per clone, thin doors")
  - ADR-4 "Old title" (retired; superseded by ADR-9 "New title")
  - ADR-2 "One ledger per registry" (did you mean, for "ADR-22")
  ```

  Each item is an Address, its title in double quotes, and in parentheses why it matched, quoting the prompt's
  span, never the node's text. The header is fixed text: it names the note as pointers, the command that shows where
  each is written, and the read the answer comes from. *Amended* on 2026-12-11 (built that day): it said "read one
  with tessr brief <address or name> before relying on it", which an agent given a declared name's row took as leave
  to answer from the brief; it now says that the brief shows where each is written and that the answer comes from
  those lines (ADR-10.2, the short brief of a row). The header's text is fixed by AC-548, which ADR-12 lists, since
  the same amendment rewords the MCP door and the skill. **What breaks if this is wrong:** if the new header makes the agent
  search before it briefs, the first move the hint exists for is lost; the header keeps `tessr brief` as its one
  command and the pointers first. It is 29 bytes longer, inside the note's 1 024 bytes.
- **It never blocks a prompt.** The door exits 0 in every case and writes nothing to standard error. It gives
  up at a deadline of 1 000 ms counted from its process's creation. When no engine runs it requests a start (ADR-3)
  and waits for it no later than that deadline. At a Tessera clone, a prompt that gets no hint gets one line saying
  why (section 2.4). The plugin's hook declares `timeout` 3 (seconds) as a backstop, never `onFailure: "block"`, and
  the door never prints a `decision`.
  - **What the user waits for is the hook process, spawn to exit.** On a loaded Windows machine, starting the
    interpreter alone can take most of a second. A deadline counted from the door's first line would end past the
    client's `timeout`, and the client would kill the hook: the one way a prompt gets no line at all. So the
    deadline counts from the process's creation time as the system reports it (`GetProcessTimes` on Windows,
    `/proc/self/stat` and the boot time on Linux, `sysctl` on macOS), and from the door's first line only where the
    system reports none.
  - **A door that starts past its deadline says so at once.** It reads stdin, runs one `git rev-parse`, requests an
    engine start without waiting for it when none runs, sends the engine no request, prints the line below, `slow
    start`, and exits. The next prompt then meets an engine that is starting or running. The one `git rev-parse`
    answers both the working tree and its git directory, and every prompt's door reads the two from that one
    process; in a folder whose clone lies below it, the clone's git directory takes a second.
  - **What bounds that path is its work, never a number of milliseconds.** After its first line, the path costs
    two process starts and the interpreter's exit, and on a loaded machine no constant bounds them: on an idle Linux
    desk it took 10 to 24 ms, on loaded hosted runners 110 and 157 ms on Windows and 116 ms on macOS, with a second
    git process then still on the path. The criterion holds the path to what it runs, and the whole hook, from its
    process's creation, to the client's `timeout`. **Not chosen: a bound of 100 ms, or one fitted above the
    samples.** A bound below what a loaded runner takes fails the suite on load and not on a defect; a bound fitted
    to three samples passes the next slower runner by luck or fails it for nothing.
  - **The backstop is 3 s.** A loaded hosted Windows runner took up to 2.4 s to start a program. With 3 s, the
    backstop fires only when the interpreter itself nearly fills it. **What it costs:** on such a machine a prompt may
    wait up to 3 s before the client gives up. In return it gets a line instead of nothing.
  - **Every absent answer names where to ask.** Each note line of the table in section 2.4 ends with `Ask the MCP
    door's hint tool for it, which has no deadline.` The agent then has a next step: the door's `hint` gives this
    prompt's answer once the engine runs, as section 2.4 says of a partial answer. The notice the user sees has no
    such ending.
  - **A cold engine after its idle exit** is the case `starting`. On Linux the wait within the deadline turns it into
    an answer. On a loaded Windows machine it may not: the prompt gets the `starting` line, the agent gets the door's
    `hint` as its next step, and the next prompt meets a running engine. No silence is left. Keeping the engine
    running longer is not chosen: it would hold a process and its memory for every idle clone to save one prompt's
    line.
- **Session start.** The plugin also declares a `SessionStart` hook, `tessr system hint --hook claude-code --session`,
  which requests an engine start without waiting and prints nothing, so a session's first prompt meets a warm
  engine. *Amended* on 2026-12-13: it waits for the start within its deadline and asks for the
  session's fetch, which it reports when one is queued (section 2.5).
- **A session above its clone** (decided on 2026-12-11, built on 2026-12-12). Started in a folder that is no Tessera clone, the
  door reads the one Tessera clone 1 or 2 levels below it, its note's header naming that clone, and prints nothing
  where there are several, as it prints nothing today at such a folder (ADR-37.2.3, ADR-37.2.4). At such a folder
  the session start warms that clone's engine and prints, once, a note and a notice saying what lies below the
  folder: the clone it reads, the clones it does not choose between, or a folder too wide to search
  (ADR-37.2.5). The latency budget below is measured at such a folder too.
- **Deterministic.** The note and the notice are a function of the prompt's bytes, the pointers already given that the
  door sends with them (section 2.6), the Judged tree (the working
  tree), the Ledger heads, the configuration, the fetched scopes and the tool's build. The deadline is the one clock it
  reads, as the MCP door's rate limit is (ADR-12.2).
- **For humans and tests**, `tessr system hint [--json] (<text> | -)` prints the same note; `--json` the engine's
  response, every item with its Address, title, class, the matched span and the cut.
- **Measured before it is built**: the whole hook process, against a running engine, on an idle desk,
  over this repository's tree and the largest adopted public repository, 20 prompts each, recorded with their
  bytes: the budget is a 95th percentile under 500 ms, half the deadline. With no engine running and the Derived
  index built, the same prompts' 95th percentile is under the deadline, 1 000 ms: that is the first prompt of a
  session after the engine's idle exit, and past the deadline it prints the `starting` line and no item, so a
  slower start turns the hint off where it is read most, with no refusal to show it. A fresh clone's first prompt,
  with no Derived index, is held to the hook's `timeout` alone (AC-205). A miss is met by removing work, never by a
  faster language (RUL-119): the engine keeps the hint's token tables per Judged tree, as it keeps decoded records
  (AC-197).

### 2.1. A title run holds the title's least-used word

*Decided, built and measured on 2026-11-04 (AC-201). The rules below are written as built.*

**The problem.** The title class accepts a run made only of function words. On 2026-11-01, "what is the plan and
the next step" named RUL-38 "check is the gate" on "is the" and UG-1.2 "Minting and the ledger" on "and the", and
"this is the end of a run" named AC-82 "Brief of a commit" on "of a". On 2026-11-04, 5 of the 457 titles in the
title table can be named by a run of English function words alone (AC-82, RUL-38, RUL-44, RUL-53, UG-1.2). Any English prompt holding "and the" names UG-1.2. A list of English function words would end this in English only. The rule
must hold in every language a repository's titles are written in, French at least.

**The rule.**

- **A token's use** is a pair of counts over the Judged tree. The first count is how many resolving
  entries have a document holding the token: a file Entry's file or a row Entry's row, read with ADR-22.2's
  tokens and counted once per document. The second is how many titles in the title table hold it. Pairs order
  by the first count, then by the second.
- **A title's anchor** is the set of its tokens with the least use. That is one token in general, and several
  when they tie on both counts.
- **The title class** (ADR-22.2, class 3) gets one more condition: the run holds every token of the title's
  anchor. Run length, contiguity, the unique slug and the order within the class do not change.
- **The run judged** is the longest run of at least max(2, ⌈n/2⌉) tokens that holds every anchor token, then the
  earliest in the prompt. A longer run that lacks the anchor neither names the Entry nor hides a shorter run that
  holds it, so adding words to a prompt never removes a match the anchor earned. The item's span, its `why` and
  the class's order (held whole first, then longer run first, then the earlier position) all come from the run
  judged.
- **A partial run also holds two words that are not common.** A token is common when more than half of the documents of
  the first count hold it. A run that leaves a token of its title out names the Entry only when at least two distinct
  tokens of the run are not common, so an article beside one word is no match: "the gate" does not name RUL-38 "check
  is the gate". A title held whole is not asked this. The run judged is the longest that meets both conditions. In a
  repository of one document every word is common, so its titles match whole or not at all.
- **A section's title is matched within one stretch of the prompt** (ADR-22.2, class 3). Its n tokens stand within 2n
  consecutive tokens of the prompt, and at least two of them are not common. Read anywhere in a long message, the title
  "What it is not" matches almost any English text, since each of its words is somewhere in it.
- **Explained.** The `--json` item carries `anchor`, a list with one item per anchor token, each
  `{"token", "documents", "titles"}`: the token, the number of resolving entries whose document holds it, and the
  number of titles in the title table that hold it. The items are in the title's token order, a token that occurs
  twice in the title listed once, at its first occurrence. So the reason fits one sentence: *named because the
  prompt holds "minting", the word of this title the repository uses least (in 21 of 461 entries)*. The note
  shown to the agent does not change (AC-202).

**Why.**

- A language's function words are the words it uses in nearly every text. Measured over this repository's 461
  documents: "the" is in 97%, "a" in 90%, "and" in 88%, "is" in 78%. A title's least-used word is the one that
  tells this Entry apart from the others, and that is what a pointer needs. The rule measures how specific a
  word is, not its part of speech. It needs no language data, because the repository's own text shows which
  words are common, whatever language it is written in. So the rule is the same in every language and covers
  each one in the same way.
- **No threshold to tune.** Each title sets its own bar, so no constant is fitted to this corpus, and the rule
  reads the same in a repository of 5 entries or 50 000.
- **Integers only.** The rule is two counts and a set inclusion: no floats and no logarithms. So it gives
  byte-identical output on every platform (AC-204) and can always say why it named an Entry.
- **When the counts cannot tell tokens apart, the rule leans to precision.** In a tiny repository, or in a
  language that appears in one or two documents, tokens tie, and the run must hold all of them, at the limit the
  whole title. The less a repository shows about its words, the more of a title a prompt must hold. Silence costs
  what the pull-only brief costs (ADR-22.3), while a wrong pointer costs trust.
- **Counts from the corpus, not the titles.** Titles alone are too small a sample. With title counts as the
  key, 14 of 457 titles have a function word as their least-used token, for example AC-140 "The first ledger is
  read from the default branch". With corpus counts first, none do.

**Measured.** Throwaway scripts ran over the 457 titles of the tree of 2026-11-04. The corpus was 461 documents, 1.42 MB, with
row files split at their headings to approximate rows. A list of English and French function words served only
as the judge.

| Prompt | Today | Decided |
|---|---|---|
| what is the plan and the next step | RUL-38 "is the", UG-1.2 "and the" | nothing |
| this is the end of a run | AC-82 "of a", RUL-38 "is the" | nothing |
| show me the brief of a commit | AC-82 "a commit", a task's title on "the brief" | AC-82 "brief of a commit" |
| can you read from the default branch | AC-4, AC-140, ADR-1 | AC-140 "read from the default branch" |
| markdown code is not a citation, right? | AC-175 "is not a citation", RUL-44 | RUL-44 |
| close the registry work | the task "Close the registry work" on "registry work" | the same task, on the whole title |
| what is the gate before release | AC-113, RUL-38 "the gate" | AC-113, RUL-38 "the gate" |
| how does the ledger work when minting | UG-1.2 "the ledger" | nothing (the name class still names Ledger) |

- **Function-word-only runs.** Today 5 of 457 titles can be named by one; under the rule, 0.
- **Synthetic French repository** (8 entries, titles and bodies written for the test). "quel est le plan de la
  prochaine étape" names FR-6 "Le plan de la prochaine étape" on "plan de la prochaine etape". "c'est la fin d'un
  run" names FR-7 "La fin d'un run" on "fin d un run". "une entrée par jour" names nothing, while today it names
  FR-5 "Une entrée par numéro" on "une entree par". In so small a corpus, "par" ties with "numero" as the
  least-used word, so the run must hold both.
- **Recall.** Over every title and every run long enough today, 65.9% still qualify. "the ledger" no longer
  names UG-1.2: "ledger" is in 126 of 461 entries, and several titles hold it, so picking UG-1.2 out of them was
  arbitrary. The name class names Ledger for it.

**Measured on recorded messages** on 2026-12-22, over the 844 Entry titles and 4 548 section titles of this repository,
on 1 392 typed messages and 700 messages between agents drawn at random:

| Items | Typed, before | Typed, with the two rules | Agents, before | Agents, with the two rules |
|---|---|---|---|---|
| Section titles | 4 268 | 188 | 33 789 | 902 |
| Entry titles | 361 | 321 | 2 793 | 2 264 |

No Entry title can be named by function words alone under the anchor. The function words came back through the
sections, whose rule asked for no anchor and no distance: a long message holds every word of a hundred short headings
somewhere. Of the 156 headings of the use cases, sent alone, the 148 that are indexed still name themselves.

**Cost.** Per prompt, the rule adds one set inclusion per candidate title to today's lookups. The counts form a
table per Judged tree, summed from each document's token set. A table built at every engine start misses the
budget, so the rules below place its cost elsewhere. That design's step-1 measurement was
the whole hook process, 20 prompts per tree, every second one after an edit, on a Ryzen 7800X3D under WSL2 with
CPython 3.12.3, the table built when the engine started. On this repository (515 documents, 1.64 MB) it met the
budget: median 296 ms, 95th percentile 370 ms, a cold build of 1 154 ms. On a larger corpus it missed: the cold
build tokenised every document, and the first prompts after engine start waited on it, reached the deadline and
printed nothing. The cost grows with the corpus and was paid at every engine start, so every start opened a silent
window. Four rules close it:

- **The token sets are derived-index records** (UG-19.2). A document's token set is computed from its bytes alone,
  so it is a record keyed by what it is computed from: the document's blob id (a row's own `sha256:` digest),
  the slug policy, under the build's directory (ADR-6.2). An engine start re-reads the sets instead of tokenising,
  so the window opens once per corpus, again only when the index is deleted or the build changes.
- **An ASCII fast path tokenises.** A word made only of ASCII characters is cut into runs of `[a-z0-9]` after
  lower-casing, by one compiled pattern over the text. Every other word goes through the pinned functions of
  ADR-22.2. A token never spans ASCII whitespace, so the two paths give the same sets, and a property test over
  ASCII, mixed and non-ASCII text proves the equality.
- **The prompt path never builds the table.** The engine builds it in the background, started by the first prompt that
  finds documents without token sets past the bound below; an engine start builds nothing, since the Derived index is
  filled on demand by the request that needs a record (UG-19.2) and a build at start wrote records no request asked for.
  A prompt may tokenise only the documents whose sets the index lacks, at most 256 KiB of their bytes in all, which is
  the one edit or the few an agent makes between two prompts. A prompt within the bound answers whole, even while a
  background build runs: every document's set is then in hand, from the index or tokenised by the prompt, so its answer
  is the complete one. Past the bound the answer is partial. The build pauses before each document while a hint is
  answered, and parses the titles before it records the token sets, so the prompt that finds the build complete pays for
  neither (measured 2026-11-04).
- **A partial answer is the prefix of the complete one.** *Amended* on 2026-12-13: it is a
  subsequence of the whole answer, and its note says it is partial and why (section 2.4). It holds the address and name
  classes only, neither
  the title class nor the near class. Near is left out because it reads the spans the title class matched. The
  four classes come in the order address, name, title, near, and items are added in that order, so a partial
  answer's items are the first items of the complete answer. It never names what the complete answer would not.
  The note and the notice keep their form (AC-202), with fewer items, and end with section 2.4's `reading` line.
  `--json` carries `"partial": true`, so a test tells a partial answer from a
  complete one. A last complete table is never used for a newer tree: any edit changes the counts, so it can
  change an anchor, and a stale anchor can name what the current tree would not (decided on 2026-11-04).

The complete answer is the function ADR-22.2 names (*Deterministic*). Whether a prompt gets the complete answer or
its prefix depends on the index and the clock, as whether it gets any answer depends on the deadline. Deleting
the index changes answers into their prefix for a time, and never into a different answer.

**The first-ever start of a large repository** tokenises its whole corpus once, in the background, from its first
prompt. Measured on 2026-11-04, on AC-225's reference machine, that window took 3 307 ms on this
repository. During that window a prompt gets addresses and names, and a prompt that names only titles gets nothing.
Every start after it re-reads the records.

**The build starts with a measurement.** Before the anchor condition ships, the cached path is measured: the
whole hook process against a running engine, on an idle desk, on this tree and on a larger adopted repository,
20 prompts each, recorded with their bytes, every second one sent after one document was edited. The budget:

- every prompt is answered within the hint's 1 000 ms deadline: after an edit, during a background build, and
  during the first-ever build;
- the 95th percentile of the prompts after the build is under 500 ms, ADR-22.2's budget;
- an engine start whose index holds the token sets is complete by its first prompt. The time from start to
  complete is recorded, as are the bytes the records add to the index.

A background build in the engine's own process competes with the prompt for the interpreter lock, so the
prompts during a build are measured as their own group. A miss stops the build before the rule ships, and the
design comes back to its owner. It is met by removing work (RUL-119), never by a faster language, and never by
building the table on a prompt's path.

**Coordinate.** The rule depends on the Judged tree's resolving entries, the slug policy and the engine version.
`title_key` already hashes each resolving Entry's blob, so the key keeps its inputs. The rule reads no
configuration and no language data.

**What breaks if it is wrong.**

- A function word that is rarer in the repository than every content word of its title is that title's anchor,
  and a run of it names the title. That needs a function word the repository seldom uses, in a title made only of
  the repository's most common words. It happens to 0 of 457 titles here. This is the rule's residual: the 5-item
  bound caps it, and only declared language data could remove it.
- Built on a prompt's path in a large repository, the table timed the hint out after every engine start,
  silent and unseen: the first build measured this. The cost item above prevents it. If its 256 KiB bound is
  too low, prompts after a large checkout are partial for one background build.

**Alternatives rejected.**

- **A minimum word length** (a run must hold a word of at least 4 or 5 letters). It drops short content words
  ("git", "tag", "ref", "row", "key", "run", "MCP"; in French "vie", "fin") and passes longer function words
  ("with", "from", "into", "that"; in French "dans", "pour", "avec", "entre"). It is a proxy for the cue that
  corpus counts measure directly.
- **Declared stopword lists per language.** They need each repository's language declared, or each Entry's in a
  mixed repository. Taking the union of all lists makes English content words into function words ("car", "son",
  "par", "plus", "pas"). An undeclared language keeps today's flaw, and each catalog is versioned data to
  maintain. On this repository the counts do as well (0 exposed) with no list.
- **One global corpus threshold** (a word in under half the documents counts as content). The constant is tuned:
  at 50%, RUL-44 "not a" and RUL-53 "what a" still fire. In a bilingual repository, the minority language's
  function words fall below any global threshold. The bound of half the documents serves here only beside the anchor,
  where a word it misjudges drops or keeps one partial run.
- **A weighted score** (the run carries at least half the title's IDF weight). It has the better recall, 83.8% of
  runs kept, and 0 exposed. But it uses logarithms and a threshold on a floating-point sum, which can flip in the
  last place across platforms, and its reason ("3.12 of 4.42") explains nothing. When every count is equal, as in
  a tiny repository or a one-document language, it falls back to today's rule, and "par" names FR-5. The
  runner-up.
- **A score fed by the Lexicon and citations** (judged as its own family):
  - A Lexicon term is a word the repository uses everywhere, so it is evidence of a common word, not of a
    specific one: on 2026-11-04, 11 of the 62 tokens of the Lexicon's 46 terms were in at least 25% of documents
    ("registry", "entry", "ledger", "tree", …). If a Lexicon word had counted toward the match, 74 titles could
    have been named there by a run of function words and Lexicon words alone ("the registry"), against 34 under
    the rule.
  - Citation edges were sparse when this was decided, and the motivating case lacked one: on 2026-11-04,
    before a written name cited its Entry (ADR-23), Ledger was cited by a measurement record, UG-8.1
    and UG-1.4, not by UG-1.2, and Entry and the word "engine" by nothing. Since ADR-23 and the house wording
    rewrite, a declared name cites wherever prose writes it, so these edges are dense: on 2026-11-09, `brief` lists
    969 citers of Ledger and 951 of Entry. Dense, they still give no specific signal: a name cited this widely is
    the evidence of a common word the item above describes, not of a specific one.
  - A repository without a Global registry gets none of these signals.
  - The name class already points at the Global entry.
  - Where a score is sound, the rule is its limit: the score is a word's rarity, and the bar is the
    title's own highest score, so it needs no tuned constant.
- **Matching title words anywhere in the prompt.** A pasted log holds every common word, so an Entry's title keeps
  contiguity, and a section's title its stretch.

**Decided on 2026-11-04**: the three choices below, precision first.

1. **Ties.** The run holds every tied anchor token, not any one of them: 65.9% of runs kept, against 69.3%, so
   that a function word that ties in a small or one-document-language corpus names nothing (the "par" case).
2. **The note does not name the anchor word.** Only `--json` carries the anchor and its two counts, and AC-202's
   golden does not change.
3. **The strict rule**, not the weighted runner-up: "the ledger" no longer names UG-1.2.

### 2.2. Plurals and misspellings of declared names

*Decided and built on 2026-12-11 (AC-550, AC-551).*

**The problem.** A long prompt names an idea in passing, in its plural or misspelt, and the name class matches only
the declared spelling. "how does this work when docs point at each other: do I write markers like in rst, or is the
adress resolved automatically?" names Address, misspelt, and the hint at the build this section amends names nothing
of it. A plural
("entries", "ledgers", "provisional ids") names nothing either.

**The rules.**

- **Plurals, in the name class.** Each token of a declared name or alias also matches the prompt's token written
  with `s` after it; a token of at least 4 code points also with `es` after it; and a token of at least 4 code points
  ending in `y` also with `ies` in place of its `y`. Every token of a name may be so written ("ledger heads",
  "provisional ids", and a French compound whose every word takes the plural). The rest of class 2 is unchanged: the
  longest name in tokens first, from the left (N7), the path rule (N4), and the span quoting the prompt's words, its
  why `name "<span>"`. Plurals need no table, so a partial answer holds them.
- **Misspellings, in the near class, after its spans.** A prompt word is read for a misspelling when it lies outside
  markdown code (a backtick span or a fenced block), in no match of classes 1 to 3 and no span the near class
  already read, has at least 6 code points, and no resolving Entry's document holds it: its use's first count
  (section 2.1) is 0. *Amended* on 2026-12-13: no resolving Entry's document writes it in prose, as **The guard
  reads prose** below reads it. A declared name or alias matches by misspelling when its tokens occur contiguous in
  the prompt, each equal or plural, except exactly one: that word, at Damerau–Levenshtein distance 1 (optimal string
  alignment: one code point inserted, deleted or replaced, or two adjacent ones swapped) from the name's token,
  which has at least 6 code points and the same first code point. Distances are over the code points of the pinned
  slug's tokens, as "did you mean" computes them (ADR-10.2). The item is of class `near`, its span the prompt's
  words, its why `did you mean, for "<span>"`, so the notice shows it as a near miss the user can correct. These
  items come after the class's other items, in prompt order, ties by Address; one item per Address, its first class,
  as everywhere.
- **What every name class leaves out.** The project's own Entry (section 2) is neither matched in its plural nor
  offered for a misspelling.
- **Citations do not change.** A plural or a misspelling is never a Citation (ADR-23.2.7): this section is the
  Prompt hint's alone, a pointer and never an edge.
- **The guard reads prose** (decided and built on 2026-12-13). A word counts as written for the guard only where a
  resolving Entry's document writes it outside markdown code (a backtick span, a fenced or indented block) and outside
  a double-quoted span, from one `"` to the next within one paragraph, across its line breaks. A paragraph is a
  markdown paragraph block, one inside a list item or a block quote included; a heading is one paragraph, and so is a
  table's row; every other line, a line of an HTML block or of front matter among them, is a paragraph of its own. A
  `"` left with no partner in its paragraph quotes nothing, so a stray `"` silences at most one paragraph. A word the
  documents only quote or show as code is mentioned, not used, and guards nothing. The guard reads its own record per
  document, the token set of its prose, keyed as the token set of section 2.1 is. The anchor counts of section 2.1 keep
  reading every word, so no title match changes.
  - **The problem.** The documents that specify the rule quote its example. On 2026-12-13, at public main, the
    acceptance criteria, this record and both chapters of the User guide on the hint write "adress", each time in
    backticks or double quotes, so in Tessera's own repository "adress" names nothing: the prompt this section was
    decided for, "how does tessera work? … or the adress is resolved automatically?", gets an empty hint. With its 30
    mentions rewritten in a scratch copy, the same prompt names Address, `did you mean, for "adress"`. The same effect
    runs the other way: 9 English words the measurement below lists as false items (`penning`, `unsound`, `lodger`, …)
    are guarded in Tessera's repository only because this record quotes them, so the repository where the rule is
    developed hides its own false rate.
  - **Why.** The guard exists because a repository's prose holds its ordinary words. A quoted or code span holds the
    words a document talks about: an example, an identifier, a misspelling, a prompt. Reading them as used words lets
    a document about a word switch the rule off for it, and the repositories that document their vocabulary most
    are the ones that lose most.
  - **Measured** on 2026-12-13 over Tessera's tree at public main, its 125 registry files read whole: 7 151 distinct
    tokens, 6 010 of them written in prose. 680 tokens of at least 6 code points are written only in code or quotes;
    15 of them are one edit from a declared name's token of at least 6 code points with its first code point, and
    lose the guard. They are `adress` (Address), the misspellings `ledgre`, `ledgerx` and `ledgerz` (Ledger), `tesera`
    (the project's own Entry, left out anyway), and 10 English words: `coordinated`, `divest`, `ledges`, `lodger`,
    `penning`, `remover`, `retiree`, `roofed`, `rotted` and `unsound`. 9 of the 10 are written only in this record's
    lists of false items, and `ledges` only in a criterion's fixture.
  - **What breaks if this is wrong.** Those 10 words, typed in a prompt's prose in Tessera's repository, are offered
    a name as a near miss, as they would be in any repository that never writes them: the false rate the rules above
    were measured for, no longer hidden here. In an adopter's repository, a word written only as an identifier in
    backticks (a command, a field) is now unguarded; typed in prose, one edit from a name, it is offered that name. A
    stray `"` pairs with the next one in its paragraph and hides the prose between them from the guard, which only
    loosens the guard for that paragraph's words.
  - **Alternatives rejected.** The documents stop writing the misspelling: every new example switches the rule off
    again for its word, and the criteria must write the prompts they test. Leaving out the documents of the
    registries that specify the hint: a rule that knows which documents describe it holds only in Tessera's
    repository. Excluding code but not quotes: the criteria quote their prompts in double quotes, so "adress" stays
    guarded.

**Why these rules.**

- **A word the repository writes is a word.** The objection that rejected "did you mean" over every word (section 5)
  is that an ordinary word sits at distance 1 from a name, `ledge` from `ledger`. A repository's own documents hold
  its ordinary words: a word they hold is no misspelling, whatever its distance. The guard needs no language data and
  is the count section 2.1 already keeps.
- **The first code point.** Typing errors seldom fall on the first letter. Over the 50 000 most frequent English
  words absent from this repository's 809 documents, with words and names of at least 5 code points, distance 1
  would offer one of the lexicon's 39 single-word names for 57 words, a frequency mass of 213 per million words of
  English (`pound` and `wound` for Bound, `lending` for Pending); with the first code point, 23 words, 2 of them
  inflections of their name (`horizons`, `coordinated`), the other 21 a mass of 37 per million.
- **6 code points, on the word and on the name's token.** A word of 5 code points has many English neighbours at
  distance 1, and a repository that never writes them does not guard them, so the false rate is set by the names
  first and by the corpus only after. Measured on 2026-12-11 over the same English list, on three public
  repositories, each with its proposals adopted as one Registry and a lexicon of 20 to 30 of its own terms, in false
  near items per million words of English (200 is one false item in 50 prompts of 100 words):

  | Repository | Registry documents | At 5 code points | At 6 code points |
  |---|---|---|---|
  | reactjs/rfcs | 19 | 280 | 34 |
  | celestiaorg/CIPs | 54 | 183 | 0 |
  | golang/proposal | 122 | 21 | 13 |

  At 5, one name of 5 code points sets each rate: `Store` gives 15 of reactjs/rfcs' 18 false words (`score`,
  `stone`, `storm`), `Share` all 15 of celestiaorg/CIPs' (`shame`, `sharp`, `shake`). At 6 the words left are
  `contest` for `Context`, and `genetics`, `chanel`, `linger`, `subtext` and `chancel` for golang/proposal's names.
  The word's bound is the token's because the dense neighbourhood is the 5-code-point words on either side: a name
  of 6 code points stands one deletion from a common word of 5 (`liner` for `Linker`, `serve` for `Server`).
- **Plurals by three forms, not by a stemmer.** The three forms cover the plural of English and French nouns, which is
  what a name is. Measured over the same English list, the forms match 17 words, every one the plural of its name but
  `rags` for RAG. A suffix rule without a list (any 1 to 3 code points after the name) matches 49, among them
  `boundary` for Bound, `horizontal` for Horizon, `anchorage` for Anchor and `stampede` for Stamp. A stemmer (Snowball)
  would be the package's first dependency and a model of each language, declared per repository; and it does not join
  `cite` to `citation` either (`cite` and `citat`).

**Measured** on 2026-12-11 with a throwaway instrument in the engine's process, over this repository's tree at
`7c7e01d` with its agent install removed, the plurals and misspellings added to the build of that commit, and the
project's own Entry left out (section 2):

| Prompts | Items gained by plurals and misspellings |
|---|---|
| 14 benchmark questions, one or two lines each | none |
| "how does this work when docs point at each other: do I write markers like in rst, or is the adress resolved automatically?" | Address, `did you mean, for "adress"` |
| "Can two branches mint entries at once, and what do the ledgers say about provisional ids?" | Provisional id, Entry and Ledger, each by its plural |
| 68 paragraphs of at least 200 bytes, 5 766 words, of this repository's README, CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, LICENSE-FAQ and llms.txt, files no Registry holds | 0 misspellings; 23 plurals, each naming the Entry its word means (2 of them verbs: "it drafts", "the change lands") |

The table was measured with words and names of at least 5 code points, and holds at 6: `adress` has 6 and Address 7,
and a higher bound only removes items.

The word "cite" names no Entry: it is neither a plural nor a misspelling of Citation, and no rule here derives a noun
from a verb. A declared alias is the one way it can (ADR-23), and an alias makes every "cite" of the prose a Citation
for good: that is a choice about the lexicon, not about the hint.

**What breaks if this is wrong.**

- **A correct word the repository never writes, one edit from a name**, is offered as a near miss: `contest` for
  `Context`. The user sees it in the notice as "did you mean", and the agent may brief it, one call. Near items come
  after every other item, inside the note's bound of 5 items. A repository at its first documents writes fewer words, so more
  correct words pass the guard: with no registry document at all, the lexicons of reactjs/rfcs and golang/proposal
  give 216 and 283 near items per million words at 6 code points, about a third of them a word the name derives
  from (`profile` for `Profiler`, `schedule` for `Scheduler`). Over 20 random draws of each repository's documents,
  the median falls under 200 from 5 documents on reactjs/rfcs and from 10 on golang/proposal, the worst draw from
  10 and from 20.
- **A misspelling of 5 code points names nothing.** `ledgr` for Ledger names nothing, and a name of 5 code points
  (`Store`, `Proxy`, `Arena`) is offered for no misspelling. Quoted, `"ledgr"` is still offered Ledger (section 2.3).
- **The answer depends on every document's words**, as section 2.1's anchors already do: a document that starts to
  write "adress" in its prose removes the item. The title table's key already holds every resolving Entry's blob.
- **A pasted log or code outside markdown code** is prose to the rule, and an identifier one edit from a name, never
  written in the repository, is offered.
- **A plural that is another word**: `rags` for RAG, `landes` (French) for Land. One item, labelled with the word.
- **Latency.** Each prompt word is compared only with the names that share its first code point and whose length is
  within 1 of its own; the hint's budget (AC-205) is measured again before the rules ship.

**Alternatives rejected.**

- **"Did you mean" over every word** (section 5): `ledge` for Ledger. The corpus guard is what makes the class safe.
- **Any 1 to 3 code points after a name**: 49 matches over the English list, 17 of them another word or a proper noun.
- **A stemmer per language**: a dependency, a declared language, and no gain on the derivations measured.
- **Distance 1 without the first code point**: 57 words and 213 per million, above.
- **5 code points**: 280 and 183 false items per million on reactjs/rfcs and celestiaorg/CIPs, one false item in 36
  and in 55 prompts of 100 words, set by `Store` and `Share` alone.
- **A minimum corpus size**, the rule off below a count of registry documents or of distinct words written. Alone it
  does not bound the rate: at 5 code points reactjs/rfcs gives 293 near items per million with all 19 of its
  documents and celestiaorg/CIPs 242 with all 54, so the floor would have to be about 80 documents, the whole of
  both. Beside 6 code points, a floor that bounds the worst draw above, about 20 documents or 5 000 distinct words,
  switches the rule off on reactjs/rfcs (19 documents, 3 326 distinct words), where it gives 34 false items per
  million. And at the floor one more document turns on a class of item that no document's text explains.
- **A misspelling as a match of the name class**: the user would see it as a match; a guess at a typo is a near miss,
  shown as one.

### 2.3. A quoted or code span is offered the name it misspells

*Decided and built on 2026-12-12 (AC-558).*

**The problem.** The near class read each span between backticks or double quotes with "did you mean"'s candidate
function, as `tessr brief` reads a refused term: a name at distance 1 (a span of up to 5 code points) or 2 (a longer
one), a name whose tokens hold the span's or are held by them, and a title equal to it. That function is made to
suggest after a refusal, when the reader asked for a term. A prompt quotes ordinary words all the time, in pasted
reports, logs and dialogue. On a repository that declares `Tasks`, a prompt quoting "thanks" was offered `Tasks (did
you mean, for "thanks")`: two edits, on an ordinary English word.

**The rule.** A span of at most 64 bytes between backticks or double quotes, on one line, that overlaps no match of
classes 1 to 3, is offered a declared name or alias when the span is that name, misspelt: the span's tokens are the
name's tokens, as many and in order, each equal or plural (section 2.2) but exactly one, a word that
- is at Damerau–Levenshtein distance 1 from the name's token (optimal string alignment), over the code points of the
  pinned slug's tokens;
- starts with the token's first code point;
- has at least 5 code points, the token at least 6;
- is written by no resolving Entry's document (the guard of section 2.2).

The item is of class `near`, its span the span as written, its why `did you mean, for "<span>"`. The span's items
come in prompt order with the address-shaped spans' near items, before the prose misspellings; one item per Address,
its first class. The project's own Entry is no candidate (section 2). The rule reads the title table's words, so a
partial answer holds none. An address-shaped span, quoted or not, is still read by "did you mean", unchanged, and a
refused `tessr brief` still suggests with the whole candidate function: only the hint's reading of a span changes.

**Why this rule.** Measured on 2026-12-12 with a throwaway instrument in the engine's process, the build of `65c9676`,
each word of the 50 000 most frequent English words (wordfreq 3.1.1, 48 087 alphabetic) sent alone between double
quotes. The figures are the near items' mass in occurrences per million words of English, every near item counted;
an ordinary quoted word is the case, so nearly all of them are false:

| Repository | Registry documents | Names | Before | This rule | Words this rule still offers a name |
|---|---|---|---|---|---|
| This repository, at `65c9676` | 821 | 88 | 64 083 (720 words) | 5.6 (9 words) | `divest`, `rotted`, `roofed`, `penning`, `unsound`, `leger`, `lodger`; related: `remover`, `retiree` |
| reactjs/rfcs, at `c15bc9d` | 19 | 20 | 4 402 (208 words) | 41.7 (2 words) | `contest` for Context; related: `profiles` |
| celestiaorg/CIPs, at `d929b28` | 56 | 24 | 3 288 (133 words) | 0 | none |
| golang/proposal, at `83ee2aa` | 116 | 30 | 9 519 (315 words) | 13.2 (5 words) | `genetics`, `chanel`, `linger`, `subtext`, `chancel` |

The three public repositories carry section 2.2's lexicons, at the same commits, set up here in local mode with each
Registry's top-level markdown files adopted under names that state no number: celestiaorg/CIPs and golang/proposal
hold 56 and 116 documents here, 54 and 122 in section 2.2's set-up. Before the rule, the items come from every part of the candidate
function: `and` for Land and `found` for Bound (distance 1, short names), `in` for User guide in depth and `state`
for Desired state (a word of a name), `around` for Bound and `change` for Channel (distance 2), `get` for Vet and
`look` for Hook. Part by part, on the same words:

- the corpus guard alone leaves 3 562, 1 809, 915 and 1 623 per million on the four repositories, in that order
  (`energy` for Entry and `station` for Citation at distance 2; `book` for Hook);
- distance 1 alone, as the guard of section 2.2 has it, leaves 57 319, 3 063, 2 707 and 5 889, since a word of a name
  and a short name stay;
- the guard, distance 1 and the first code point, with no length bound, leave 367, 761, 586 and 145 (`ray` for RAG,
  `red` for Ref, `fire` for Fibre, `heat` for Heap);
- with names of 5 code points too, 37, 293, 243 and 21: `Store` and `Share` set the small repositories' rates, as they
  did for prose words (section 2.2);
- with the word bound at 6 as well, as in prose, 5.2, 41.7, 0 and 13.2.

A span's word of 5 code points is safe where a name's token of 5 is not: on the four repositories it adds `leger`
alone, 0.5 per million on this repository's tree. It keeps `"ledgr"`, a deletion from a name of 6, which prose drops.
The quotes are that one code point's evidence; the name's bound stays at 6.

What the rule keeps, measured on the same trees over every quoted variant of each declared name (one code point
deleted, doubled, or two adjacent ones swapped, at every code point but the first; a variant that is a declared name
left out): before, 1 923 of 2 213, 418 of 418, 625 of 627 and 588 of 642 variants were offered their name; with this
rule, 1 502, 326, 486 and 553. A second instrument, written from the rule's text and reading no matcher of the build,
agrees with the build's filtered items on every word of the English list on all four trees.

**What breaks if this is wrong.**

- **A quoted misspelling of a name of under 6 code points names nothing**: `"Stroe"` for Store, `"Tsaks"` for Tasks.
  Nor does a misspelling with another first code point, two edits, or a word the repository writes. The user who
  meant the name sees no "did you mean"; `tessr brief Stroe` still suggests Store, one call. On this repository's
  tree, 421 of the 1 923 one-edit variants offered their name before are offered nothing, about one in five.
- **A word of a name, quoted, names nothing**: `"criteria"` no longer points at Acceptance criteria, nor a quoted
  title at its Entry. A run of a title's words still reaches the title class (section 2.1).
- **A correct word the repository never writes, one edit from a name of 6 code points**, is still offered:
  `"contest"` for Context, 33.9 per million on reactjs/rfcs, the rate prose words already have.
- **If the bound is too loose**, the class goes on offering names for quoted English, and a user who sees one false
  "did you mean" in a few dozen prompts learns to ignore the notice, the near misses included.

**Alternatives rejected.**

- **The prose rule unchanged, a span's word at 6 code points.** 0.5 per million less on this repository's tree, the
  same on the three others, and `"ledgr"` and every other deletion from a name of 6 lost: 92 more of the 2 213
  variants on this repository's tree.
- **Distance 2 kept, for address-shaped spans only.** Address-shaped spans are read by "did you mean" already,
  quoted or not, so this keeps the names' reading as it was but for the distance: 57 319 per million on this
  repository's tree, from short names and from words of names.
- **A span that looks like a name, capitalised or of several words.** `"Thanks"` opening a quoted sentence is
  capitalised and still offered Tasks, and names match in any case (ADR-23.2.1), so a case rule would make a span
  mean another thing than the same words in prose.
- **The candidate function with the corpus guard alone**: 3 562 and 1 809 per million on this repository's tree
  and on reactjs/rfcs, from distance 2 and from short names.
- **A list of ordinary words.** Language data, per language, which section 2.2 already declined.

### 2.4. A hint that is not the whole answer says so

*Decided and built on 2026-12-13 (AC-559).*

**The problem.** A prompt's hint is either the whole answer, the function of section 2's inputs, or less than it,
and today the less is silent: the note keeps its form with fewer items, and no answer prints nothing. An agent
reads a short or empty note as "the repository declares nothing more about what this prompt names", and searches or
answers as if the knowledge were absent. The same tree then gives a different answer depending on where and when it
is asked, which the hint exists to prevent. Measured on 2026-12-13 on fresh clones of Tessera's source repository
from its public remote, an AMD Ryzen 7 7800X3D under WSL2 with 8 CPUs usable, CPython 3.12.3 and git 2.56.1, 5 fresh
clones per case, the first prompt meets three such answers:

- **The ledgers were never fetched.** `git clone` fetches no Ledger, and the Prompt hint never fetches. With no
  Ledger in the view the hint still computes the Global registry's creation on the tree, which reads every
  document's citations. The first request took 5 547 ms (median; 5 110 to 5 573 ms), past the door's 1 000 ms deadline,
  so the hook printed
  nothing; 97% of its samples were in that creation, three quarters of those in the citation table. Prompts sent
  every 1.3 s from the session's start each started the read again: the hook printed nothing for the first 10, and
  the first answer came 13.3 s after the session started. Once answered, every Address of another Registry read
  `above this clone's ledger view at counter 0`, no title matched, and the answer was marked whole. A clone whose
  ledgers were fetched but whose Global registry has no Ledger pays the same read: 5 695 ms on one clone.
- **The title table is not built yet.** With the ledgers fetched, the first request answered in 384 ms (median, the
  command's whole process) with
  the address and name classes only, `"partial": true` in `--json` and nothing in the note; the background build made
  it whole 2 380 ms (median) after the engine's start. Through the hook, prompts 0.3, 0.9 and 1.4 s after the
  session's start got that partial answer, whose note reads as whole; from 1.9 s, the whole one.
- **No engine answered.** The door requests a start and prints nothing, at the deadline or when no engine runs. An
  engine starts in 175 to 179 ms (medians), so the prompt that requested it could have been answered.

**The rule.**

- **Three kinds of answer.** A hint is whole, partial or absent, and only the whole one is silent about itself:
  - *whole*: the answer section 2 defines; its note is unchanged, and a whole answer with no item prints nothing;
  - *partial*: some items of the whole answer, with the reason the rest is missing;
  - *absent*: no answer reached the door; the hook prints one line saying why.
- **A partial answer's items are a subsequence of the whole answer's.** Each is an item of the whole answer at the
  same inputs, with the same fields, in the same order. It never names what the whole answer would not. This
  replaces "the prefix" of section 2.1: the classes left out need no longer be the last ones.
- **Its reasons are a closed catalogue**, each with one fixed line in the note and one fixed part in the notice:

  | Reason | When | Items | Note's last line |
  |---|---|---|---|
  | `unfetched` | the clone shows no fetch of the ledgers: a remote, and no declared Registry's Ledger in the clone | none | `- partial: this clone has never fetched its ledgers, so no address is read here: tessr system fetch` |
  | `reading` | a table computed from every document of the tree is not yet in the Derived index or in memory: the title table (section 2.1), or the Global registry's creation, which reads every document's citations | the classes that need neither | `- partial: tessr is still reading this tree's documents, so matches by name or title may be missing` |

  The notice ends with `partial, ledgers never fetched` or `partial, still reading`, joined to its other parts by
  `; `; a partial answer with no item has a note and a notice too.

  Over an imported Knowledge base the hint is the engine's own, its tables computed from the roots the file shows
  (ADR-30.2.6), so it adds no reason to the catalogue: its answer is whole or partial as over a clone.
- **`--json` says which classes are missing.** `"partial"` stays a boolean. `"partial_reason"` is the catalogue's key,
  null when whole. `"missing"` lists the classes the answer lacks, in class order: `["address", "name", "title",
  "near", "unresolved"]` under `unfetched`; `["title", "near", "unresolved"]` while only the title table is missing;
  `["name", "title", "near", "unresolved"]` while the Global registry's creation is missing, the address class then
  leaving out that Registry's addresses. `[]` when whole.
- **The prompt's path reads no table computed from every document.** The title table already followed this rule.
  The Global registry's creation now follows it too: the engine builds it in the background, in the build that builds
  the title table and before it, and a prompt that finds it missing gets a partial answer. Under `unfetched` the
  hint reads neither: no Address can be told granted in a clone that never fetched its ledgers, so the whole answer
  at that state is not the knowledge the remote holds.
- **The door waits for an engine it starts, within its deadline.** With no engine running, the door requests a start
  and waits for it until the 1 000 ms deadline, then sends the prompt with what remains. Past the deadline, at a
  Tessera clone, the hook prints one note line and one notice instead of nothing, for a message the user typed alone
  (section 2.6). *Amended* on 2026-12-14: over a
  knowledge folder too (ADR-30.2.6), its engine named as the folder's:

  | Case | Note | Notice |
  |---|---|---|
  | no engine served before the deadline | `tessr system hint: no hint for this prompt: tessr's engine for this clone is starting.` | `tessr: no hint, engine starting` |
  | the engine did not answer by the deadline | `tessr system hint: no hint for this prompt: tessr's engine did not answer within 1 000 ms.` | `tessr: no hint, engine too slow` |
  | the engine refused the prompt | `tessr system hint: no hint for this prompt: tessr refused it with <code>.` | `tessr: no hint, <code>` |
  | no request could reach an engine: its start was refused by the OS, no socket could be created, a directory stood in place of its `engine.json`, or the engine that answered did not prove its key | `tessr system hint: no hint for this prompt: tessr's engine for this clone cannot be reached.` | `tessr: no hint, engine unreachable` |
  | over a knowledge folder, no engine served before the deadline | `tessr system hint: no hint for this prompt: tessr's engine for this knowledge folder is starting.` | `tessr: no hint, engine starting` |
  | over a knowledge folder, no request could reach an engine | `tessr system hint: no hint for this prompt: tessr's engine for this knowledge folder cannot be reached.` | `tessr: no hint, engine unreachable` |
  | the door itself reached its first line past the deadline | `tessr system hint: no hint for this prompt: tessr took more than 1 000 ms to start on this machine.` | `tessr: no hint, slow start` |

  The door still exits 0, writes nothing to standard error and never prints a `decision`. It still prints nothing
  for standard input that is not the hook's JSON, a prompt that is not a string, and a folder that is no Tessera
  clone and reads none below it. An engine of another build is asked to stop and a start is requested, as today,
  so its case is "starting".
- **The session start fetches a clone's ledgers when they were never fetched** (proposed here, decided on
  2026-12-13): section 2.5.

**Why.**

- A short note read as whole tells the agent the repository holds nothing more, which is the one wrong thing a
  pointer can say. A note that says it is partial tells the agent the knowledge exists and where to ask: `tessr
  brief` on the command line or the MCP door, which have no deadline.
- The reasons are a catalogue and the lines are fixed, so a partial answer is a function of the same inputs as a
  whole one plus which tables the Derived index holds: two clones in the same state print the same bytes.
- Reading a table built from every document on the prompt's path makes the first prompt's cost grow with the
  repository. Kept off it, the first prompt costs what any prompt costs, whatever the repository's size.
- An absent answer is said for the same reason as a partial one: printing nothing is indistinguishable from a
  prompt that names nothing.

**What breaks if it is wrong.**

- **Noise.** Every prompt while a build runs, and the first after an idle engine stopped, carries one more line in
  the agent's context and one in the user's notice. The window is one background build per tree and build; the wait
  within the deadline turns most "starting" cases into answers.
- **An agent that ignores the line** loses only what it loses today.
- **A subsequence that is not one.** If the address class read without the Global registry's creation gave an item
  the whole answer would not, a partial answer would name what the whole one does not. AC-559 compares
  each partial answer's items with the whole answer's at the same tree.

**Known limits** (decided on 2026-12-13).

- **A Registry whose Ledger is absent in a fetched clone** is read as its projection (ADR-8.2), which reads every
  document's citations, on the prompt's path. It stays there: the state lasts from a Registry's declaration to its
  first `sync`, mostly in the declaring author's own clone; the read is recorded in the Derived index, so it is paid
  once per tree and build; and a prompt it holds past the deadline prints the "did not answer within 1 000 ms" line,
  so the hint is slow there, never silently short. Prompts sent while the first read runs start it again, as the
  Global registry's creation did. Moving it off the prompt's path takes a third `reading` case and a line naming
  missing addresses; it is decided when a measured clone shows the state lasting.
- **A host where no socket can be created** gets the "cannot be reached" line on every prompt at a Tessera clone:
  the hint never works there, and the line says so where silence said nothing.


**Alternatives rejected.**

- **A title table committed to the repository, or shipped with the package.** Committed, it is derived bytes in
  the adopter's tree, stale at the first edit, since any edit can move an anchor (section 2.1), and a conflict at
  every merge. Shipped with the package, it knows no adopter's tree.
- **A cheap cold path that reads the tree directly for titles.** Without every document's token counts a title has
  no anchor, and a run of common words names what the whole answer would not (section 2.1's "and the"). With them,
  it is the corpus read on the prompt's path, which section 2.1 measured and moved off it: on the fresh clones it
  took about 1 s of the background build's work, and it grows with the repository.
- **Fetching the ledgers on the prompt's path.** The lazy fetch's deadline is 5 s, five times the hint's; the
  remote took 1 326 ms (median).
- **Silence, as before.** It is the silent difference this section removes.
- **Waiting for the background build.** The first prompt would wait for a read that grows with the repository.

### 2.5. The session's start fetches a clone's ledgers once, when it never fetched them

*Decided and built on 2026-12-13 (AC-560).*

**The problem.** A clone made by `git clone` holds no Ledger, so the hint answers `unfetched` (section 2.4) and
names no Address until a command fetches. Measured on 2026-12-13 on fresh clones of Tessera's source repository, an AMD
Ryzen 7 7800X3D under WSL2: fetching the ledgers from the public remote took 1 326 ms (median of 5), and a fetched
clone's hint is whole 2 380 ms after its engine starts. A session whose start fetched would answer its first prompts
with addresses and names instead of the `unfetched` line.

**The rule.**

- **When.** The `SessionStart` hook, at a Tessera clone (or the one clone below its folder, ADR-37.2.5), asks the
  engine for the session's fetch. The engine queues it only when the clone shows no fetch of the ledgers: remote mode,
  and no declared Registry's Ledger in the clone (section 2.4's `unfetched`). In Local mode, and in a clone that has
  fetched once, it queues nothing: a success ends the case for that clone for good.
- **How it is asked.** The door waits for an engine it starts within its 1 000 ms deadline, as the prompt's door does
  (section 2.4), then sends `POST /v1/session` and reads the engine's answer, which is given before the fetch runs:
  `{"fetch": "queued", "remote": "<name>"}`, or `{"fetch": null}` when nothing is queued. The deadline counts from the
  process's creation, as the prompt's does.
- **A start the session start requested queues the session's fetch itself.** The engine start that the session
  start requests carries the session's request, and the engine queues the fetch when it is ready, by the rule above,
  whether or not the door is still waiting. An engine already running that does not answer by the deadline queues
  nothing for this session. Without this, a loaded machine's session start would pass its deadline, queue nothing,
  and leave a clone that never fetched unfetched for the whole session. Past its deadline the session start prints
  nothing: it has no question to answer, and the first prompt's hint carries the state, `starting`, or `unfetched`
  with its `tessr system fetch` line, or the queued fetch's partial answer.
- **A read row, opened to the hint's door.** `POST /v1/session` is a read of the endpoint table: its one write is the
  clone's view of the remote's ledgers, which a read may move, as the lazy fetch of a `check` does (ADR-26.2.8), and it
  writes no file of the tree, no index, no Ledger and no branch. So the table's rule that a door calls read rows alone
  stands, and `E-HINT-READONLY` still refuses the hint's door every other row; the MCP door is refused it
  (`E-MCP-READONLY`). It is not the lazy fetch: a read's `"lazy_fetch": true` is still honoured from the command line
  alone. A client sends it again after a lost answer, as any read (ADR-3.3), and a second sending queues no second
  fetch: while the session's fetch is queued or running, the engine answers `queued` with its remote, and once it has
  ended, `null`, as whenever nothing is queued.
- **Where it runs.** On the request's thread, as every read: the engine reads whether the clone shows a fetch of the
  ledgers, whether the fetch is paused, and whether the session's fetch is queued or running; it submits the fetch to
  the serial queue as a job of its own and answers at once, without waiting for that job. Served on the serial queue,
  the answer would wait behind any side effect queued ahead of it and miss the door's deadline.
- **The hook never waits on the fetch.** The fetch runs on the engine's serial queue after the answer, under a
  deadline of 5 s counted from its queuing, as the command line's lazy fetch (ADR-26.2.8): a job that starts with none
  of its 5 s left fetches nothing and counts as a failure. One session's fetch at most is queued or running per
  engine, and a job that starts once the clone shows a fetch of the ledgers, by a command queued ahead of it, fetches
  nothing. A failure, the deadline passed, or a remote that does not answer, starts the lazy fetch's pause, the one
  pause of the engine (ADR-26.2.8): for 60 s neither the session's fetch nor a command's lazy fetch is attempted, since
  both reach the same remote for the same refs, and `tessr system fetch` still fetches and ends it. It changes no
  answer: the next prompt still says `unfetched`, with its line naming `tessr system fetch`. A regressed Ledger
  (`E-ALLOC-REGRESSION`) is written to the engine's log and fetches nothing.
- **What it fetches**: the ledgers, the reset witnesses and the floors, as a mint fetches them, into the clone's view
  of that remote, atomic on the view. Never a branch, a tag, a submodule or the default branch, and never a scope
  (ADR-33): the lazy fetch of the command line also fetches the declared scopes; the session's fetch does not.
- **What the session says.** When the engine answers `queued`, the hook prints a note and a notice:
  - note (`additionalContext`): `tessr: this clone has never fetched its ledgers; tessr is fetching them from its
    remote <name> in the background. Until that ends, the prompt hint names no address and says so.`
  - notice (`systemMessage`): `tessr: fetching this clone's ledgers from <name>`.

  `<name>` is the remote's name, cut at 32 bytes at a code-point boundary and ending with `…`, never its URL. When
  nothing is queued, the session prints what it prints today.
- **Above the clone.** At a folder whose one Tessera clone lies below (ADR-37.2.5), the door sends `POST /v1/session`
  with the clone's path, as every request from that folder (ADR-37.2.3). It is a read row, so the engine admits it, and
  the fetch moves the view of the clone below, as a `check`, `brief`, `resolve` or `status` run from that folder already
  does through its lazy fetch. ADR-37.2.3 is unchanged: the view of a remote's ledgers is no change of the clone its
  user chose. The output is one note and one notice:
  - the note is the folder's (ADR-37.2.5), then one space, then the fetch's note above;
  - the notice is `tessr: reading the Tessera clone <clone>, below this folder; fetching its ledgers from <remote>`,
    the folder's notice and the fetch's, without a second `tessr: `.

  The notice holds at most 96 bytes. Its fixed text holds 80, so `widget` and `origin` give 92, uncut. Past 96, the
  remote's name is cut first, one code point at a time from its end, ending with `…`, down to `…` alone; then the
  clone's name, the same way. Both cut to `…`, the notice holds 86 bytes, so the cut always ends. The folder's note
  never depends on the engine's answer: the door's 1 000 ms deadline counts the search below the folder and the
  engine's answer together, and an engine that has not answered by then leaves the folder's note and notice as
  ADR-37.2.5 prints them, alone.

**The network trust boundary.**

- **Only the clone's own remote.** The configuration's `[allocator] remote` names the remote, and the URL is the one
  the clone's own git configuration records for that name. A commit can choose among the user's remotes and can name
  no URL: a remote name the clone does not have fetches nothing, and nothing is fetched from a URL any committed file
  writes, the scopes' URLs included.
- **Only what the user installed.** The fetch is asked by `tessr system hint --session` alone, the command the plugin's
  `SessionStart` hook runs where the user installed and enabled the plugin, or a user types. The prompt's hook, the MCP
  door and the language server never fetch.
- **Nothing interactive.** The fetch never asks for a credential: git's terminal prompt off, no askpass program, and
  no credential dialog (Git Credential Manager non-interactive). A credential git's configured helpers give silently is
  used; one that needs the user fails the fetch, silently, and the `unfetched` line stays.
- **What leaves the machine** is what `git fetch` of those refs sends to that remote: the remote learns that the clone
  fetched its ledgers. No prompt, path or file of the clone is sent.
- **What it writes** is the clone's view of that remote's ledgers, refs under `refs/tessera/`, as `tessr system fetch`
  writes them. No working tree, index, branch or configuration changes.

**Why.**

- The fetch is the one input the hint lacks on a fresh clone, and the session's start is the one moment before any
  prompt that the user opened on purpose. Fetching there turns the first prompts from `unfetched` into the hint's
  `reading` answer, then the whole one, with nothing on the prompt's path.
- The remote is the one the user cloned from: a fresh clone has just reached it. Fetching only when the clone never
  fetched bounds the reach to once per clone.
- Asked by a request rather than done at the engine's start, it keeps an engine's start free of effects no request
  asked for (AC-31).

**What breaks if it is wrong.**

- **A fetch the user did not type.** Opening a session on a fresh clone reaches the remote once, unannounced but for
  the notice. On a network that forbids it, git fails within 5 s, off every prompt, and the session's fetch pauses 60 s.
- **A credential helper that prompts anyway**, by a mechanism the non-interactive settings do not cover, would show
  a dialog at a session's start. The criterion plants an askpass program and a credential helper that record being
  asked interactively; neither may be.
- **A door's read that reaches the network.** The hint's door, read-only, now asks for a fetch, as a command's read
  does: bounded to a clone that never fetched, to its own remote and to its ledgers' refs, and never on a prompt. A
  resent request whose first sending's fetch has already ended answers `null`, so that session prints no note though
  its fetch ran; the next prompt's hint says what the clone holds.
- **A slow engine start** past the door's 1 000 ms deadline queues no fetch for that session: the `unfetched` line
  still names `tessr system fetch`, and the next session start asks again.
- **A remote that serves no ledger** (a mirror without `refs/tessera/*`) fetches nothing and stays `unfetched`; each
  session start of a fresh engine asks again, once.

**Alternatives rejected.**

- **Fetching at the engine's start.** An engine starts for every door; the fetch would follow from a start rather
  than from a request, and an MCP door or a language server would reach the network.
- **Fetching on the prompt's path**, or from a prompt's request. The prompt's door is a read; a prompt is not the
  moment the user opened.
- **Fetching every session's start.** Once the ledgers are fetched, the command line's lazy fetch keeps them current
  where a number is above the view; a fetch at every session would reach the network for no answer that needs it.
- **Fetching the declared scopes too.** Their URLs are written in committed files, which would let a commit point a
  session's start at any host.

*Amended* (decided and built on 2026-12-15; AC-560): **the MCP door's read asks for the session's fetch, and waits
for it.** A clone made by `git clone` holds no Ledger, and the MCP door runs no lazy fetch (ADR-26.2.8), so its first
`brief` or `resolve` is refused `E-CHECK-LEDGER`, `next: tessr system fetch && tessr brief <id>`. A
hosted agent session clones afresh every time, and a door its plugin starts by `uvx` has no `tessr` on the shell's
`PATH` to run that line, so every such session met the refusal on its first question.
- **When.** A request of the MCP door (`X-Tessera-Door: mcp`) to a read row, in a clone that shows no fetch of the
  ledgers (section 2.4's `unfetched`), first asks for the session's fetch on the engine, as `POST /v1/session` does:
  it queues the fetch where that row would queue it, under the same gates, at most one queued or running per engine,
  none once one has succeeded on this engine, none while the lazy fetch's pause holds. Then the request waits for the
  queued or running fetch to end, at most to that fetch's own 5 s deadline, and is served. In a clone that shows a
  fetch, or in Local mode, it asks and waits for nothing.
- **What it fetches and writes** is the session's fetch, unchanged: the ledgers, the reset witnesses and the floors of
  the clone's own remote by name, non-interactive, into the clone's view of that remote under `refs/tessera/`. No
  tree, index, Ledger, branch or remote is written, so the door stays read-only in ADR-12's sense: every
  side-effecting row, and `POST /v1/session` itself, is still refused `E-MCP-READONLY`.
- **The answer.** The read is judged at the view the fetch left, as a read sent after a `tessr system fetch` is. It is
  no lazy fetch: its `"fetched"` stays `null` and its texts are those of a read that fetched nothing (ADR-26.2.8), and
  ADR-8.2's precondition reads the view alone.
- **Where it still refuses.** A fetch that fails, passes its deadline or falls in the pause (offline, no access) leaves
  the view empty: the read answers as it does today, `E-CHECK-LEDGER` at `refs/tessera/alloc/<key>`, `next: tessr
  system fetch && tessr brief <id>` (`resolve`, `check` alike), and the next read of the door asks again once the
  60 s pause has passed. A remote that holds no Ledger yet, before its first convergence, is fetched once per engine
  and refused as today.
- **A door already running** follows a fetch made by anything else, a command line or another door, at its next
  request, with no restart: the engine reads the view at every request.

**What breaks if this is wrong.** Left a refusal, the first question of every hosted session is refused, and its
`next:` names a command the session cannot run. Done by the plugin's launch line (`tessr system fetch`, then the door),
the fetch would delay the server's start by the default branch's fetch as well, hide its failure, need a shell on
every platform the plugin is enabled on, and serve that plugin alone, while any client that starts the door in a fresh
clone meets the same refusal. Done by the door's own process, a Ledger fetch would run off the engine's serial queue
and its high-water check. **Accepted:** the first read of the MCP door in a fresh clone waits for one fetch, 5 s at
most; a credential that needs the user fails it silently, as the session's fetch does.

### 2.6. Who wrote the message decides what its hint says

**The problem.** Claude Code runs the `UserPromptSubmit` hook on more than what the user types: also on another agent's
message and on the notice that a background task ended. Over 2 466 recorded hints (2026-12-22), 2 % of the pointers
given on a notice were new to the session, and none of 30 drawn at random was useful. On another agent's message 56 %
had already been given by an earlier hint.

**The source is what the message begins with.** The hook's JSON has no field for it. Claude Code writes a tag around
each message nobody typed, and the door reads that tag:

| The message begins with | Source | Its hint |
|---|---|---|
| `<task-notification>` | a background task | none: the door exits with no request to the engine |
| `<agent-message ` or `<cross-session-message ` | another agent | new pointers alone |
| anything else | the user | the whole answer of section 2 |

A tag the table does not hold reads as typed, which gives today's hint. A user whose text begins with one of these tags
gets that source's hint: none of 1 392 recorded typed messages did, and all 7 905 others are told apart by their tag.

**New pointers alone.** On another agent's message:

- **A pointer** is an item of the address, name, title or near class. It is new when no note of this hint, given in
  this session since its last compaction, on any message, holds an item that names the same node.
- **An item already given is left out before the note is fitted**, so the next one takes its room, and
  `(+<k> not shown)` counts new pointers only.
- **The note holds pointers and nothing else**: no `not resolved here` line, no `partial` line, and no line that says
  why no answer came. With no new pointer the hook prints nothing, no note and no notice.

A typed message keeps every pointer, given before or not, and its `not resolved here` line even alone: that line tells
the user that an id of this repository leads nowhere, which only the user can correct. An agent that follows such an id
meets the refusal of `tessr brief`.

**What was already given is read, never kept.** Claude Code writes each note it receives into the session's transcript,
whose path the hook's JSON holds. The door reads that file from its end back to the last compaction, or to its start,
and sends the item lines of the hint's own notes as `given`, a list of `POST /v1/hint`. The engine leaves out the items
they name. The compaction is a row whose `subtype` is `compact_boundary` or whose `isCompactSummary` is true. Nothing
else of the transcript leaves the door, and tessr writes nothing.

- **Seen on Claude Code 2.1.355** on 2026-12-22, in a throwaway project: each of 9 messages in turn found every earlier
  note in the transcript, and a compaction left both rows. The 37 compactions recorded since 2.1.316 left both too.
- **Cost.** At 65 places drawn in recorded sessions, one of them of 293 MB, the read took 10 ms (median) and 56 ms at
  most, over 4.2 MB (median).
- **It follows the session** through a resume and a fork, whose transcript holds the notes, and through a compaction.

**What breaks if this is wrong.**

- **The transcript's rows change.** Claude Code calls their format internal. Notes the door no longer finds are given
  again, as a missing or unreadable transcript's are. A compaction it no longer sees is the harmful case: a pointer the
  session lost stays withheld. The criterion replays a real compaction at each validated version.
- **Two messages arrive together.** Neither finds the other's note, and a pointer may be given twice.
- **A new tag.** A message in it gets the typed message's hint until the table holds it.

**Alternatives rejected.**

- **The engine keeps each session's pointers in memory**, cleared by the `SessionStart` hook, whose `source` is
  `compact`. It reads documented fields alone. It forgets when the engine stops, after an idle period or for a new
  build, keeps a set for each session with no event that surely ends it, and knows nothing of a resumed session.
- **A file for each session** under the git directory: the same set, with files to clean and concurrent hooks to order.
- **The message's own row in the transcript**, which names its source in `origin`. It is not written yet when the hook
  runs.

**Other clients.** Only Claude Code runs the hook. The MCP door's `hint` tool and `tessr system hint <text>` know
neither a source nor a session, and answer as for a typed message.

### 2.7. A bare id of a declared scope is read there

**The problem.** A repository whose configuration declares the Scope `pub` often works beside that repository's clone,
and its messages write `ADR-22` where a file would write `pub::ADR-22`. No Registry here declares the prefix `ADR`, so
the hint called it unresolved, or took it for a misspelt prefix of its own and offered another document.

**The rule.** In a clone, a bare address-shaped span whose prefix no Registry here declares, now or formerly, is looked
up in the fetched store of each declared Scope before "did you mean" reads it:

- **one Scope declares the prefix**: when the id resolves there, it is an item of the address class, `pub::ADR-22` with
  its title. When it does not, it is named nowhere;
- **several declare it**: one item of class `ambiguous`, its span and its candidates, as over a merged file
  (ADR-38.2.4);
- **none does**, or the Scope was never fetched: the span is another tool's (section 2).

An id a Registry here declares is always this repository's. A foreign item, written with its Scope or bare, carries the
title its store gives it. The prompt's path fetches nothing.

**Why.** It is the rule a merged Knowledge base already applies to a bare argument: the one part that declares the
prefix answers, the home part first. The lookup is exact, so the item is a match and no guess, and its form is the one
`tessr brief` and a Citation take.

**What breaks if this is wrong.** Another tool's id with a prefix the Scope declares, `ADR-3` of a third project, names
the Scope's document. The same confusion exists here for each declared prefix.

### 2.8. A trial: the hint on half of the briefs subagents receive

**The problem.** The prompt hook does not run in a subagent, so its brief gets no hint: none of 1 078 briefed subagents
received one, and they read about half of the documents their briefs name. Whether a hint would change that is not
known, so it is tried on half of them.

**How the hint reaches a subagent.** `SubagentStart` is the event that adds text to a subagent's context. Its JSON names
the subagent, `agent_id`, and not the brief. Claude Code writes the brief to the parent's transcript, in the row whose
`toolUseResult.agentId` is that id: 62 ms after the hook starts, in the two launches timed on 2.1.355. The door `tessr
system hint --hook claude-code --subagent` waits for that row within its 1 000 ms deadline, asks for the hint of the
brief as another agent's message with nothing given before, and prints its note and notice for `SubagentStart`. Without
the row in time it prints nothing. A subagent its parent waits for has its row written when it ends, so it gets none: 1
of 873 recorded launches.

**Not chosen: adding the note to the brief** with a `PreToolUse` hook on the `Agent` tool. In auto mode Claude Code
2.1.355 refused the call twice because a hook had changed it, and the subagent never started. Answering `allow` beside
the change would approve the launch in the user's place.

**The trial.**

- **Where.** The hook is declared in the settings of the machine that runs the trial, never in the plugin. No adopter
  takes part.
- **A unit** is a subagent started in the background, not a fork, whose brief names at least one Address that resolves
  in the clone or in a declared Scope. A subagent resumed later is the same unit.
- **The half is drawn by the subagent's id.** The first byte of the SHA-256 of `agent_id` is even: the hint is given. It
  is odd: the door prints nothing. Nothing is recorded, and both halves are found again from the transcripts.
- **What is counted.** For each unit, the share of the first five distinct Addresses of its brief that the subagent
  opened before it ended: a `tessr brief`, `find`, `resolve`, `cites` or `citers` that names it, the same through the
  MCP door, or a read of its file or row. A unit counts in the half it was drawn into, whether or not its note arrived.
  The script that counts is committed before the first draw.
- **How many.** 420 units, about 210 in each half. On 941 recorded briefs the share is 0.55 on average with a standard
  deviation of 0.36, so 202 in each half show a difference of 10 points with 80 % power at the 5 % level.
- **When it stops.** At 420 ended units or 45 days after the first draw, whichever comes first. At 16 such briefs a day
  the count takes about four weeks. The result is computed once, at the stop. The one reason to stop earlier is a
  subagent that fails to start because of the hook.
- **What keeps it.** The hint is kept when the 95 % interval of the difference, hinted less not hinted, lies whole above
  0 (bootstrap over units, 10 000 draws, a recorded seed). At this size that asks for about 7 points. Kept, the hook
  joins the plugin without the draw. Otherwise the `--subagent` door leaves the code.
- **Reported beside, deciding nothing**: the share of units that opened none of the five, 0.18 on the recorded briefs,
  and the tool calls and tokens of each half.

**What breaks if this is wrong.** A subagent that opens more documents does not always work better: the trial shows that
the hint is followed, not that it is worth its bytes. Below 7 points of difference it is dropped though it may help.

## 3. Why

- The prompt names what the session is about before the agent's first call, and matching it costs no model
  call: every class is a lookup in what the repository declares.
- Precision over recall: a pointer that is wrong costs the agent a read and the user's trust in every later note,
  so prose words reach exact matches only, near matches need an Address shape or a quoted span, and a title
  shared by two entries matches neither. Section titles repeat across entries (every decision record has a
  *Decision*), so a section's title matches only when no other bound node's title has its tokens, and only held
  whole.
- Only bound entries' titles count, as matches and as rivals: the hint points at what the repository holds now. A
  retired Entry is reached by its Address, which names its successor (class 1). Counted as a rival, its title would
  keep the section that took its subject over from matching, and the titles of retired entries only grow.
- A pointer is never an answer (ADR-10.3): the note carries addresses and titles, which the repository's
  reviewed commits wrote, and never a node's text; the agent reads the source through `brief`.
- Silence on no match keeps the hint free when it has nothing to say, and a hook that can block or delay a prompt
  past its deadline would make the tool the user's problem. A partial or missing hint says so in one line, since
  silence there reads as a prompt that names nothing (section 2.4).
- The user sees the one-line notice, so an injected context is never invisible to the person whose prompt it
  rides. Credit: the user-visible hook notice comes from Glitch Cat Club, graph-memory-starter
  (https://github.com/Glitch-Cat-Club/graph-memory-starter, MIT).
- The tokenisation is the suggestions', so the hint and "did you mean" agree on what two spellings are.

## 4. Consequences

- **Best effort, by design**: a prompt that names nothing the repository declares gets no note, and a prompt the
  engine cannot answer whole in time gets a note that says so (section 2.4).
- **Common terms fire often**: a Global registry of everyday words (`entry`, `registry`) matches many prompts. That is the
  declared vocabulary, correct by construction; the 5-item bound caps the cost.
- **The hint depends on Claude Code's hook contract** (its JSON fields and exit codes), recorded at the validated
  Claude Code version as the plugin's other files are (UG-6.2); the user notice's display is verified there. On another
  agent's message it also depends on the first line Claude Code writes around it and on two kinds of rows of the
  session's transcript, whose format Claude Code calls internal (section 2.6). Both are verified at the same version.
- **Every prompt reaches the local engine**, over `127.0.0.1` and the engine's token (ADR-3); nothing leaves the
  machine and nothing is stored.
- **No allowlist**: installing the plugin is the project's opt-in, as it is for the language server; disabling
  the plugin or Claude Code's hooks turns the hint off.

## 5. Alternatives rejected

- **A listing of every Entry in the agent's context.** Its size grows with the repository (RUL-142).
- **Embeddings or a model call to extract meaning.** A model has a version, so two clones would hint two lists,
  and every prompt would pay a call (ADR-10.5).
- **"Did you mean" over every word of the prompt.** Ordinary words sit at distance 1 from terms (`ledge` and
  `ledger`): a stream of false pointers. *Amended* on 2026-12-11: the near class now reads a prompt word the repository never
  writes, one edit from a name, of 6 code points at least and with the name's first code point (section 2.2).
  *Amended* on 2026-12-12: a quoted or code span is read by the same rule, the span being the name's words and its word
  of 5 code points at least, and no longer by "did you mean" (section 2.3).
- **Matching section titles by the run rule.** A throwaway build added the heading sections a merged Knowledge base
  serves to the title class, under the run rule unchanged. On the nine questions of a two-repository run of AC-576,
  it added 8 items. One was a section of the expected Entry, and one a use case whose heading repeats the question.
  The other six were off the question: short headings such as "The knowledge base" and "An agent's branch", named on
  two or three common words. The run rule, a contiguous run of max(2, ⌈n/2⌉) tokens holding the anchor, stays as it
  is for an Entry's title: a shorter run on a long title fits a constant to one sample.
- **Matching a section by its whole title**, the rule taken (section 2.1). On those nine questions and the thirteen
  of an earlier briefing bench, it names 3 sections, each on its question: the expected section of the question on
  exporting without a key, which the hint had answered with a decoy Entry whose title shares two words with it; a
  use case whose heading repeats the question on a reworded heading, and which cites the expected section; and a
  section of the glossary for a question on a provisional id. Asked of the 149 use-case headings of the public
  repository, each as a prompt, it names 3 other sections, 2 of them on the question. At 2 tokens, "The hint" is
  named on two questions about the hint's cost, off both, so the floor is 3. Those prompts are one line each. On a
  long message the words must also stand close together (section 2.1).
- **A passage of text, the best `find` gives for the prompt's words.** `find` over every registry with a question's
  own words, stop words aside, put the expected Entry first on 4 of the nine questions and second on one. On three
  the first hit was off the question, the export question's among them, so the item would have replaced one decoy
  by another and added two. `find` with the words an agent chooses reaches the section, `export key` first: a
  passage is the reader's to choose, never the hint's.
- **Waiting for the engine to start past the deadline.** A first prompt would wait up to the start timeout, 15 s.
  The door waits for the start it requests within its 1 000 ms deadline only (section 2.4).
- **Serving the matched node's text or lead paragraph.** An answer presented without its source.
- **Blocking a prompt on a failure.** The hint is advisory; it can never be the reason a prompt is lost.
- **The hint as an MCP tool.** The agent would have to know to call it, which is the problem it solves.
- **A bare Address on the notice when its label does not fit.** The user cannot tell what it points to without a
  lookup, the failure the labels exist to remove (RUL-152); a count says as much and takes fewer bytes.
- **Cutting or leaving out a near-miss group to hold the notice to 96 bytes.** It would hide the one item that
  asks the user to correct the prompt, to make room for a match the note already holds.
- **Matching names in their declared case only**, the Citation rule N5 (ADR-23.2.3). A prompt is typed, often in
  lowercase, by a writer who means the name: on the prompts measured for RUL-152, exact case kept 39.8% of the
  true pointers.
- **A per-name case setting**, such as "Tasks" matching only when capitalised. Not declared until a sample from a
  repository where Tessera is not the subject shows common words to be a material share of the false pointers
  (RUL-152). Until then each name the notice shows carries the word that fired it, and names take its room first,
  so such a pointer is visible.

## 6. Acceptance criteria

- AC-201 — The Prompt hint's matches
- AC-202 — The Prompt hint's note and bounds
- AC-203 — The Prompt hint never blocks a prompt
- AC-204 — The Prompt hint is a deterministic read
- AC-205 — The Prompt hint's latency is measured
- AC-380 — The Prompt hint names each address-shaped span it cannot resolve, with what it is, and never drops one
- AC-549 — The Prompt hint never names the project's own Global entry unless the prompt writes its Address
- AC-550 — The Prompt hint's name class matches a declared name written in its plural
- AC-551 — The Prompt hint offers a declared name for a prose word the repository never writes, one edit from it
- AC-558 — The Prompt hint offers a declared name for a quoted or code span only when the span misspells it
- AC-559 — A Prompt hint that is not the whole answer says so, and why
- AC-560 — The session start fetches a clone's ledgers from its own remote, once, when it never fetched them, and says so
- AC-draft-dfc1fc-1 — The Prompt hint answers whatever address-shaped span a message holds, and the span changes no
  other item
- AC-draft-dfc1fc-2 — What a longer message adds to the Prompt hint's work does not depend on how many titles, sections
  or quoted spans it holds
- AC-draft-dfc1fc-3 — The Prompt hint gives nothing on a background task's notice, new pointers alone on another agent's
  message, and the whole answer on a typed one
- AC-draft-dfc1fc-4 — On another agent's message, the hint leaves out each pointer the session was given since its last
  compaction, and keeps no record of its own
- AC-draft-dfc1fc-5 — The Prompt hint is silent about a prefix nobody here declares, and reads a bare id of a declared
  Scope in that Scope
- AC-draft-dfc1fc-6 — In the trial, half of the briefed subagents, drawn by their id, receive the hint of their brief
