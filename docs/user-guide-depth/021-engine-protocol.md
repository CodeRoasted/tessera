# UGD-21 — The engine's protocol in full

In depth for UG-21: how each header and proof is computed, every endpoint with its request and its answer, the limits
the engine keeps, and every line of its log.

## 1. Transport and `engine.json`

The Tessera engine serves HTTP on `127.0.0.1`, on an ephemeral port. No second socket can bind its address and port.

When it starts, the engine writes `$GIT_DIR/tessera/engine.json`, readable by the engine's account only. On Linux and
macOS the file has mode 0600. On Windows it has a protected DACL with one ACE, full control for the engine's user, set
when the file is created and never inherited.

| `engine.json` field | Value |
|---|---|
| `port` | The engine's port on `127.0.0.1`. |
| `key` | A random key of 256 bits, 64 lowercase hexadecimal characters, drawn at each start. No client and no engine ever sends it. |
| `pid` | The engine's pid. No message reads it. |
| `api`, `engine_version` | The engine's API version and version. |
| `build` | The engine's build digest (section 5). |
| `answer_seconds` | The engine's answer bound (section 9). |

The key keeps out every other account of the machine, and web pages. It does not separate the processes of one account,
and it does not guard against an account that can write the clone. In a clone that root trusts, such an account has
root's rights (UG-19.1).

The engine outlives the command that started it, so each request brings what git needs of its caller (section 4.3).

On Linux and macOS the client also hands the engine the write end of a pipe. The engine writes one byte to it once it
serves, then closes it, so the client sends its request as soon as the engine can answer. Windows has no such pipe, and
there the client looks for the engine every 50 ms.

## 2. Headers

| Header | Sent by | Value |
|---|---|---|
| `Host` | the client | `127.0.0.1:<port>`; any other is refused. |
| `X-Tessera-Nonce` | the client | 16 random bytes from the OS, drawn for each connection, as 32 lowercase hexadecimal characters. |
| `X-Tessera-Git-Dir` | the client | The client's `$GIT_DIR`, spelled as the client finds it: its bytes, on POSIX as the file system holds them and on Windows its UTF-8, percent-encoded (RFC 3986), so the value is ASCII. The encoder's choices are the client's, and the engine decodes any. |
| `Authorization` | the client | `Tessera <proof>`, the client's proof. |
| `X-Tessera-Build` | the client | The client's build digest. |
| `X-Tessera-API` | the client | The client's API version. |
| `X-Tessera-Engine` | the client | The client's version. The engine does not read it. |
| `Content-Type` | the client | `application/json`. |
| `Expect` | the client | `100-continue`, on a request sent in two steps. |
| `X-Tessera-Door` | a door | `mcp` from the MCP door, `hint` from the Prompt hint. The CLI, the LSP door and the Claude Code mod send none. |
| `X-Tessera-Client` | the MCP door | The client name the door is admitted on (UG-6.4). |
| `X-Tessera-Clone` | a door started above its clone | The clone's path from the door's folder, `/` between its parts, its UTF-8 percent-encoded, when that folder is no Tessera clone and the clone lies below it (UG-19.5). The engine writes every path of its answer from that folder and adds the field `clone`. A door started in the clone sends none. |
| `X-Tessera-Proof` | the engine | The engine's proof, on every answer to a request the client's proof admitted. |
| `Server-Timing` | the engine | What a read's answer cost (section 12). |

## 3. The proofs

### 3.1. How the engine proves it serves this clone

A client trusts `engine.json` only while the lock on its own `$GIT_DIR/tessera/engine.lock` is held. With the lock free,
it starts an engine, whatever `engine.json` names. A directory in place of `engine.json` is refused at once instead,
whether the lock is free or held. Only `tessr system engine stop` with the lock free still answers that no engine runs.

Both proofs carry, after the nonce, the clone id and the client's `$GIT_DIR` as `X-Tessera-Git-Dir` names it. The engine
admits a request only when that directory and its own are the directory it started in, by device and inode. So a request
reaches only the engine of the clone that sent it.

A copied clone has a `$GIT_DIR` whose device or inode differs from the one its `clone-id` file records. It draws a new
clone id at its first command.

### 3.2. How each proof is computed

Both proofs are HMAC-SHA256 under the key's 32 bytes, written as 64 lowercase hexadecimal characters.

| Proof | Message, as UTF-8 bytes, LF between the parts |
|---|---|
| The client's | `tessera client`, `<nonce>`, `<clone id>`, `<git dir>`, `<method>`, `<path>`, the path being the request target as sent |
| The engine's | `tessera engine`, `<nonce>`, `<clone id>`, `<git dir>` |

`<git dir>` is the value of `X-Tessera-Git-Dir` as sent.

### 3.3. What the engine checks

The engine checks the `Host`, then the credential: the client's proof must equal the one the engine computes, compared
in constant time. The directory `X-Tessera-Git-Dir` names and the `$GIT_DIR` path the engine recorded at start must both
have the device and inode it recorded then.

An engine whose own path no longer has that device and inode refuses the request and stops, as an idle exit does.

A request without the proof is refused 403 `E-ENGINE-UNREACHABLE` with no `X-Tessera-Proof`. So is a request with a
wrong `Host`.

To a request its proof admitted, every answer carries `X-Tessera-Proof`: the go-ahead (`100 Continue`), each interim
answer (`102 Processing`), the build's refusal, `the engine is stopping`, and every final answer.

### 3.4. What the client checks

The client compares `X-Tessera-Proof` with the proof it computes, in constant time, before it takes a go-ahead or an
answer. A peer that does not prove the key is not that file's engine. The client then:

1. sends no body, closes the connection, and takes nothing from it;
2. counts the request as not sent;
3. reads `engine.json` and the lock again, and sends the request again within its start deadline (section 9), starting
   no engine while the lock is held.

Past the deadline it fails `E-ENGINE-UNREACHABLE`, and its `found` names those answers: `no answer within 15 seconds
after 0 engine starts; 37 answers from port 50577 did not prove the engine's key`.

An `engine.json` that does not name a key, an answer bound and a build is an earlier build's. The client treats it as a
peer that does not prove the key, and sends it nothing.

## 4. Sending a request

A request is sent only to an `engine.json` that names a key, an answer bound and a build, and it carries the client's
proof.

Every request that carries a body is sent in two steps, except `shutdown`, whose body is `{}`. The client sends the
request line and headers with `Expect: 100-continue`, then the body once a go-ahead has come with the engine's proof. A
`GET` without a body and `shutdown` are sent in one step. `tessr status` sends `GET /v1/status` with a body (section
13.1). Every side effect carries a body, `{}` at least.

The engine serves no request before it has read the whole body its `Content-Length` names. So a side effect whose body
was not sent was not served.

### 4.1. Interim answers

The engine sends a request an interim answer, `102 Processing`, while it makes progress on it:

- while the foreign Scope fetch of a `tessr system fetch` or a `tessr sync` receives bytes, to that request;
- while a Ledger write retries, after each attempt that lost, to every request the write serves and every request
  waiting behind it on the engine's queue;
- while a judgement writes records the Derived index did not hold, to the request it serves and, when it serves a
  side effect, every request waiting behind it on the engine's queue;
- while a request waits on the engine's queue and an operation ahead of it ends. The queue serves in one push the
  entries minted in one environment, and those of another in the next. Each name has a push of its own.

Each way the engine sends one at most every 10 s, only when progress was made since the last one, and the first no
sooner than 10 s after the go-ahead. So one answer can tell of several operations that ended, and a request that is
served sooner receives none. A fetch that receives nothing sends none, and neither does a push that hangs, nor a
judgement that writes no record the Derived index did not hold. A write that wins its first attempt sends none to its
own request. An interim answer commits no final status.

Every client reads and skips an interim answer other than the go-ahead, whatever the request and wherever it comes,
before the go-ahead or before the final status. It first checks the interim answer's `X-Tessera-Proof` as it checks a
final answer's. Without the proof, the peer is not that file's engine when the interim answer comes before the go-ahead,
and the answer is lost when it comes after.

### 4.2. The body

A request's body is a JSON object, `{}` when it is empty. A body the engine cannot read as one is refused `E-CLI-USAGE`,
exit 1, before anything runs. The refusal is located at the endpoint's path, and its `expected` is `a JSON object`. Its
`found` is one of:

- `bytes that are not UTF-8`;
- `text that is not JSON`;
- `JSON nested deeper than the engine reads`;
- `a JSON integer longer than the engine reads`, past Python's limit on an integer's digits (4,300 by default);
- for JSON that is not an object, the JSON type it is: `array`, `string`, `number`, `boolean` or `null`.

The other fields of a body are read without a check of their JSON type. A field of another type, such as a path or a
Registry key (UGD-15) sent as a number, can be answered `E-ENGINE-INTERNAL`.

A method and path outside the endpoint table (section 12) is refused `E-CLI-USAGE` `unknown endpoint`.

### 4.3. The caller's environment

The engine runs git for a request in its caller's environment. So every request that runs git, a `GET` included, carries
two fields more. Without one of them it is refused `E-CLI-USAGE`.

| Field | Value |
|---|---|
| `environment` | An object: each variable's name, and its value as a string. A byte that is not UTF-8 is one escape, `\udc80` to `\udcff`, as Python's `surrogateescape` writes it. |
| `worktree` | The absolute path of the client's working tree, in which git runs, its bytes written as those of a value. `GIT_DIR` can tie one git directory to several: one engine serves them all. |

- `environment` leaves out `PWD`, `OLDPWD`, `SHLVL`, `_`, `GIT_COMMITTER_DATE` and `GIT_INDEX_FILE`: `index_file` names
  the index (UGD-7.3).
- `GIT_AUTHOR_DATE` dates a signed Ledger act (UGD-17.9.1), and reaches no other git.
- `GIT_DIR` and `GIT_WORK_TREE` hold the absolute folders that git found. Each is sent only where the caller sets it.
  Where a request holds one, the engine gives git both. A `GIT_DIR` that is not the directory `X-Tessera-Git-Dir`
  names is refused `E-CLI-USAGE`.
- An engine of root's refuses a `SUDO_UID` other than `0`, `E-ENGINE-UNREACHABLE` (UG-19.1).
- `shutdown`, `GET /v1/engine`, `/v1/door` and a knowledge folder's engine run no git. `/v1/door/admit` does.

Two requests are of one environment when both fields are the same, `GIT_AUTHOR_DATE` aside. What the engine remembers
from a request serves its environment alone, save two things: what depends on content alone, such as the Derived index,
and what the clone's last fetch of the ledgers found, for each environment whose git gives the same URL. It remembers 16
environments, and may forget first one that sent a single request or none for 10 minutes. A forgotten one gets the same
answers, more slowly.

A process that can read `engine.json` and connect to `127.0.0.1` can make the engine run any program with your account's
rights. A sandbox that must confine a process of your account denies it one of the two.

## 5. One build per engine

The engine's build digest is a SHA-256 of the bytes as installed. It hashes `<version> NUL`, the version of the
installed package's metadata, then `<relative path> NUL <byte length> NUL <bytes>` for every regular file of the
imported `tessr` package directory outside `__pycache__/`, sorted by relative POSIX path as UTF-8 bytes.

The engine refuses every request whose `X-Tessera-API` or `X-Tessera-Build` differs from its own: `E-ENGINE-VERSION`,
409, `next` `the client stops this engine and starts its own`. It accepts `shutdown` from a client of any build.

A client whose `engine.json` names another build, or whose request is refused so, sends `shutdown`, waits for the engine
to stop, starts an engine of its own build and sends its request. It fails `E-ENGINE-VERSION` only if the old engine
does not stop.

The engine also refuses a request when its own package on disk is no longer of its build, after an upgrade, a
reinstall or an edit of the package: `E-ENGINE-VERSION`, 409, before it reads the request's body, `found` naming the
package's build. It then stops, and serves `shutdown` meanwhile. A file only touched, or rewritten with its own bytes,
changes nothing.

