# UG-21 — The engine's protocol

Read this chapter when you write a door, a script or another client that speaks to the Tessera engine directly. Every
client `tessr` ships speaks the protocol for you: the command line, the commit hook, the language server, the MCP door
and the Prompt hint. A script is usually better served by `tessr <command> --json`, which prints the engine's answer
unchanged.

In depth: UGD-21 (every header, endpoint, limit and log line).

## 1. Transport

The engine serves HTTP on `127.0.0.1`, on an ephemeral port. When it starts it writes `$GIT_DIR/tessera/engine.json`,
readable by the engine's account only:

| Field | Value |
|---|---|
| `port` | the engine's port on `127.0.0.1` |
| `key` | a random key of 256 bits, drawn at each start. No client and no engine ever sends it |
| `pid` | the engine's pid |
| `api`, `engine_version` | the engine's API version and version |
| `build` | the engine's build digest |
| `answer_seconds` | the engine's answer bound |

The key keeps out every other account of the machine, and web pages. It does not separate the processes of one account,
nor guard against an account that can write the clone. In a clone that root trusts, such an account has root's rights
(UG-19.1).

A client sends a nonce, its git directory, its proof, its build and its API version as headers,
with a JSON body. A door also names itself: `mcp` from the MCP door, `hint` from the Prompt hint.

## 2. Requests

Each command maps to one request, such as `POST /v1/resolve`, `POST /v1/brief`, `POST /v1/check`, `POST /v1/list` and
`GET /v1/kinds`, the reads the MCP door serves, or `GET /v1/engine` for the engine's status. Every response carries
the coordinate it describes and the engine's version.

## 3. The engine's files

In `$GIT_DIR/tessera/`:

| File | What it is |
|---|---|
| `engine.lock` | an OS file lock that makes the engine exclusive |
| `engine.json` | the table above |
| `engine.log` | everything the engine writes, each stop's cause among it. Nothing rotates it |

Every line of the log starts with the UTC time it was written, to the millisecond.
