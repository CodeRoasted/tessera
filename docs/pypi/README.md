# Tessera (`tessr`) by CodeRoast

Tessera keeps a git repository's numbered documents (decision records, acceptance criteria, rulings, tasks) as
registries. It allocates their numbers once across every clone, and it checks every citation between them
deterministically, in the commit hook and in CI. It serves them to AI coding agents over MCP, and it exports a view of
them as one knowledge-base file that a server reads with no clone.

Tessera is not a retrieval or "memory" layer. Its answers are the documents' own text, exact, and stamped with the
commit they were read at.

## Install

This is an early development release (`0.1.0.devN`): its commands, files and protocols may change between releases.
Python 3.12 or later and git 2.34.1 or later are required.

```
uvx tessr --help
pip install tessr==<version>
```

## Documentation

The links below show the repository's default branch. Each release is the tag `v<version>`: see the tag for this
version's text.

- [The full README](https://github.com/CodeRoasted/tessera/blob/main/README.md)
- [The user guide](https://github.com/CodeRoasted/tessera/blob/main/docs/user-guide/001-start-here.md)
- [LICENSE](https://github.com/CodeRoasted/tessera/blob/main/LICENSE)

## Licence

The wheel is under BUSL-1.1, with parts under MIT-0, Unicode-3.0 and MIT; see
[LICENSE](https://github.com/CodeRoasted/tessera/blob/main/LICENSE).