Before it stops or starts an engine, a client computes its package's digest afresh from disk. When that differs from its
own build, the client is stale: it stops no engine, starts none, and fails `E-CLIENT-STALE`, `expected` its own
version and build, `found` its package's. A package that states no version, or whose directory or a file of it is
absent, as while a reinstall replaces it, is gone: `found` says so, and the client is stale too.

A door that lives beyond one request (`tessr system lsp`, `tessr system mcp`) computes its own build when it starts. The
CLI and the Prompt hint compute theirs at their first request.

## 6. Classes and doors

Every endpoint is one row of the endpoint table (section 12): a method, a path, a class and the doors that may call it.
The class decides what a client sends again (section 7) and how the engine runs a request.

### 6.1. How the engine runs each class

- A read runs on the request's thread.
- Any other request runs on the serial queue.
- The door switch alone runs on the request's thread under the door lock.

| Class | A read or a side effect |
|---|---|
| read | A read, whatever its body. A read writes no file of the tree, no index, no Ledger (a Registry's record of the numbers it granted, UG-17) and no branch. It may fill the Derived index (UG-19.2), which is a cache and holds no state. The lazy fetch (section 6.2), and the session's fetch `POST /v1/session` queues (UGD-6.8.5), move the clone's view of the remote: the fetched refs of the ledgers, the reset refs and the floors, and the high-water marks. |
| plan | A read when the body carries `"plan": true` and no `"staged_if_policy": true`; a side effect otherwise. With both, the engine runs the plan on its serial queue: a side effect to the client, never the act. |
| effect | A side effect, whatever its body. `converge` and `sync` fetch into the clone's refs even to plan. |

`plan` is required as `true` or `false` on every plan row and on `converge`. `staged_if_policy` is optional on a plan
row, and its absence means `false`. Any other value of either, and a missing `plan`, is refused `E-CLI-USAGE` at the
endpoint's path. The refusal's `expected` names the field (`"plan": true or false`), and its `found` is the value or `no
plan`.

### 6.2. The lazy fetch and a foreign Scope's fetch

A `check`, `brief`, `resolve`, `status` or `registry` asks for the lazy fetch with `"lazy_fetch": true`. The last two
fetch only in a clone that never fetched its ledgers (UGD-17). The engine fetches the ledgers on the serial queue as a
job of its own, and the read waits for it no longer than 5 s from its ask. After a lazy fetch that failed or ran out of
time, none runs for 60 s in that environment (UGD-7.1). The request stays a read.

A foreign Scope's fetch writes its store alone. So it runs beside the serial queue, on the request's thread, under a
lock that lets one fetch of a Scope run at a time. This covers the lazy fetch's scopes, within 60 s of their own, and
those of `tessr system fetch` and `tessr sync`, once their queued part is done. A side effect queued behind a `check`
never waits for its scopes.

A lazy fetch that finds a Scope's lock held by its own environment fetches nothing for it and judges at the store as it
stands, which its stamp names. Held by another environment, it waits for the lock within its 60 s, then fetches. `tessr
system fetch` and `tessr sync` wait for the lock.

### 6.3. What a door may call

A door calls only read rows, those its column names: the MCP door's fourteen endpoints (UG-6.4), and the Prompt hint's
`POST /v1/hint` and `POST /v1/session`.

A request carrying a door's header to any other method and path is refused before it is queued, `E-MCP-READONLY` or
`E-HINT-READONLY`. Its `expected` lists the door's rows in the table's order, each written `METHOD path`. A client that
sends no `X-Tessera-Door` may call every row.

The engine applies the MCP door's admission (UG-6.4), its kill switch (UG-6.5) and its read-only rule to every request
that carries `X-Tessera-Door: mcp`. It applies the Prompt hint's read-only rule to every request that carries
`X-Tessera-Door: hint`.

## 7. Which requests are sent again

| What happened to the request | A read | A side effect |
|---|---|---|
| The connection was refused, or failed to open | sent again | sent again: nothing was sent |
| The connection was lost before the go-ahead | sent again | sent again: its body was never sent |
| The answer was `the engine is stopping` | sent again | sent again: the engine writes that refusal whole |
| A go-ahead or an answer did not prove the key | sent again | sent again: the request counts as not sent |
| The answer was lost after the go-ahead | sent again | `E-ENGINE-LOST`: it may have been served |
| No answer within the answer bound | `E-ENGINE-LOST` | `E-ENGINE-LOST` |

Every resending happens within the start deadline (section 9). A `shutdown` whose answer is lost was sent: the client
waits for the engine lock as for an answered one.

## 8. A lost answer

Once the connection is open, every failure of its socket except the answer bound's timeout is a lost answer: a reset
(`ECONNRESET`, `WSAECONNRESET`), an abort (`WSAECONNABORTED`), a broken pipe (`EPIPE`), and any other the OS raises. A
connection closed before the answer's last byte, which its `Content-Length` names, is a lost answer too.

A connection that failed to open (`ECONNREFUSED`, `WSAECONNREFUSED`, or any other code) sent nothing.

`E-ENGINE-LOST` is located at the endpoint (`/v1/mint`). Its `found` says how the answer was lost:

| How | `found` |
|---|---|
| Cut off after its status | `status 200, then the connection closed before the answer's last byte` |
| An answer with no length | `status 200, then an answer that names no Content-Length` |
| Lost before any answer | `the connection closed before any answer` |
| A socket failure | `the connection failed before any answer (<error type>: <error>)`, or `status 200, then the connection failed before the answer's last byte (<error type>: <error>)` |
| No answer within the bound | `no answer within 90 seconds` |
| No answer within the bound of the last interim answer | `no answer within 90 seconds of the last interim answer, 12 interim answers in all` |
| Cut off at the bound | `status 200, then no next byte within 90 seconds` |
| No go-ahead within the bound | `no go-ahead within 90 seconds; the body was not sent` |

Its `next` names the state to read before you send the request again. For a mint that is `tessr system fetch`, then
`tessr status <registry>`, which names every number granted, and `git status`, which shows the Entry the mint wrote. The
fetch comes first because `tessr status` reads the Ledger as last fetched. Another request that may have written a
Ledger, such as an adoption or a retirement, names the fetch too, then `tessr status` and `git status`.

At the answer bound, `next` names `tessr system engine stop` first. After it comes the state to read, for a side effect,
or the command again, for a read. The stop comes first because a mint still being served is not yet in `tessr status
<registry>`, and the stop's answer comes once every side effect sent before it has run.

## 9. Deadlines and bounds

| Bound | Value |
|---|---|
| Start deadline | A request that has to start an engine waits at most 15 s from its first start; no later start moves it. It starts at most one engine every 2 s, and only while that whole interval fits before the deadline: no engine starts in its last 2 s. The time spent waiting for an answer, or for a stopped engine to release its lock, is not counted against it. |
| Answer bound | The engine writes it to `engine.json` as `answer_seconds`: twice the sum of the mint retry budget it was started with (UG-19.1) and 15 s, so 90 s at the default budget. A client whose own environment names a larger budget waits by the same sum for that one. A client waits at most that long for each operation of the connection's socket, so each interim answer starts the wait again. The engine serves a request to the end even when its client stopped waiting. |
| Lock after a stop | A client that asked for a stop waits for the shutdown's answer within the answer bound, then for the engine lock 15 s from the answer, its loss or the bound. The wait also ends when `engine.json` is there and its bytes differ from those the client read before the stop: that stop reached no engine of the file's, and is counted as not sent. |
| An admitted connection | The engine waits at most 5 s for each next byte of a request, and at most 5 s to write its answer. Past either, it closes the connection unanswered. The time a request takes to be served is not bounded by it. |
| An unadmitted connection | Its whole head, request line and headers, must arrive within 5 s of its acceptance and within 8,192 bytes, before its credential is read; otherwise it is closed unanswered. |

A connection is admitted once its head is whole and passes the `Host` check and the credential.

## 10. What a stop answers

The engine exits only once every admitted connection it accepted before the stop has its answer written whole, the
refusal `the engine is stopping` included. From the stop on, every answer carries `Connection: close`.

When the stop begins, every unadmitted connection is closed unanswered. Only an admitted connection holds the stop and
the idle exit.

The connection a `shutdown` is answered on stays open until the engine has released its lock. The client that asked
returns as soon as that connection ends.

## 11. Limits the engine keeps

| Limit | Value |
|---|---|
| Descriptor budget | The soft open-file limit (`RLIMIT_NOFILE`) on Linux and macOS, or 1,024, whichever is less; 1,024 on Windows and for an infinite limit. The engine does not change the process's limit, which every git and hook it starts inherits. |
| Its own needs | 64 descriptors, plus 8 for each attribution worker (UGD-8.3). |
| Attribution workers, w | w = min(c, max(1, ⌊(budget − 64 − 16) / 8⌋)), c the CPUs available to the engine. One pool serves every request, and shares its workers among the requests waiting. |
| Connections at once, N | N = max(16, budget − 64 − 8 × w), admitted and unadmitted together. With 1,024 descriptors and 8 CPUs, N is 896. A connection accepted when N are open closes the unadmitted connection accepted earliest and takes its place; when none is unadmitted, the new connection is closed unanswered. |
| Listening backlog | 4,096 connections, as far as the OS allows (Linux caps it at `net.core.somaxconn`). |
| An `accept` the OS refuses | Retried 100 ms later, never at once. |

N + 64 + 8 × w fits the budget for every budget of 88 or more. Below that, connections and the requests they carry draw
on the same descriptors, and a request can be answered `E-ENGINE-EXHAUSTED` (`tessr explain E-ENGINE-EXHAUSTED`). The
engine writes N, its budget and its workers to its log at start (section 22).

## 12. The endpoint table

Every body is JSON.

Every response carries `engine_version` and `coordinate`, the default-branch commit the Desired state was read from. The
Desired state is the configuration as the Default branch commits it (UG-15.1).

- A success carries the coordinate of the Desired state its operation read.
- An operation that read none, such as an `init` before any configuration, is stamped with the coordinate located when
  it is answered, `null` when none is. So is a refusal.
- A request that needs no `environment` (section 4.3) runs no git, so its answer carries `null`.
- `check`, `brief`, `cites`, `hint`, `fix`, `list`, `find`, `registry` and, through the MCP door, `citers` carry the
  Coordinate stamp of the tree they read instead, an object that names the tree (UGD-7.2).

The answer to a read, a refusal included, carries the header `Server-Timing: engine;dur=<ms>`: the milliseconds from
the request's head read to the first byte of the answer written. They hold the request's admission, and leave out the
time the engine waited for the client to send the body. The answer to a question (section 13.19) adds
`, refresh;dur=<ms>;desc="<n>"`: the time it waited for refreshes, and how many. A request refused before the engine
serves it carries no such header.

An error is `{"error": {"code", "location", "message", "expected", "found", "next"}}` (UG-20.1).

Sections 13 to 15 give each endpoint's request and answer.

| Endpoint | Class | Doors | CLI |
|---|---|---|---|
| `GET /v1/status` | read | MCP | `tessr status` |
| `GET /v1/kinds` | read | MCP | the MCP door's `kinds` |
| `POST /v1/list` | read | MCP | the MCP door's `list` |
| `POST /v1/find` | read | MCP | `tessr find`, the MCP door's `find` |
| `POST /v1/registry` | read | | `tessr status <registry> [--tree …] [--offset n] [--verbose]` |
| `POST /v1/validate` | read | MCP | `tessr setup validate [--worktree]` |
| `POST /v1/resolve` | read | MCP | `tessr resolve` |
| `POST /v1/cites` | read | MCP | |
| `POST /v1/citers` | read | MCP | |
| `POST /v1/brief` | read | MCP | `tessr brief [--short] [--list <list>] [--offset n]` |
| `POST /v1/check` | read | MCP | `tessr check` |
| `POST /v1/rewritten` | read | | `tessr system post-rewrite`, `tessr system post-merge` |
| `POST /v1/graph` | read | | `tessr system graph [--tree <tree>]`, `worktree` by default |
| `POST /v1/hint` | read | MCP, Prompt hint | `tessr system hint`, the MCP door's `hint` |
| `POST /v1/session` | read | Prompt hint | `tessr system hint --session` |
| `POST /v1/locate` | read | | |
| `POST /v1/complete` | read | | |
| `POST /v1/citations` | read | | |
| `POST /v1/text-links` | read | | |
| `POST /v1/rename` | read | | |
| `GET /v1/door` | read | MCP | `tessr system mcp status` |
| `POST /v1/door/admit` | read | MCP | |
| `POST /v1/kb/import` | read | MCP | `tessr kb import`, the MCP door's `import` |
| `GET /v1/engine` | read | | `tessr system engine status` |
| `POST /v1/adopt` | plan | | `tessr adopt` |
| `POST /v1/migrate` | plan | | `tessr registry migrate` |
| `POST /v1/move` | plan | | `tessr registry move` |
| `POST /v1/renumber` | plan | | `tessr fix renumber` |
| `POST /v1/readdress` | plan | | `tessr fix name` |
| `POST /v1/confirm` | plan | | `tessr fix confirm` |
| `POST /v1/fix` | plan | | `tessr fix [<path>…] [--plan]` |
| `POST /v1/reset` | plan | | `tessr ledger reset` |
| `POST /v1/purge` | plan | | `tessr ledger purge` |
| `POST /v1/restore` | plan | | `tessr ledger restore` |
| `POST /v1/clear` | plan | | `tessr setup clear` |
| `POST /v1/detect` | plan | | `tessr setup detect [<registry>…] [--shape] [--plan] [--verbose]` |
| `POST /v1/declare` | plan | | `tessr setup declare <path> [--key <key>] [--prefix <PREFIX>] [--title <title>] [--plan] [--debt <folder>]… [--fix <folder>]… [--history <pattern>]… [--exclude <pattern>]… [--record <file>]… [--candidates named\|numbered\|all] [--reused <id>]…`, or `tessr setup declare <file> --global […] [--column <header>]` (UG-12.1) |
| `POST /v1/horizon` | plan | | `tessr setup horizon` |
| `POST /v1/mint` | plan | | `tessr mint <registry> <title> [--also <title>]… [--provisional] [--alias <name>]… [--in <file>] [--plan]` |
| `POST /v1/retire` | plan | | `tessr retire` |
| `POST /v1/fetch` | plan | | `tessr system fetch [--plan \| --rebuild-marks]` |
| `POST /v1/sync` | effect | | `tessr sync [--plan \| --digest <digest>]` |
| `POST /v1/init` | effect | | `tessr init`, `tessr setup agents` |
| `POST /v1/converge` | effect | | `tessr setup converge [--plan] [--new-ledger <key>]…` |
| `POST /v1/relink` | effect | | `tessr relink` |
| `POST /v1/identity` | effect | | `tessr system identity` |
| `POST /v1/index` | effect | | `tessr system index rebuild` |
| `POST /v1/hooks` | effect | | `tessr setup hooks` |
| `POST /v1/draft` | effect | | `tessr draft start` |
| `POST /v1/draft/stop` | effect | | `tessr draft stop [--plan \| --digest <digest>]` |
| `POST /v1/door` | effect | | `tessr system mcp close`, `tessr system mcp open` |
| `POST /v1/shutdown` | effect | | `tessr system engine stop` |

`tessr system pre-commit` has no endpoint of its own. The client sends `POST /v1/adopt` with `staged_if_policy`, then
`POST /v1/check` with `{"tree": "staged", "changed": true, "files": true}`, and prints as the hook does (UGD-7.3).

## 13. The read endpoints

An answer that leaves out a file that Tessera failed to read has `"unread_files"`, one `{"path", "commit", "reason"}`
for each, through the MCP door too. `commit` is null for a file of the Judged tree, the commit's id for an older version
of one and for a file of a foreign Scope, whose path is `<scope>::<path>`, and `"the index"` for a staged version below
the working tree. `check` gives a finding at a file of the Judged tree instead (UGD-20.2). It lists the older versions,
as `/v1/rewritten` does, whose `"unread"` is another thing (section 16.3).

In `find`, `brief`, `resolve`, `list`, `status`, `cites`, `citers`, `kinds` and the hint, an object that holds a name's
number counted from the rows, for want of the Global registry's Ledger, adds `"uncertain"`, the list of those numbers.
`find`, `list` and `status` add `"unregistered"`, `{"registry", "names", "more"?, "next"}`, when they leave out a name
that the Ledger does not hold. Each is present only then (UGD-12.5.2). `/v1/fix`, and a plan of `/v1/adopt` for names,
which fetch nothing, add `"missing_next"` where numbers are so counted: the `next:` of the `notice[ledger]` that the
command line prints.

### 13.1. `GET /v1/status`

The request has no body, or `{"lazy_fetch": true}` (section 6.2), as `tessr status` sends it. The answer holds:

- `mode`, `remote` or `local` (Local mode is a repository whose ledgers live in the clone, UG-17.4), and `remote`.
- The registries, each with `registry`, `prefix`, `path`, `title` (its declared title), `counter`, `ledger` (the
  last-seen Ledger commit), `provisional_pending` (what `tessr sync` would grant in it, UGD-3), `epoch` and `resets`
  (its Registry epoch and the reset refs this clone holds, UGD-18), and `fetched` for one that is not the Global
  registry.
- `configuration`, and `drafting`, `{"on", "by", "branch", "committed", "working_tree"}`: whether the working tree
  drafts every act (UGD-3).
- `moves`, `{"count"}`, when lines of `.tessera/moves` wait for `tessr sync`.
- The Global registry after them, with `"global": true`, its declaring files as `path` and `global.title` as `title`
  (UG-12.1).
- The undeclared refs, each with `is_ledger` and `counter`, null when it is not a Ledger. A Ledger's `status` is
  `undeclared` (no longer declared, its prefixes guarded), `empty` (it owns no number) or `refused` (convergence refuses
  it, UGD-16.2). `prefixes` holds the prefixes its head records (UGD-17). `next` is `tessr ledger purge <key>` for an
  `empty` Ledger, null otherwise.
- `copies`, when a ref holds a copy of another key's Ledger (UGD-16.2), in the order of the refs: `{"registry", "ref",
  "ledger", "counter", "of", "contained"}`. `registry` is the ref's own key, declared or not, `of` the key that the copy
  names, and `contained` whether the Ledger of that key contains the copy, false where a history cut short hides it. No
  other list holds the ref, and a declared Registry whose ref it is reads as one whose Ledger is missing.
- `notices`, which holds:
  - the age notices (UG-13.4);
  - the agents notice, `{"kind": "agents", "files", "next"}`, whose files are those `tessr setup agents` wrote that
    differ from what it writes for the working tree's configuration (UG-6.1);
  - the links notices (UGD-7.1);
  - the shape notices (UGD-14), each `{"kind": "shape", "registry", "path", "baseline", "commit", "refused": {"entries",
    "citations"}, "findings"}`, the findings in `check`'s order and shape, an Entry counted once;
  - the view notices (UG-10.2).

### 13.2. `GET /v1/kinds`

The request is `{"bounds"?}` or has no body. The answer is `{"registries": [...], "configuration"}`.

`registries` holds every declared Registry in key order: `{"registry", "prefix", "title", "lifetime", "storage", "path",
"counter", "counts": {"active", "retired", "released", "removed"}, "highest", "forms", "declared"}`. The counter and the
counts are read from its Ledger as last fetched, and `counter` is `null` without one. `highest` is the Address of the
highest-numbered Entry `/v1/list` gives of the Registry in the default tree, `null` when it gives none: the Address a
reader cites as the Registry's last, where the counter only counts.

`declared` holds what the Registry declares: `{"file_name", "rows", "headings", "sections", "fields", "cite_policy",
"former"}`. `file_name` is its file-name template, `null` for a Registry whose entries are rows; `rows` is then its Row
form, as the configuration declares it. `headings`, `sections` (`{"label", "title", "required"}`) and `fields`
(`{"name", "value", "values", "cites", "required"}`) are its shape's, with the defaults where it declares none.
`former` lists the prefixes the Registry had before its current one, in byte order, `[]` when it never changed.

`forms` names the Address forms (UG-8) the Registry serves: `{"form": "id"}`, then `{"form": "default"}` or one
`{"form": "label", "on", "shape", "syntax", "at", "scope", "required"}` per declared label rule. A table row serves the
id alone.

The Global registry comes last, when one is declared (UG-12.1). Its item holds its key, prefix and title, `"lifetime":
"durable"`, `"storage": "global"`, `path` its declaring files joined by `, `, its counter and counts from its Ledger as
last fetched, `"forms": [{"form": "id"}]` (a declaring row holds no Address inside it), and `"global": true`. Its
`declared.rows` is `{"on": "table", "column", "aliases"}`.

### 13.3. `POST /v1/list`

The request is `{"registry", "tree", "offset"?, "bounds"?}`. The answer is `{"registry", "coordinate", "entries":
[{"address", "title", "state", "path", "line"}], "configuration"}`.

- `entries` holds every allocated number, ascending.
- `state` is the state `resolve` judges in that tree.
- `coordinate` is the stamp of the Judged tree, the tree the request reads (UGD-7.1).
- `title`, `path` and `line` (its root's) are `null` when the tree holds no file or row of the Entry.
- `offset` without `bounds` lists from that position.
- An undeclared Registry is `E-MINT-REGISTRY`.

The Global registry's key lists its numbers. `title` is the declaring row's primary name, and `path` and `line` are the
row's. That holds for a retired name too while a row declares it. A retired name no row declares is titled by the
primary name its Ledger row records.

Each item of the Global registry also holds `"names"`: every name of the Entry the tree does not read active, `{"name",
"state", "successor", "restored_from"}`, in the order of the names record.

### 13.4. `POST /v1/registry`

The request is `{"registry", "tree", "offset"?, "bounds"?, "lazy_fetch"?}`. No door may call it.

The answer is `/v1/list`'s, with three more fields: `"kind"`, the Registry's row as `/v1/kinds` gives it, and
`"ledger_digest"` and `"fetched"`, as `/v1/resolve` answers them, of the ledger heads its counter and its states were
read from (UGD-7.2). All are read from the one configuration the Judged tree selects, under one stamp.

It fetches only under `"lazy_fetch": true` (section 6.2). An undeclared Registry is `E-MINT-REGISTRY`.

### 13.5. `POST /v1/validate`

The request is `{"source": "default" | "worktree"}`, and nothing else. The answer is `{"valid": true, "source"}`, or the
error list.

### 13.6. `POST /v1/resolve`

The request is `{"address", "tree", "lazy_fetch"?}`, with `lazy_fetch` as for `/v1/check` (section 16).

The answer is `{"address", "id", "registry", "tree", "state", "path", "kind", "lines", "bytes", "configuration",
"ledger_digest", "fetched"}`.

- `ledger_digest` is the first 12 hex digits of the SHA-256 of one line `<key>\t<head>\n` per Ledger the configuration
  declares, in key order by bytes. `<head>` is the head the answer read, empty when the clone's view holds none.
- `fetched` is `"run"` after the run's lazy fetch of the ledgers, `"earlier"` where an earlier fetch answers for a
  Ledger that the view lacks (UGD-7.2), else `null`.
- `followed_from` is present when the Entry is followed.
- `reason` is present when the Entry is retired, and `superseded_by` when its Ledger names a successor (UG-9.3).
- For the Entry of a File registry, a Registry whose entries are rows of one file (UG-12.5), the answer adds `row`, the
  Row key, and `path` is the Registry's file.

### 13.7. `POST /v1/cites`

The request is `{"address", "bounds"?, "offset"?}`. The answer is `{"address", "cites": [...]}`: the brief's cites of
the node (UGD-4), in first-occurrence order.

Each item is `{"address", "entry", "code", "title", "registry", "path", "line", "state"}`, exactly as the brief's
items. `code` is the refusal code of a cite that does not resolve, else `null`. `entry` is the Address of the Entry of
the node the item names, `null` for a cite that names no node (UGD-4).

### 13.8. `POST /v1/citers`

The request is a position, or `{"address"}`, with `"include_declaration"`. The answer is `{"address", "declaration",
"citers": [{"path", "address", "entry", "kind", "span"?, "range"}]}`.

`kind` is `address`, `name` or `link` (a link edge, UGD-4: its range is the whole link). `entry` is the Address of
the Entry of the node the citer cites, which a reader cites as written. `span` is a name Citation's
text as written. A range that ends on a later line, as a name or a link crossing a line ending does, carries
`end_line`.

### 13.9. `POST /v1/brief`

The request is `{"term", "tree", "short"?, "list"?, "offset"?}`. It also takes `"overlay"`, a position, and
`"lazy_fetch"?` as for `/v1/check`, never with an overlay.

The answer is the brief (UGD-4), with `ledger_digest` and `fetched` as `resolve` answers them. With a position, it is
the brief of what stands there.

With `"short": true`, the answer is the short brief (UG-4.2):

- the node's `text` is replaced by its `outline` where it has one, each item `{"address", "title", "depth", "lines",
  "bytes"}`;
- `cites`, `cited_by` and `outside_policy` are `{"total", "counts": [{"registry", "count"}]}`, but a row's `cites`
  stay a list, each item with the line and byte ranges `tessr resolve` gives (UGD-4.7.1);
- the coverage lists are counts;
- `list` holds the commands that list what a count stands for.

With `"list"`, the answer holds one list (section 17).

### 13.10. `POST /v1/check`

The request is `{"tree", "changed", "index_file", "fetched", "lazy_fetch"?, "files"?, "first"?, "hook"?,
"history"?}`, and the further fields of section 16. The commit hook sends `{"tree": "staged", "changed": true, "first":
true, "hook": true, "index_file", "lazy_fetch": true, "files": true, "left"?}`, `left` the commits the branch was reset
from, whose moved lines are answered in `"rewritten"` (section 16.3) and never as findings, and the merge hook the same
with `"history": false`.

- `"hook": true` reads the Desired state as the commit hook does. A remote that does not answer, and that this clone
  holds no ref of, is read as empty when the branch's upstream names it.
- `"history": false`, which the merge hook sends, gives no verdict that reads the commit that wrote a line: neither the
  identity of a cited section nor the landing step (UGD-7.3). A Citation naming no node of the tree gets no verdict
  either.
- `"first": true`, which the CLI client and the commit hook send, judges a tree that declares the first configuration,
  while the Default branch holds none, by its own (UGD-7.3). Without it, as the editor's diagnostics ask, that tree is
  refused `E-CONFIG-SOURCE`.
- `"lazy_fetch": true`, which the CLI client sends, asks the engine to fetch the ledgers once when the first judgement
  holds a finding whose `next:` names the refresh, then judge again (UGD-7.1). It is honoured only on a request with no
  door header, and never under `"fetched": true` or with a `propose`. For `staged`, the commit hook's `index_file`
  among them, it is honoured only when every finding names the refresh.
- `"files": true`, which the CLI client sends for the text it prints, asks for the count its verdict names (UGD-7.2).

Section 16 gives the answer.

### 13.11. `POST /v1/graph`

The request is `{"tree"}`. No door may call it.

The answer is `{"format", "coordinate", "committed", "configuration", "ledger_digest", "fetched", "engine_version",
"verdict", "identity", "scope", "scopes", "declared_scopes", "project", "slugs", "kinds", "nodes", "citations",
"names"}`: one Judged tree's Knowledge graph under one Ledger view and one stamp. Its `format` is 3. Every node has the
fields `list`, `resolve` and `brief` give it, a Global entry's case variants aside, and every Citation and link has its
place. `fetched` is always `null`, since it never fetches.

- A link carries `judged`: `true` where `check` judges its file's links, `false` in a record file or a file of a
  Registry that declares `check_links = false`, whose `code` is then `null`. A link `links.untracked` leaves unjudged is
  not listed.

- `committed` is the committer date of the commit read, in UTC, as `YYYY-MM-DDTHH:MM:SSZ`. It is `null` for
  `worktree` and `staged`. No clock of the machine that answers enters the answer.
- `verdict` is `{"exit", "findings", "foreign"}`: the exit status `tessr check --tree <tree>` gives that tree under
  the same Ledger view, the number of its findings, and how many of those are foreign Citations it refuses, each a
  Citation whose `verdict` is `refused`.
- `identity` is the repository's fingerprint as this clone last fetched it (section 15.10), `null` without one.
- Each item of `kinds` is the item `kinds` answers (section 13.2) without `highest`, and with `ledger`, the commit
  id of its Ledger's head in the answer's Ledger view.
- `excluded_files` is the number of files the Citation scope leaves out.
- Each root node carries `fields`: `[{"node", "name", "value", "within", "fits"}]`, one item for each line of a field
  its Registry's shape declares. `node` is the Address of the node that holds the line, `value` the value `check`
  reads, `within` its bytes inside the root's text, and `fits` whether `check` refuses nothing in it.
- Each root node carries `recorded`: the path its Ledger row records, from the repository's root, whether or not the
  tree holds a file there, and `null` where the row records none. One whose `title` is `null` and whose `text` is its
  last one carries `last_title`, the title that text gives.
- Each node carries `outside_citers`: the citations and links of its Address that no node's text holds, such as one
  in a file outside every Registry. Each is listed as `brief` lists it among the citers: `{"path", "line", "kind",
  "outside_policy", "history"}`, and `span` for a name.
- `scope` is the repository's own, `project.scope`, `null` where it declares none.
- Every Citation carries the `scope` its target belongs to, and `verdict`. A Citation of a scope the configuration
  declares under `[scopes]` carries the verdict `check` gives it, `verified`, `refused` or `unverified`. A Citation
  `check` gives no verdict, of this repository, of an undeclared scope (`code` `E-CITE-SCOPE`) or in history, has
  `verdict` `null`.
- A verified Citation carries `cited`: the SHA-256 of the canonical JSON of `{"names", "state", "superseded_by",
  "text"}` for the node it cites, read in the tree of the scope's fetched tip and never in its history. `text` is
  the node's bytes in that tree, `null` where its document is not in it. `superseded_by` holds the `address` and
  `state` of each successor, and is `null` without one. Every `state` in it is the Ledger's alone: `retired`,
  `released` or `removed`, and `active` for every other. `names` holds the names bound to a Global entry, and is empty
  for any other node. Every other Citation's `cited` is `null`.
- `scopes` holds each declared scope such a Citation cites, with its `tip` and `ledgers` as `check --json` gives them,
  `identity`, the fingerprint its last fetch brought, and `committed`, the committer date of its `tip`. All four are
  `null` for a scope never fetched, and `identity` alone for a scope that has no fingerprint.
- `declared_scopes` lists every scope the configuration declares, cited or not, as `{"scope", "judged"}`, in the order
  of the scopes' bytes.

A tree whose judgement `check` stops before arm C4 is refused with the findings `check` gives. A shallow clone is
refused `E-CHECK-SHALLOW`, wherever it was cut: past a shallow boundary, two clones of one commit would answer two
graphs.

The text output is one line of counts, `format 3: <n> nodes, <n> citations, <n> names`, then the stamp.

### 13.12. `POST /v1/hint`

The request is `{"text", "tree"?}`. `tree` may be left out: an engine over a clone then reads the working tree, and an
engine over an imported knowledge base reads its one commit. The MCP door's `hint` sends `{"text"}` alone; the Prompt
hint's hook (`tessr system hint --hook`) sends `tree`, `worktree` in a clone and `default` outside one. The answer is
`{"coordinate", "items": [{"address", "entry", "title", "class", "span", "why", "superseded_by", "cut", "anchor",
"global"?, "highest"?}], "not_shown", "partial", "partial_reason", "missing", "missing_ledgers"?}`
(`tessr help system hint`, UGD-6.8.4).
`entry` is the Address of the Entry of the node an item names, `null` for an `unresolved` item, which names none.
Every `unresolved` item adds `highest`, the Address `/v1/kinds` gives as `highest` for the Registry of its prefix,
`null` when no Registry has that prefix or `/v1/list` gives none of it.

`POST /v1/session`, the session's start asking for the fetch of a clone that never fetched its ledgers (UGD-6.8.5), has
the request `{}`. The answer, given before the fetch runs, is `{"coordinate", "fetch": "queued", "remote"}` while the
session's fetch is queued or running, and `{"coordinate", "fetch": null}` when nothing is queued.

### 13.13. `POST /v1/locate`

The request is `{"path", "line", "character", "units", "overlay"}`. The endpoint serves hover and definition.

- On a Citation, the answer is `{"address", "range", "card", "definition"}`. Its `range` carries `end_line` when it ends
  on a later line. `definition` is null when the Citation has no location, a Citation that does not resolve included,
  and `card` is null with it.
- Anywhere else, a node's own line included, the answer is `{"address": null}`.
- Each of the two carries `unreadable_configuration`, true when the working tree's `.tessera/` cannot be read and the
  Default branch's configuration was read in its place (UGD-5).
- When no configuration can be read, the answer is `{"unanswered": true}`.

### 13.14. `POST /v1/complete`

The request is as the LSP door sends it. The answer is `{"items": [{"label", "insert", "kind", "title",
"range"}], "incomplete"}`. An item of `"kind": "address"` adds `state` and `retired`, a `name` adds `meaning`, and an
`alias` adds `primary`, the name it stands for.

### 13.15. `POST /v1/citations`

The request is `{"path", "units", "overlay", "definitions"?}`. Only the LSP door calls it.

The answer is `{"ranges": [<range>…]}`, by line then column (UGD-5). It holds:

- the citations of that file that have a definition;
- those with none that cite a retired Entry (`"retired": true`) or that `check` refuses (`"refused": true`);
- the file's definition spans (`"declaration": true`).

With `"definitions": true`, each Citation that has a definition also carries `definition`, as `/v1/locate` answers it.
The Markdown preview's links use it (UGD-5).

When no configuration can be read, the answer is `{"unanswered": true}`, as for `/v1/locate`.

### 13.16. `POST /v1/text-links`

The request is `{"text", "tree": "worktree", "units", "overlay"}`. A `tree` other than `worktree` is refused
`E-CLI-USAGE`.

The answer is `{"links": [{"address", "kind", "start", "end", "card", "definition"}]}`: every Address of a text with its
`kind`, which is `opens`, `retired` or `refused`, as the editor's semantic tokens classify it. `card` and `definition`
are as `/v1/locate` answers them on an Address that opens, and null on the others (UGD-5). The answer can also be
`{"unanswered": true}`.

The LSP door's `tessr/terminalLinks` and the Claude Code mod read it (UG-5).

### 13.17. `POST /v1/rename`

The request carries `"new_name"`, null for the preparation. The answer is `{"address", "label", "range"}` and, with a
name, `"new_name", "renames", "edits", "rewrites", "diff"`.

### 13.18. `GET /v1/door` and `POST /v1/door/admit`

`GET /v1/door` has no body and answers `{"mcp": "open" | "closed"}`.

`POST /v1/door/admit` takes `{"door": "mcp", "client": <client name>}`. It answers `{"admitted": true, "max_results",
"max_bytes", "max_calls_per_minute"}`, or a refusal (UG-6.4).

### 13.19. `GET /v1/engine`

The request has no body, and no door may call it. The answer comes from the engine's memory: `{"engine": "running",
"worktree", "log", "pid", "pid_space", "api", "build", "started", "up_seconds", "idle_seconds",
"kept", "in_python"}`.

- `worktree` and `log` are absolute and written with `/`.
- `pid_space` is the target of `/proc/self/ns/pid` on Linux and `null` elsewhere.
- `build` is the 64 hexadecimal characters.
- `started` is in the time format of the log's lines (UG-21.3).
- `up_seconds` is in whole seconds.
- `idle_seconds` is the idle period the engine read at start.
- `kept` is `{"proof", "why"}`: what proved the answer to the last question, and the reason or `null`. Both are `null`
  before the first question. This build keeps no state, so `proof` is then `none`. A question is a `find`, a
  `brief` or a `hint` with no `overlay`, over the working tree or over a knowledge folder.
- `in_python` holds one key for each native part that runs in Python (`command`, `search`, `hint`), its value the
  reason.

### 13.20. `POST /v1/find`

The request is `{"registry"?, "n"?, "title"?, "section"?, "heading"?, "depth"?, "kind"?, "where"?, "words"?, "regex"?,
"any"?, "plan"?, "list"?, "order"?, "tree"?, "offset"?, "max_results"?, "max_bytes"?, "bounds"?}`: what `tessr find`
takes, each option under its name (UGD-4.8). `section`, `kind` and `where` are arrays of strings, and `words` an array
of strings or one string, split as a shell splits words.

The answer is UGD-4.8.7's. `bounds`, a door's, hold over the query's own: no more hits than its `max_results`, and the
last hits left out until the answer fits its `max_bytes`. An answer that still passes them is `E-MCP-BOUND`.

The query is read against the configuration before any Ledger or document is, so a refusal reads neither. It takes no
`lazy_fetch`: where the clone lacks a Ledger that a fetch could bring, it first waits for the session's (UGD-6.8.5),
even for a query that is then refused.

### 13.21. `POST /v1/kb/import`

The request is `{"path"}`, the path of a knowledge base file. It is answered over a knowledge folder, as the MCP door's
`import` is (UGD-6.9). The engine of a clone refuses it `E-KB-IN-CLONE`.

## 14. The plan endpoints

### 14.1. `POST /v1/adopt`

The request is `{"paths", "plan", "provisional"?}`, or the commit hook's `{"staged_if_policy": true, "plan":
false, "index_file"}`. Section 18 gives the answer.

### 14.2. `POST /v1/migrate`

The request is `{"registry", "plan"}`. The answer is `{"plan", "pair", "diff", "rewrites": [{"path", "line", "column",
"from", "to"}], "written"}`.

### 14.3. `POST /v1/move`

The request is `{"registry", "plan", "path"?, "template"?}`.

The answer is `{"plan", "registry", "moves": [{"from", "to"}], "diff", "patterns": [{"list", "pattern", "from", "to"}],
"links": [{"path", "line", "column", "from", "to", "rewritten"}], "mentions": [{"path", "line"}], "untracked": [path…],
"stays", "written", "staged", "removed", "next"}`. `patterns` holds each pattern that no longer matches a moved file
(`tessr help registry move`).

### 14.4. `POST /v1/renumber`, `POST /v1/readdress` and `POST /v1/confirm`

`/v1/renumber` takes `{"plan", "pairs": [{"from", "to"}…]}`, one object per pair, `to` an Address or `-`. No pair is
`E-CLI-USAGE`. It answers `{"plan", "diff", "rewrites": [{"path", "line", "column", "from", "to"}], "pairs": [{"from",
"from_title", "to", "to_title"}], "written"}`. `pairs` holds the lines the write appends to `.tessera/moves`.

`/v1/readdress` takes `{"plan", "from", "to"}`, both null or two names. It answers as `renumber` does, and each rewrite
adds `span`, the text it replaces.

`/v1/confirm` takes `{"addresses": [..], "plan"}`: one Address or more, each once, else `E-CLI-USAGE`. It answers
`{"plan", "addresses": [{"address", "registry"}…], "lines": [..]}`, with `"configuration"` on a plan. `addresses` is in
the order given. `lines` holds the `confirm` lines the write appends to `.tessera/moves`, in that order, and no Ledger
is written. One request is one invocation, and every Address is taken before any write (`tessr help fix confirm`).

### 14.5. `POST /v1/fix`

The request is `{"plan": bool, "paths": [<path>…]}`. `paths` holds repository paths, `[]` or absent for none.

The answer is `/v1/check`'s answer for the working tree with no list of findings (no `errors`, `ignored`, `unfinished`
or `debt`), and these fields:

- `"fix_plan"`, `{"diff", "planned", "not_planned", "shapes", "rewrites", "paths", "outside_left", "debt_left"}`. `diff`
  is the diff of every finding whose `next` names exactly one rewrite in the run's scope, and of an unfinished
  `E-CITE-FROM` holding the identity judge's one. `rewrites` holds one `{"location", "code", "rewrites", "planned",
  "outside"}` per finding holding a rewrite, each rewrite `{"path", "line", "column", "old", "new"}` (`tessr help fix`).
- `"plan"`, and `"written"`, the files written, empty on a plan.
- `"next"`, the `git add` of each file written and of each file whose change a rewrite follows and the index does not
  hold yet. It is null when the run wrote none.

Nothing is committed, staged or written to a Ledger.

### 14.6. `POST /v1/reset`, `POST /v1/purge`, `POST /v1/restore` and `POST /v1/clear`

`/v1/reset` takes `{"registry", "plan": bool, "include": [sha…], "floor"?, "unknown"?, "confirm"?, "digest"?}`. It
answers the plan, or the applied reset (UGD-18). The plan's `"read"`, as a purge's and a clear's, is the commit of the
Default branch it read. Its `"kept_by_path"` holds one `{"id", "number", "path"}` for each number that only its file's
path states. Its `"kept_twice"`, absent when there is none, holds one `{"id", "number", "path", "titles"}` for each
number that two histories gave under different titles at one path.

`/v1/purge` takes `{"registry" or "floor", "plan": bool, "forget_numbers": bool, "confirm"?, "digest"?, "forget"?}`. It
answers the plan (refs deleted, floor refs written, rows forgotten, digest), or the applied purge as read back
(UG-18.3).

`/v1/restore` takes `{"id" or "name", "plan": bool, "now"?: true, "confirm"?, "digest"?}`. It answers one of:

- the plan: the entry and its state, each name returned with its citations and what each was, the act undone, the
  successors removed, the Ledger head read, the digest, the configuration, `next`;
- with neither `plan` nor `now`, the plan with `"next": []` and `"drafted"`, the line it appended to `.tessera/moves`
  (UGD-3);
- with `now`, the applied restore (`ledger`, `entry`, `names`) (UG-18.4).

`/v1/clear` takes `{"plan": bool, "confirm"?, "digest"?}`. It answers the plan (its phase, the files, blocks, hooks and
refs each part removes, the digest), or the applied clear (what it removed, `undo`, its way back, and `next`) (UG-18.6).

### 14.7. `POST /v1/detect` and `POST /v1/declare`

`/v1/detect` takes `{"registries": [..], "plan": bool, "shape": bool, "answers"}`, `shape` optional, as `--shape`, and
`answers`, a terminal's answers so far, absent with no terminal. It answers the declaration diff and the per-registry
coverage (UGD-2), shaped in section 20, or `{"ask"}` while it has a question left (section 20.2).

`/v1/declare` takes `{"path", "key", "prefix", "title", "plan": bool, "debt", "fix", "history", "exclude", "answers"}`:

- `path` is relative to the repository root;
- each of `key`, `prefix` and `title` is null for its default;
- the four outcome lists are as given;
- `record`, `reused` and `candidates`, each optional, are what those options name;
- `answers` holds a terminal's answers so far, null with no terminal (`tessr help setup declare`);
- with `--global`, the body adds `"global": true` and `"column"`.

It answers `/v1/detect`'s answer for the Registry declared, without `deferred`, with `"declared": {"key", "prefix",
"title", "path"}` and `"next"`, the `next:` line's text, null on a plan.

### 14.8. `POST /v1/horizon`

The request is `{"commit", "plan": bool}`. The answer is `{"plan", "start", "from", "frees", "written", "next"}`: the
commit the Horizon moves to, the start it moves from (`null` when none was declared), the numbers it frees, whether it
wrote the configuration, and `next`, the commit that lands the move alone (UG-18.5).

### 14.9. `POST /v1/mint`

The request is `{"registry", "title", "also"?: [..], "provisional": bool, "aliases"?: [..], "in"?, "plan": bool}`.

- `aliases` and `in` on a Registry other than the global one are `E-CLI-USAGE`, or `E-MINT-REGISTRY` when the project
  declares no Global registry.
- `also` on the Global registry is `E-CLI-USAGE`: a declaration binds one name, with its aliases, to one number.
- `plan` is taken on every Registry. With `provisional` it is `E-CLI-USAGE`.

The answer is the Entry, with the file as `path` (UG-1.2). With `also`, the titles after `title` take the next numbers
of the same Registry in the order given, in the same Ledger commit, and the answer adds `"also"`, their Entries in that
order; a refusal of any one title refuses the request whole, and no number is granted. With `"plan": true` the request
is a read, and the answer is `{"plan": true, "id", "number", "path", "bytes", "fetch", "configuration"}`: the id the
next number would give and the bytes the file or the row would hold, with `"also"` holding `{"id", "number", "path",
"bytes"}` for each title of `also`. No number is granted.

An answer that gives a number, or its plan, here, in `/v1/adopt` and in `/v1/sync`, adds `"passed_over"` when it passes
over a number that a Ledger head this clone holds records (UGD-17.11): one `{"registry", "remote", "first", "last",
"head"}` for each run of numbers, `first` and `last` ids, `head` that head's commit id. Where that head records greater
numbers too, `"beyond"` lists them, one `{"first", "last"}` for each run. A number that a file's name holds is passed
over too: `{"registry", "first", "last", "paths"}`, `paths` each such file, in byte order.

For the Global registry's key (UG-12.1), the answer is `{"plan": false, "id", "number", "address", "path",
"provisional": false, "ledger", "names"}`. Each of `names` is `{"name", "citations", "files", "lines": [{"path", "line",
"column", "text", "first"}]}`, every Citation listed. Of the citations of one line, under any of the answer's names, the
first in column order has the line in `text`. Each other has `text` null and `"same_as"`, the `<line>:<column>` of that
one. So it is in each preview of `/v1/adopt` and `/v1/retire`. With `"plan": true` the request is a read, and the answer
is `{"plan": true, "registry", "path", "names", "configuration"}`.

### 14.10. `POST /v1/retire`

The request is `{"id", "reason", "by"?, "release"?, "force"?, "now"?, "plan"}`, or `{"name", "by", "plan", "release"?,
"now"?}`. Section 21 gives the answer.

Without `now` and `plan`, the act's answer adds `"drafted"`, the lines it appended to `.tessera/moves`, and no Ledger is
written (UGD-3).

### 14.11. `POST /v1/fetch`

The request is `{"plan": bool, "rebuild"?: true}`. The answer is the plan or the fetch (`tessr help system fetch`).

In Local mode, which has nothing to fetch, the answer is `{"mode": "local"}`. With `"rebuild": true`, the answer starts
with `"marks": [{"registry", "ledger", "counter"}]` and `"lost"`, the marks written (UG-17.6).

## 15. The effect endpoints

### 15.1. `POST /v1/sync`

The request is `{"plan": bool, "digest"?}`. Section 19 gives the answer.

### 15.2. `POST /v1/init`

For `tessr init`, the request is `{"preset": <name> | null, "plan": <bool>, "defaults": <bool>, "answers": [<string>…] |
null}`. `plan` and `defaults` are false and `answers` is null when absent. Any other value is refused `E-CLI-USAGE`.

For `tessr setup agents`, the request is `{"agents": true, "plan": <bool>, "edit": [<path>…], "leave": [<path>…]}`.
`plan` is false and the lists are empty when absent. Any other value is refused `E-CLI-USAGE`.

Section 20 gives both answers.

### 15.3. `POST /v1/converge`

The request is `{"plan": bool, "new_ledger"?: [<key>…]}`, `new_ledger` the keys `--new-ledger` names. The
answer is `{"plan", "actions"}`, the ordered action list, planned or applied. Each
action is `{"action", "registry"}` with its target, `"path"` or `"ref"`, and the `merge-union` actions come last
(UGD-15).

A plan adds `"configuration"`. An applied convergence adds `"next"`: the commit of `.gitattributes` while it is not
committed as written, else null.

With `"asks": true`, a refusal `E-ALLOC-ABSENT` adds `"question"`, `"ledgers"`, the keys it asks about, and `"history"`,
the lines to show before the question, when the first number follows one that the history alone bears (UGD-17.7). The same
request with `"answered"`, those keys, starts their ledgers.

### 15.4. `POST /v1/relink`

The request is `{"id", "path", "now"?: true}`. The answer is `{"id", "path", "previous", "line"}`. `"line"` is the
`relink` line it appends to `.tessera/moves`, and no Ledger is written (UG-9.2).

With `now`, the request appends no line. The Locator is recorded in one Ledger commit, and the answer carries
`"recorded": true` (UGD-3).

### 15.5. `POST /v1/index`

The request is `{"rebuild": true}`. The answer is `{"rebuilt": true}`.

### 15.6. `POST /v1/hooks`

The request is `{}`. The answer is `{"hooks": [{"path", "changed"}, …], "foreign"?}`: the `pre-commit` hook, then the
`pre-merge-commit` hook, the `post-merge` hook, then the `post-rewrite` hook; and `fetch`, `{"remote", "wrote",
"removed", "kept"}`, the lines of `remote.<R>.fetch` it wrote (UGD-17). A hook Tessera did not write that runs its own
command is listed `"changed": false`.

Four more fields are each present only when there is one such hook (UGD-7.3):

- `"foreign"`, the paths of the hooks it kept and does not recognise as running their own command;
- `"lost"`, `[{"path", "line", "runs"}]`, those of them holding a line that runs the hook's command, or in a
  `pre-merge-commit` hook `tessr system pre-commit`, but is not the hook's first command in an exact form: `line` its
  1-based number and `runs` the command it runs. The door prints the notice from these fields and never reads the hook
  again;
- `"stops"`, the same three fields, for a `post-merge` or `post-rewrite` hook whose line ends in `|| exit $?` with
  commands below it;
- `"crlf"`, those whose lines end in CR LF.

### 15.7. `POST /v1/draft` and `POST /v1/draft/stop`

`/v1/draft` takes `{}`. It answers `{"written": [path…], "drafting": true, "already", "next"}`. `written` holds the
paths it wrote: `.tessera/moves` with the line `drafting` at its head, and `.tessera/.gitattributes` when it created the
file. It holds none when the line stood there already (UGD-3).

`/v1/draft/stop` takes `{"plan": bool, "digest"?: <hex>}`. It answers one of (UGD-3):

- `{"sync", "written": [path…], "deleted": [path…], "drafting": false, "already", "committed",
  "policy", "branch"}`: `"sync"` is the answer of `POST
  /v1/sync` the validation ran, followed by the paths the deletion of the line `drafting` wrote or deleted;
- with `plan`, `{"sync", "drafting": true, "already": false}`, `"sync"` its plan, marked `"drafting"` (section 19.3);
- with no line, `{"written": [], "deleted": [], "drafting": false, "already": true}`.

### 15.8. `POST /v1/door`

The request is `{"door": "mcp", "state": "open" | "closed"}`. The answer is the new door state (UG-6.5).

### 15.9. `POST /v1/shutdown`

The request is `{}`. The answer is `{}` after the queue drains. The engine accepts it with the `Host` and the key's
proof, whatever the client's API or build.

### 15.10. `POST /v1/identity`

The request is `{}`. The answer is `{"identity", "created"}`: the repository's fingerprint, and whether this request
created it.

The fingerprint is the id of a commit with no parent, whose tree holds one file of 32 random bytes written in
hexadecimal. It lives at `refs/tessera/identity` on the remote, or in the clone in Local mode. The first request
creates it, and a request that loses the race to create it answers the one the remote holds. `tessr system fetch`
and `tessr sync` fetch it with the ledgers, to `refs/tessera/fetched-identity/<remote>`, and a Scope's fetch brings
the Scope's own. No other command writes, moves or deletes the ref: a Ledger reset, a purge and `tessr setup clear`
keep it.

While you draft, the request creates none: it is refused `E-DRAFT-SHARED` where the repository has none, and answers
the fingerprint where it has one. A ref that names anything but such a commit is refused `E-ALLOC-REMOTE` and left as
it is.

## 16. `/v1/check`: further fields, and the answer

### 16.1. Further request fields

Each field is refused `E-CLI-USAGE` where the table says.

| Field | Adds | Refused with |
|---|---|---|
| `"overlay"` | open buffers judged in place of their files; `/v1/brief` takes it too. Of the working tree with `"changed": true`, each overlaid path is judged as a changed path, whether or not it differs from the base (the LSP door's diagnostics, UGD-5) | |
| `"units"` | `ranges`, one per error in `errors` order, `{"path", "line", "start", "end"}` in the unit, or null for an error located in no file: the whole Citation or zero-padded lookalike an error is located at, else a zero-width range at its location | `bounds` |
| `"propose": {"path", "text"}` | judges the working tree with that one file's proposed text in place, as `check --propose` does (UGD-14) | `overlay`, a `tree` other than `worktree`, `changed` false |
| `"was": [<commit>…]` | judges the commits of the tree that a rebase, an amend or a squash rewrote with what those old tips held, each read alone, as `check --was` does (UGD-8.3); `/v1/fix` and `/v1/renumber` take it too | a commit the clone does not hold, or that shares no history with `HEAD`; `changed` true; `propose` |

Ranges are `{"line"` (1-based)`, "start", "end"}` in `units`: `utf-16`, the default, or `utf-32`.

### 16.2. The answer

The answer is `{"coordinate", "configuration", "ledgers", "fetched", "errors", "arms_run", "exit",
"baseline_candidate"}`, the fields `tessr check --json` prints (UGD-7.2). Its status is 200 whatever its verdict. The
verdict is `exit`.

`fetched` is `"run"` after the run's lazy fetch of the ledgers, `"stated"` under `"fetched": true`, `"earlier"` where an
earlier fetch answers for a Ledger that the view lacks, else `null`.

`baseline_candidate` is the commit judged when it would pass as an identity baseline, else `null` (UGD-7.1).

`history` (UGD-8.2), `projected` (UGD-7.1), `baselines` (UGD-14), `untracked_judged` (UGD-7.2) and `directives`
(UGD-7.2) are among those fields when they apply. The answer also carries:

| Field | Present when |
|---|---|
| `"files"` | the request asked for it: the number of files the findings are located in. `"paths"` comes with it, the path of each finding in `errors` order |
| `"moves": {"count"}` | lines of `.tessera/moves` wait for `tessr sync`, in the working tree or the staged tree |
| `"old_lines": [{"line", "id", "path", "at"}]` | the tree's `.tessera/moves` holds a `relink` line that counts for nothing (UGD-9.3.7): its line number, its Entry, its path, and `at`, the path where the Entry is, or `null` for an Entry that is at none |
| `"lines_again": [{"line", "id", "path"}]` | `relink` lines of the tree's `.tessera/moves`, each to a path that the Ledger had for its Entry before, answer a whole exchange or turn of names (UGD-9.3.7) |
| `"sync": {"count"}` | `--tree staged` prints the sync notice |
| `"branch"` and `"unfollowed": [{"id", "path", "held"?}]` | `check` prints a move notice (UG-9.2): the branch `HEAD` names, and the notice's entries in the order of their Registry's prefix then number, with `"held": true` where the Default branch still holds a file at `path`; then one `{"address", "location", "kind", "line"}` per Citation the branch's landing breaks, the line `sync` writes for it (UGD-8.3.4), in the order of the Address, then of the location |
| `"default_branch"` | an item of `"unfollowed"` holds `"held"`: the Default branch's name, which the notice prints |
| `"retitled": [{"id", "path", "was", "title", "of"?, "on"?, "next"?}]` | `check` prints the title notice (UGD-9.1): `was` the title before; `of` the Entry whose title it now is (UGD-9.3.7); `on` the Default branch's name, where `was` is a title it holds or held; `next` where the notice has a `next:` |
| `"drafts": {"branch", "count", "acts"}` | `--tree staged` on a branch other than the default prints the draft notice (UGD-7.1); `acts` is the drafted acts it counts (UGD-3) |
| `"ignored"` beside `errors`, and `"ignore_list"` (`"tree"` or `"intersection"`) | the Judged tree or the Default branch holds `.tessera/ignore.toml` (UGD-7.3) |
| `"held_shapes"` | a staged tree's shape notice prints (UGD-7.1) |
| `"untracked_links"` | C5 left a link unjudged under `links.untracked` (UGD-7.2) |
| `"unfinished"` | the working tree holds an unfinished finding: its unfinished findings, each as an error (UGD-7.2) |
| `"repair": {"code", "key", "next"}` | the Default branch's configuration is refused and the Judged tree's own repairs it: the notice `notice[config]` prints (UGD-7.3) |
| `"first": {"next", "branch"?}` | the Judged tree declares the first configuration: the other `notice[config]` (UGD-7.3). `branch` is the Default branch's name, only where `next` says `the branch named above` in its place |
| `"rewritten"` | a work that git wrote again has something to say beside its findings (section 16.3) |

### 16.3. `"rewritten"`, and `POST /v1/rewritten`

`"rewritten"` holds what `check` prints beside its findings once it is told an old tip (UGD-8.3), each field present
only when it applies:

| Field | What it holds |
|---|---|
| `"whole"` | `"stage"` for a squash not yet committed, else `"commit"`: each choice takes several lines |
| `"alike": [{"path", "lines", "was", "squash", "several", "back", "files"}]` | the lines not judged: their file and numbers, the old tips, whether a squash brought them, whether the old work cites several sections on them, whether one is back as an earlier old commit wrote it, and the files to compare |
| `"right": [{"location", "address", "title", "was", "word"}]` | the right lines that every later check refuses, with the title they name, the old tip, and `word`: `rebase`, `amend` or `rewrite` |
| `"left": [{"location", "address", "meaning", "now", "was", "next"}]` | the lines a commit writes again after a `git reset`, with the title each cited, the title it cites now, and its choice |
| `"unread": {"cause", "was"}` | what stopped the reading of the commits a `git reset` left, and the last of them, null where the reflog did not give it |
| `"kept": [{"was", "lines"}]` | per old tip, how many lines of a squash are kept as written |
| `"absent": [<commit>…]` | the commits a squash lists that the clone does not hold |
| `"works"` | how many heads a squash has, where they are more than 32 and none is judged |
| `"positions": [<address>…]` | the Addresses that hold by a position in a list, named by a finding or cited by lines alike not judged |
| `"unproved": [<address>…]` | those of `positions` that the lines alike cite |

`POST /v1/rewritten` takes `{"was": [<commit>…], "rewrite"}`, `rewrite` being `"rebase"`, `"amend"` or
`"squash"`. It judges `HEAD`, or for `"squash"` the staged tree. The answer is `{"judged", "errors", "exit", "once"?,
"rewritten"?}`:

- `errors` holds the findings that `/v1/check` does not give for that tree when it is told nothing. When `judged` is
  `false`, it holds what stopped the judgement.
- `once` is `true` when one of them stands where no later check finds anything.
- An empty `was`, a commit the clone does not hold, or one that shares no history with `HEAD`, is refused `E-CLI-USAGE`.

## 17. `/v1/brief` with `"list"`

`"list"` names one list of the long brief. The answer is the long brief's `coordinate`, its `node` holding its line's
fields (`address`, `title`, `registry`, `registry_title`, `path`, `lines`, `state`), and that one list:

| `"list"` | The list, and its field |
|---|---|
| `"coverage.case_variants"`, `"coverage.equal_titles"` | the coverage list, under `coverage` as the long brief gives it |
| `"cites"` | what the node cites, under `cites` |
| `"cited_by"`, `"outside_policy"` | the citers within the cited Entry's Cite-from policy (the registries it may be cited from, UG-14.4), or outside it, flat under that field, each Citer carrying `cited`, the Address it cites |
| `"across.citers"`, `"across.bindings"` | what other parts of a merged knowledge base add about the node (ADR-38.2.5), under `across`; empty where no other part is served, over a clone among them |

A neighbour list (`cites`, `cited_by`, `outside_policy`) without `bounds` is answered by pages of 100 items from
`offset`, 0 by default. The answer adds `configuration`, `ledger_digest` and `fetched`, and `page`, `{"field", "total",
"offset", "next_offset"}`, where `next_offset` is `null` on the last page. That is the page `tessr brief <address>
--list <list> [--offset n]` prints (UG-4.2).

With `bounds`, every list is cut as any bounded list is (UGD-6).

`"list"` is refused `E-CLI-USAGE` with `"short": true`, or with any other value.

## 18. `/v1/adopt`'s answer

The answer is `{"plan", "registries": [{"registry", "ledger", "adopted": [{"id", "number", "path", "at"?, "above_view"?,
"dated"?}]}], "next"?}`. A File registry's row is reported as `<file>#<key>`.

