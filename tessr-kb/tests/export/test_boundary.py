"""The exporter's one boundary (ADR-30.2.1, ADR-30.4): `tessr system graph --tree <rev> --json`. A `tessr` that is not
there, ships no `system graph`, or answers another format is refused `E-KB-GRAPH`, naming the format this exporter
reads; a tree that names no commit is refused `E-KB-TREE`; a refusal of the read is relayed as `tessr` gives it."""

from __future__ import annotations

import json

from kbexport import graph, public


def test_the_shim_is_asked_for_the_tree_the_export_names(exporter):
    exporter.run(public("remove"), "public", "--tree", "HEAD")
    calls = [json.loads(line) for line in exporter.calls.read_text("utf-8").splitlines()]
    assert calls == [["system", "graph", "--tree", "HEAD", "--json"]], calls


def test_a_graph_of_another_format_is_refused_naming_the_one_read(exporter):
    answer = graph("view")
    answer["format"] = 4
    run = exporter.run(public("remove"), "public", answer=answer)
    assert run.code == 1 and "error[E-KB-GRAPH]" in run.err and "expected format 3, found format 4" in run.err, run.err
    assert not run.file.exists()


def test_no_tessr_on_path_is_refused_e_kb_graph(exporter, monkeypatch):
    empty = exporter.directory / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    run = exporter.run(public("remove"), "public")
    assert run.code == 1 and "error[E-KB-GRAPH]" in run.err and "no tessr command is on PATH" in run.err, run.err


def test_a_tessr_without_system_graph_is_refused_e_kb_graph(exporter):
    answer = '{"error":{"code":"E-CLI-USAGE","location":"tessr system","message":"invalid choice: graph"},"exit":2}'
    (exporter.directory / "bin" / "tessr").write_text(
        f"#!{__import__('sys').executable}\nimport sys\nsys.stdout.write({answer!r})\nsys.exit(2)\n", encoding="utf-8")
    run = exporter.run(public("remove"), "public")
    assert run.code == 1 and "error[E-KB-GRAPH]" in run.err and "ships no system graph" in run.err, run.err


def test_a_refused_read_is_relayed_with_tessr_s_exit_and_words(exporter):
    answer = {"error": [{"code": "E-CHECK-LEDGER", "location": "refs/tessera/alloc/adr", "message": "the ledger of "
                         "registry adr is not in this clone", "expected": "a fetched ledger", "found": "no ref",
                         "next": "tessr system fetch"}], "exit": 2}
    (exporter.directory / "bin" / "tessr").write_text(
        f"#!{__import__('sys').executable}\nimport sys\nsys.stdout.write({json.dumps(answer)!r})\nsys.exit(2)\n",
        encoding="utf-8")
    run = exporter.run(public("remove"), "public")
    assert run.code == 2 and run.err == (
        "tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/adr: the ledger of registry adr is not in this clone; "
        "expected a fetched ledger, found no ref.\n  next: tessr system fetch\n"), run.err
    as_json = exporter.run(public("remove"), "public", "--json")
    assert as_json.code == 2 and json.loads(as_json.out) == answer, as_json.out


def test_a_tree_that_names_no_commit_is_refused_e_kb_tree(exporter):
    answer = graph("view")
    answer["coordinate"] = {"tree": "worktree", "commit": answer["coordinate"]["commit"]}
    run = exporter.run(public("remove"), "public", "--tree", "worktree", answer=answer)
    assert run.code == 1 and "error[E-KB-TREE]" in run.err, run.err
