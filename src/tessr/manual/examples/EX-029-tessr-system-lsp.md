# EX-29 — tessr system lsp

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
```

## 2. Serve one session read from a file, the answers written to another

An editor starts the server and speaks the Language Server Protocol to it on standard input and output: nobody types
this command. Here a file holds one whole session, three framed messages: `initialize`, `shutdown` and `exit`. The
server writes its answers to the first two into `answers.lsp`, then exits 0.

```sh
printf 'Content-Length: 58\r\n\r\n{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' > session.lsp
printf 'Content-Length: 44\r\n\r\n{"jsonrpc":"2.0","id":2,"method":"shutdown"}' >> session.lsp
printf 'Content-Length: 33\r\n\r\n{"jsonrpc":"2.0","method":"exit"}' >> session.lsp
```

```console
$ tessr system lsp < session.lsp > answers.lsp
```

## 3. Start it with no editor on its standard input, and see it end at once

The input ends before any `shutdown` and `exit`, so the server exits 1 and prints nothing.

```console
$ tessr system lsp < /dev/null  # exits 1
```