- `"at": "creation"` marks a row the invocation's Ledger creation records. Those rows are listed first.
- `"skipped"`, one `{"from", "to"}` per run of numbers the adoption moves the counter past, two ids, is on a Registry
  that has one.
- `"dated": true` marks an assignment whose name is led by a date, which states no number.
- On a plan, `"above_view"` holds the view's counter, on an assignment stating a number above it. `next`, the fetch, is
  present only then.
- On a plan, `"leave"`, one `{"path", "line", "cites", "epoch", "to", "renumber"}` per line of a file it adopts that
  cites a released id, and `"renumber"`, the `tessr fix renumber … --plan` that rewrites them, present only when it
  gives a released id's last document a number (UGD-18).
- `"unjudged": true` marks the commit hook's adoption of a commit that holds no configuration while none has landed. The
  hook passes it with nothing printed (UGD-7.3).

`tessr help adopt` describes these cases from the command's side.

When every path is `<declaring file>#<name>` (UG-12), the answer is `{"plan", "registries": [], "names": [{"path",
"row", "id", "number", "names", "ledger"?}]}`, one item per row. `id` and `number` are `null` on a plan granting the
next number. `ledger` is the binding's commit.

With `"provisional": true`, the request appends one `adopt` line per path to `.tessera/moves`, in the order given. The
answer is `{"provisional": true, "lines": [..]}`, and no Ledger is written (UGD-3).

