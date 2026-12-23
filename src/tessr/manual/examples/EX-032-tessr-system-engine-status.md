# EX-32 — tessr system engine status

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

## 2. See this clone's running engine: its pid, version and uptime

The Setup's commands started the engine, and it is still running.

```console
$ tessr system engine status
engine running for <root>/acme
  pid       <pid>
  version   <version>, API 1, build <build>
  started   <started>, up 0 s
  stops     after 10 min with no request; the next command starts it again
  log       <root>/acme/.git/tessera/engine.log
  kept      nothing asked yet
  native    none; in Python: command (no native build for this platform), search (no native build for this platform), hint (no native build for this platform)
```

## 3. See that no engine runs, once it is stopped

```sh
tessr system engine stop > /dev/null
```

```console
$ tessr system engine status
no engine running for <root>/acme
  the next command that needs one starts it; nothing needs starting by hand
```