With `staged_if_policy`, the answer is the same with `"policy"`, and no Registry when the policy is off. It adds
`"withheld"`, the candidates the commit hook does not adopt and why, when there is one (UGD-7.3).

## 19. `/v1/sync`'s answer

`/v1/sync` is a side effect whatever its body (section 6). So a plan waits in the engine's queue behind the writes sent
before it.

### 19.1. An applied sync

The answer is `{"mappings": [{"provisional", "adopt", "id", "number", "path", "rewritten", "links", "days"}], "stale":
[{"path", "line", "column", "from", "to"}], "relinks": [{"id", "path"}], "landing": [{"address", "location", "kind",
"line"}], "moves", "removed", "acts": [{"registry",
"line"}], "refused", "deleted_lines": [{"id", "path"} | {"line"}], "next", "fetch", "configuration"}`. It adds `"known":
[{"adopt", "id", "path"}]` when the tree drafts an adoption that a clone validated before, and `"waiting": ["<id>"]` when
a move waits.

| Field | Holds |
|---|---|
| `"mappings"` | each draft (`"adopt"` null) and each `adopt` line (`"provisional"` null) granted, registries in key order, each in grant order, with the files whose citations it rewrote and the links it rewrote |
| `"known"` | each drafted adoption whose document was given its number before, with that number; its line is deleted and nothing is granted |
| `"stale"` | each stale Citation rewritten, after the mappings |
| `"relinks"` | the `relink` lines sync writes on a branch (UGD-9) |
| `"landing"` | the `confirm` and `section` lines sync writes on a branch for its landing, one per Citation that needs one, `"location"` its citing line and `"kind"` `confirm` or `section` (UGD-8.3.4) |
| `"moves"` | `[{"id", "from", "to"}]`, the moves and the `relink` lines of the Default branch it records |
| `"waiting"` | the ids of the entries whose move on the Default branch is not recorded and waits for a file name in UTF-8; absent when there is none |
| `"acts"` | the drafted acts of the Default branch it recorded, in order (UGD-3) |
| `"refused"` | the findings that kept a Registry's acts unrecorded, as the plan's |
| `"deleted_lines"` | the recorded `relink` lines it deleted from the working tree; a `{"line"}` item is a drafted line it deleted, then inert |
| `"next"` | the commit and landing of every path the sync wrote, else null (UGD-3) |
| `"fetch"` | the fetch sync makes first, as `POST /v1/fetch` answers it without its `configuration`; `null` in Local mode |
| `"configuration"` | the configuration sync read after the fetch |

### 19.2. A planned sync

With `"plan": true`, nothing is written. The answer lists every write of the apply: `{"grants": [{"draft" | "adopt",
"id", "path"}], "gaps": [{"registry", "prefix", "from", "to"}], "relinks", "landing", "acts", "refused", "moves",
"removed", "deleted_lines", "rewrites", "days": [{"draft", "name", "day", "path", "line"}], "links", "stale", "heads",
"above": [{"registry", "path", "count"}], "claim", "digest", "fetch", "configuration"}`. It adds `"bound": [{"path",
"row", "id", "number", "names": [{"name"}]}]` when it would bind a name, and `"known"` and `"waiting"`, as an applied sync does.

| Field | Holds |
|---|---|
| `"refused"` | the findings of the Default branch's drafted lines that keep a Registry's acts from being recorded |
| `"digest"` | the digest of the plan and of every Ledger head read. A `"digest"` in a request applies that plan, and is refused `E-SYNC-MOVED` once it differs (UGD-3) |
| `"moves"`, `"removed"` | the Ledger records the apply would write |
| `"days"` | the empty `granted` fields of drafts the apply fills with their grant day (UGD-14) |
| `"above"` | the numbers the Default branch states above the ledgers just fetched, by Registry in key order (UG-10.2) |
| `"claim"` | the command that claims them, the fetched commit made present first where the checkout does not hold it; null when `"above"` is empty |
| `"gaps"` | the numbers a stated number makes sync skip |
| `"path"` | the path after the sync |
| `"heads"` | one key per Registry granted in, its Ledger head or null (UGD-3) |
| `"bound"` | each drafted name the apply would bind, with the id it would get; in a tree that drafts, first the successor of each drafted rename, `"path"` and `"row"` those of its line of `.tessera/moves` (UGD-3) |

### 19.3. In a tree that drafts

In a tree whose `.tessera/moves` holds the line `drafting`, `/v1/sync` answers the plan whatever `"plan"` says. The plan
carries `"drafting": {"line", "policy", "branch"}`, `branch` the Default branch, and its `"next"` is the validation by
its digest. A `"digest"` in the request is refused `E-DRAFT-SHARED` (UGD-3).

## 20. `/v1/init`'s and `/v1/detect`'s answers

### 20.1. `tessr init`: the chain of steps

The answer is `{"steps": [{"step", "answer"}…]}`, the steps of the chain that ran, in order: `draft`, `validate`,
`converge`, `hooks`. Each `answer` is the one its own endpoint gives. `tessr help init` describes the chain from the
command's side.

The status is 200 whatever step stops the chain, since the steps before it made their changes. The verdict is `exit`.

A step that refuses ends the chain. The answer then adds `"refused"`, that step's name, and its `"error"` and `"exit"`.
It carries no `"next"`: the error's is the one to run. A draft refused `E-INIT-EMPTY` adds `"proposals"`, the folders it
did not declare.

Otherwise the answer adds `"next"`, the `next:` the text prints last. It is the first of these that applies:

1. the draft's `next`, when the draft ends the chain;
2. after `hooks`, the convergence's `next` when it names one (UGD-15);
3. `"tessr setup agents"`, when none of the files that command manages exists, or one that exists differs from what this
   build writes for the working tree's configuration, or that configuration does not validate;
4. `null`, which means the set-up is complete.

### 20.2. `tessr init`: the draft step

With a `.tessera/registries.toml` in the working tree, the draft's answer is `{"drafted": false, "path"}`, and the chain
goes on.

With none, the draft is decided by `answers`, those a terminal gave so far in the order of the questions, or by every
default under `plan` or `defaults`. With none of the three, the draft step refuses `E-INIT-ASK` and nothing is written.

While the answers given are fewer than the questions, or the last one is refused, the answer is `{"steps": [], "ask":
{"prompt", "answered", "refused"}}`: the next question with its default in brackets, the count of answers that stand
(the client drops those after them), and the refused answer's reason or null.

Three draft answers end the chain, a draft written once the step `hooks` has run:

- a draft written, `{"drafted": true, "files", "preset", "remote", "default_branch", "proposals", "next"}`;
- under `plan`, `{"drafted": false, "plan": true, …, "draft", "next": null}`, where `draft` is the bytes the file would
  hold, written nowhere;
- when every answer declines, `{"drafted": false, …, "nothing_declared": true, "next"}`.

`preset` is null without `--preset`.

`one_document` lists the folders that hold one numbered document each and that the draft does not propose (UGD-2.5),
absent when there is none.

### 20.3. `tessr init`: the proposals

`proposals` lists, in this order:

1. Each folder the draft declares or holds, in the order of the answers.
   - A declared folder is its `/v1/detect` report without `form_next`, `kind` and `shape`, with `"declared": true` and `"check_links"`, the value its table declares. Beside a preset's registries it
     also has `"drafted": "added"`, or `"drafted": "moved"` with `"from"`, the folder the preset named.
   - A folder whose key is held is `{"path", "registry", "declared": false, "reason", "file_name": null, "template":
     null, "files"}`, `reason` saying what holds it.
2. Each numbered folder it does not recognise and does not declare: `{"path", "registry", "declared": false, "reason":
   "numbered", "numbered", "command"}`, where `command` is the `tessr setup declare` that declares it. When its titles
   number a drafted prefix a second time, the item is `{"path", "registry", "declared": false, "reason":
   "second-numbering", "numbered", "prefix", "at", "exclude"}`, where `exclude` is the pattern that excludes it from the
   Citation scope.
3. Each Registry the draft declares at a folder that holds no markdown file, with `"files": []`.

### 20.4. `tessr setup agents`

The answer is `{"files": [{"path", "changed", "left"?}], "load", "mcp", "default_branch", "next"}`. `"left": true` marks
a file answered `leave`. With no answer for a file it asks about, the request is refused `E-AGENTS-ASK`.

Under `plan`, the answer is `{"plan": true, "files", "questions": [{"path", "diff", "prompt"}], "load", "mcp",
"default_branch", "next": null}`, and nothing is written.

| Field | Holds |
|---|---|
| `files` | the files it manages: every one when none exists, else only those that exist, so a file you removed is never written back. Each is `changed` when this run rewrote it. `files` always ends with `.tessera/registries.toml`, whose `changed` is true only when the `[mcp]` table was written |
| `load` | the commands that load the plugin (UG-6.2) |
| `mcp` | `written`, `declared`, `withheld` or `deferred` (UG-6.1) |
| `default_branch` | the Default branch the `[mcp]` line and the `next` name |
| `next` | the command committing every file it manages that is not committed as written and landing that commit, the landing alone once they are committed and the Default branch holds them otherwise, null when it holds them all |

### 20.5. `/v1/detect`'s answer

The answer is `{"plan", "diff", "written", "deferred": [{"key", "value", "shown"}], "next", "registries": [{"registry",
"path", "declared", "template", "file_name", "files": [{"path", "outcome", "id", "stated"}], "exclude",
"declared_exclude", "document", "declared_document", "rules": [{…rule, "matched", "unmatched", "unlabelled"}],
"dropped", "held_rule", "duplicates", "not_proposed", "names", "no_entry", "kind", "shape", "form_next"}]}`.

A File registry's item is `{"registry", "path", "kind": "file", "shape"}`.

`shape` is the shape's coverage (UG-14.1): `{"proposed", "not_proposed", "declared", "entries", "longest", "sections",
"unordered", "refused", "rules", "most"}`. It is there only under `"shape": true`.

`diff` covers the configuration file. When a proposal mixed on its own is written part by part (`tessr help setup
detect`), `diff` covers the part written, and:

- `deferred` lists each key of the later parts, with its value as the proposal writes it, `null` for a key it removes,
  and `shown` as its `would also propose` line prints it;
- `next` lands the written part and runs the same detect again.

Otherwise `deferred` is `[]` and `next` is `null`.

| Field | Values |
|---|---|
| `outcome` | `numbered`, `not-numbered`, `refused`, `excluded`: a file the proposed `exclude` covers, its `id` and `stated` `null`, or `date`: a file whose name is led by a date, which no template numbers (UGD-2), its `id` and `stated` `null` |
| `unlabelled` | under a proposed `unlabelled = "default"`, the nodes of the rule's kind no rule labels, which keep their default Address, else `null` |
| `held_rule` | the heading rule holding the Entry's id that detection found and does not propose (UGD-2), `{…rule, "matched", "reason"}`, `reason` naming the first heading that bars it as `<path>:<line> …`, else `null` |
| `duplicates` | each number two files or more state that no Ledger row holds (UGD-2), in the order of the ids, `{"id", "paths", "redirects": [{"path", "to"}]}`: `paths` its files, `redirects` each of them that is a redirect to another, `to`, in the order of `paths`, `[]` when none is; and `"record"`, the file its owner named the record, when one is named |
| `not_proposed` | why no shape is proposed although the entries hold fields or sections, such as `two sections share the title "Rules"`, else `null` |
| `stated` | `{"template", "number"}` for a file the proposed template does not number whose name another candidate template numbers (UGD-2), else `null` |
| `names` | the files whose names hold a number that the template does not read (UGD-2.4), absent when there is none: `{"template", "files": [{"path", "holds"}], "twice", "take", "line"}`, `twice` the files of a number that two of them would get, `take` the `{"key", "value"}` that takes the numbers, `null` where nobody is asked, `line` the `names:` line |
| `no_entry` | the files that hold a number and get no Entry (UGD-2.5), absent when there is none: `{"files": [{"path", "holds", "reason"}], "line"}`, `reason` one of `markdown`, `naming` and `excluded` |
| `form_next` | the `next:` text (UGD-2) when the Default branch declares the Registry with a Document form (how its documents are addressed, UG-8) other than the proposed one, else `null` |

A Registry's report names its `next:` line after the part of the output that the line ends: `form_next` ends the Document
form's lines. It holds the text the line prints after `next: `, or `null` when the line is not printed. The answer's own `next` lands the written part of a proposal, and no Registry's report holds
it.

## 21. `/v1/retire`'s answer, and bounded answers

### 21.1. `/v1/retire`'s answer

| Request | Answer |
|---|---|
| `{"id", "reason", "by"?, "release"?, "force"?, "plan"}` | `{"id", "state", "reason"}`; with `"by"`, the successor's Address, when it names one; `"replaces"`, the successor a correction replaces; `"unchanged": true` when the successor named is the one recorded; for a Global entry, `"names"`, the preview of each name it retires; with `"release": true`, `"releases"`, one release plan per name it releases, in the names record's order, each shaped as `release` below with its `"name"`, and `"ledger"`, the commit. With `"plan": true`, a read that writes nothing (UG-9.3), the same with `"plan": true`, `"retiring"` (true when the Entry is active, so the act retires it, false when it only records a successor), `"title"`, `"by_title"` and `"replaces_title"` (each Entry's title, or null), and `"configuration"`, and no `"ledger"` |
| `{"name", "by", "plan", "release"?}` (`retire --name`, UG-12.4) | `{"plan", "registry", "id", "name", "by", "names", "release"?, "ledger"?}`: `names` the preview of the retired name, then of the successor it binds (empty for the release of a name already retired); `release`, with `"release": true`, the release's plan: the preview of the name with each line's `becomes`, `[{"name", "address", "span", "line", "column", "verdict"}]` (`verdict` `resolves`, `E-CITE-NAME-RETIRED`, `history` or `unbound`, empty for plain words), and `next`; `ledger` the commit. With `"plan": true`, a read, carrying `configuration` in place of `ledger` |

A plan's `configuration`, under either body, is the object `check --tree worktree` carries (UGD-7.1), the configuration
it was computed with. A plan whose act would be refused can add `"refusal"`, that refusal, and `"exit"`, its exit
status.

A body is refused `E-CLI-USAGE` when it carries `"release": true` with any of:

- `"by"` beside `"name"`;
- `"by"` beside the `"id"` of a Global entry already retired, since its first successor and its release are two acts
  (UG-12.4);
- the `"id"` of an Entry of a Registry other than the global one.

### 21.2. Bounded answers

`resolve`, `cites`, `citers`, `brief` and `check` take the optional request field `bounds`. `cites`, `citers` and
`check`, the endpoints with one bounded list, also take `offset`. `brief` takes `offset` with `list` naming the one list
its answer then holds. `list`, `registry` and `kinds` take `bounds`, and `list` and `registry` take `offset` (UGD-6).

Without `bounds`, every response is byte-identical to the unbounded one.

1. The size cut is greedy (UGD-6): it fills the list in order, and keeps no search for a longer prefix that encodes
   smaller.
2. `offset` is refused `E-CLI-USAGE` on `resolve`, on `brief` without `list`, and on any request without `bounds` except
   `list`, `registry` and `brief` with a neighbour list (the CLI's `--offset`). `brief`'s `list` names the one list an
   offset reads.
3. A bounded `check` with `units` is refused `E-CLI-USAGE`: the `units` ranges list follows `errors` one for one.
4. `cites` items keep the brief's `code` field: one item shape for one relation.
5. The Truncation record, the part of a bounded answer that says what was cut (UGD-6), names the brief's citers
   `cited_by`, the field it bounds.

## 22. Durations, and the lines of the engine log

### 22.1. How a duration is written

A duration is a number of seconds, rounded down to an integer n, written by the first row that applies. A second part
that is zero is left out, and each unit follows a space.

| n | Written as | Examples |
|---|---|---|
| under 60 | `<n> s` | 0 is `0 s`, 38 is `38 s` |
| under 3,600 | minutes, then seconds | 90 is `1 min 30 s`, 302 is `5 min 2 s`, 600 is `10 min` |
| under 86,400 | hours, then minutes; the seconds dropped | 8,040 is `2 h 14 min` |
| 86,400 or more | days, then hours; the minutes and seconds dropped | 86,400 is `1 d`, 273,600 is `3 d 4 h` |

### 22.2. The lines

After the time (UG-21.3), each line names the engine and its pid, `tessr engine <pid>:`. A count of 1 takes the singular
(`1 worker for 1 CPU`, `1 connection refused meanwhile`).

| When | Line |
|---|---|
| The engine starts | `serving at most <N> connections (descriptor budget <budget>, <w> workers for <c> CPUs)` |
| On Windows, after the line above, and again once a git that no longer started is found anew | `a clone subcommand starts git by its own binary`, where the `git.exe` that `PATH` names is one of Git for Windows' two launchers, else `a clone subcommand starts git by the file that PATH names` (ADR-29.2.3); one line for each such `git.exe`, however many environments find it. It names neither file |
| It stops when idle | `stopping, idle for <n> seconds`, `<n>` whole seconds, not a duration |
| A client asks it to stop | `stopping, asked by a client of build <digest>; this engine is of build <digest>, the package on disk of build <digest>`: a client whose build is neither of the two is another install, or a client older than its package |
| A start lost the lock to another engine | `tessr engine: another engine already serves this clone`, with no pid: not a failure of any request |
| A start refused an engine setting in the environment (UG-19.1) | the refusal on one line, its lines joined by a space, `tessr: error[E-CONFIG-ENV]: …`, with no pid; the engine does not start |
| The clone's `$GIT_DIR` no longer names the directory the engine started in (section 3) | `<git dir> no longer names the directory this engine started in; stopping`, then `stopping, <git dir> no longer names its directory` |
| The OS first refuses an `accept` | `out of <descriptors\|threads\|processes> (<error name>; open-file limit <soft>, hard <hard>; <n> threads); accepting again every 100 ms`; on Windows, where no open-file limit is read, the parenthesis names the error and the thread count; an infinite limit is written `unlimited` |
| An `accept` next succeeds | `accepting again after <s> s, <n> connections refused meanwhile` |
| Shortages that began within 60 s of the last line about one | `<k> more shortages in the last <t> s, <n> connections refused in them (out of <descriptors\|threads\|processes>, ...)`, naming each resource it was short of, in that order |
| A client closed its connection before its answer was written | `a client closed its connection before the <status> answer to <method> <path> was written (<error name>)`, an unrouted path written `another path` |
| A request's body was not read whole | `the body of a request to <method> <path> was not read whole (<error name>); it was not served`, the error name the error's own (`ECONNRESET`), else its type's (`TimeoutError`), or `EOF` for a body that ends short |
| Unadmitted connections were closed | `<n> unadmitted connections closed in the last 60 s (<d> past the head deadline, <s> over the head size, <e> given way, <v> gone before their refusal, <x> at the stop)` |

The start line reads the descriptor budget, `descriptor budget 1024` at most, whatever the limit above it. A line about
a shortage names the limit as read (`open-file limit 1048576`, or `open-file limit unlimited`).

### 22.3. How often the engine writes them

The engine writes the shortage lines and the count of unadmitted connections at most once a minute each, while their
count is not zero. Every closure and every shortage is counted once.

Two lines about a shortage are never less than 60 s apart, except an accepting-again line after its own out-of line. So
a flood of connections adds at most three lines to the log in any 60 s.

### 22.4. The lines of one run

From a start to a stop asked by a client of another build:

<!-- replay: not run: an engine's log, whose times and pid are its run's, stopped by a client of another build, which the replay's one build is not -->

```
2026-11-18T11:54:02.259Z tessr engine 2184901: serving at most 896 connections (descriptor budget 1024, 8 workers for 8 CPUs)
2026-11-18T11:54:02.290Z tessr engine 2184901: stopping, asked by a client of build 9103550b252dc7de86fbe32d6a062e7bb98549416950e92c90e16669854e53bb; this engine is of build 4a87c0ec6766cbecdf566a5068345ca45ac06cfdecde6cb9e804fbea0c048e10, the package on disk of build 4a87c0ec6766cbecdf566a5068345ca45ac06cfdecde6cb9e804fbea0c048e10
```
