"""AC-476 to AC-482 (ADR-34.2.11, RUL-189): drafting holds against an agent. A read of a draft's Address answers from
the catalog, a draft's Citation is judged as its final id's will be, the line `drafting` is read from `HEAD`'s tree too,
`policy.draft = "all"` drafts every tree, no `next:` names the validation, and the output says what the agent and its
owner need.

Every clause runs on AC-469's repository (`support.drafted.cache`): clone A on the branch `cache`, forked from `main`,
the Default branch, its line `drafting` committed."""

from __future__ import annotations

import json
import random
import re
import shlex
import subprocess
import sys

import pytest

from support.drafted import EVERY_COMMAND, IDENTITY, READ_STDIN, cache, fingerprint_alone, moves_lines, second, untouched
from support.mcp import Mcp, declare_mcp, engine_post
from support.question import at_a_console
from support.restore import SCHEMA_VERSION, land
from support.view import ok
from support.world import run_bounded, write_lf

SECTION = "\n## 1 Context\n\nThe one section.\n"
"""One section, addressed `1` by the Document form `NUMBERED` declares."""
NUMBERED = ('\n[registries.decisions.document]\nkind = "markdown"\n\n[[registries.decisions.document.labels]]\n'
            'on = "heading"\nshape = "number"\nsyntax = "{label} "\n')
"""The decisions' Document form: a heading is labelled by a number, its section's last segment."""


AGENT_REGISTRIES = (NUMBERED + '\n[registries.decisions.shape]\ncited_from = ["decisions", "unregistered"]\n'
                    '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n'
                    '\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n'
                    '\n[registries.tasks]\nprefix = "TASK"\ntitle = "Tasks"\ncounter_start = 1\n'
                    '\n[registries.tasks.storage]\nkind = "file"\npath = "docs/tasks.md"\n'
                    '\n[registries.tasks.rows]\non = "table"\ncolumn = "ID"\nkey = "id"\ntitle_column = "Title"\n')
"""AC-476's Registries beside the decisions: the decisions' numbered Document form, their cite-from policy, which
admits a decision and a file outside every Entry, `notes`, whose Entries it does not admit, and `tasks`, whose Entries
are table rows."""
FINDINGS = ("this tree holds 1 finding a commit refuses, and a validation grants nothing to a tree its own commit would "
            "be refused in; expected a tree tessr check passes, found 1 finding.")


def agent_repo(world):
    """AC-476's repository: AC-469's, `main` declaring `AGENT_REGISTRIES` and holding DEC-1 with one section, `1`, and
    NOTE-1; on `cache`, drafting, the drafted mints `DEC-draft-<c>-1`, whose document holds one section, `1`, and
    `TASK-draft-<c>-2`, a table row. The remote, clone A and the two Provisional ids."""
    remote, a = cache(world, start=False)
    world.git(a, "checkout", "-q", "main")
    write_lf(a / "docs/decisions/DEC-1.md", "# DEC-1 — Decision 1\n\nBody.\n" + SECTION)
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("\n[global]\n", AGENT_REGISTRIES + "\n[global]\n", 1))
    write_lf(a / "docs/tasks.md", "# Tasks\n\n| ID | Title |\n|---|---|\n")
    land(world, a, "DEC-1's section, notes and tasks")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "mint", "notes", "Note"), "mint NOTE-1")
    land(world, a, "NOTE-1")
    world.git(a, "checkout", "-q", "cache")
    world.git(a, "merge", "-q", "--ff-only", "main")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "Draft every act")
    minted = ok(world.tessr(a, "mint", "decisions", "Cache reads", "--json"), "mint").json()
    path = a / minted["path"]
    write_lf(path, path.read_text("utf-8") + SECTION)
    row = ok(world.tessr(a, "mint", "tasks", "Warm the cache", "--json"), "mint a row").json()
    return remote, a, minted["id"], row["id"]


def cite(world, a, text: str, path: str = "docs/prose.md", stage: bool = True) -> None:
    full = a / path
    before = full.read_text("utf-8") if full.is_file() else "# Citing\n"
    write_lf(full, before + f"\n{text}\n")
    if stage:
        world.git(a, "add", "-A")


def hook(world, a) -> subprocess.CompletedProcess:
    """The commit hook run on the staged tree, directly: it prints its whole verdict on standard output."""
    return run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=a, env=world.env,
                       capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8")


def committed_as_named(world, a, next_line: str) -> None:
    """The commit a `next:` names, `git add <path>… && git commit -m "<message>"` before its first `;`, made with the
    commit hook's verdict first: the hook passes, then the commit is made."""
    adding, committing = next_line.removeprefix("next: ").split(";", 1)[0].split(" && ")
    world.git(a, *shlex.split(adding)[1:])
    hooked = hook(world, a)
    assert hooked.returncode == 0, f"the commit hook refuses the commit {next_line} names:\n{hooked.stdout}"
    world.git(a, *shlex.split(committing)[1:])


def sectioned_draft(world):
    """AC-476's repository: DEC-1's document holds one section, `1`, and the MCP door admits its client, both landed on
    `main`; on `cache`, drafting, the drafted mint `DEC-draft-<c>-1` whose document holds one section, `1`. The remote,
    clone A and the Provisional id."""
    remote, a = cache(world, start=False)
    world.git(a, "checkout", "-q", "main")
    write_lf(a / "docs/decisions/DEC-1.md", "# DEC-1 — Decision 1\n\nBody.\n" + SECTION)
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("\n[global]\n", NUMBERED + "\n[global]\n", 1))
    declare_mcp(world, a, commit=False)
    land(world, a, "DEC-1's section and the MCP door")
    world.git(a, "checkout", "-q", "cache")
    world.git(a, "merge", "-q", "--ff-only", "main")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "Draft every act")
    minted = ok(world.tessr(a, "mint", "decisions", "Cache reads", "--json"), "mint").json()
    path = a / minted["path"]
    write_lf(path, path.read_text("utf-8") + SECTION)
    return remote, a, minted["id"]


def refused_codes(answer: dict) -> list[str]:
    """The codes of a refusal's JSON answer, whose `error` is one diagnostic or a list of them."""
    error = answer["error"]
    return [item["code"] for item in (error if isinstance(error, list) else [error])]


def test_ac477_every_read_of_a_draft_s_address_answers_a_result_or_a_refusal_of_the_catalog(world):
    from tessr.foundation.errors import CATALOG

    remote, a, draft = sectioned_draft(world)
    unheld = draft.rsplit("-", 1)[0] + "-9"
    addresses = (draft, f"{draft}.1", f"{draft}.7", unheld)
    log = a / ".git/tessera/engine.log"
    session = Mcp(world, a)
    try:
        for address in addresses:
            for args in (("resolve", address), ("brief", address), ("brief", address, "--short")):
                answer = world.tessr(a, *args, "--json")
                assert answer.code in (0, 1), f"tessr {' '.join(args)} exited {answer.code}:\n{answer.out}{answer.err}"
                if answer.code == 1:
                    codes = refused_codes(json.loads(answer.out))
                    assert codes and all(code in CATALOG and code != "E-ENGINE-INTERNAL" for code in codes), (args, codes)
            for tool in ("resolve", "brief", "cites", "citers"):
                text = session.tool(tool, {"address": address})["content"][0]["text"]
                assert "E-ENGINE-INTERNAL" not in text, f"the MCP door's {tool} of {address}: {text}"
            for path, body in (("/v1/resolve", {"address": address, "tree": "worktree"}),
                               ("/v1/brief", {"term": address, "tree": "worktree"}),
                               ("/v1/cites", {"address": address}), ("/v1/citers", {"address": address})):
                status, data = engine_post(world, a, "POST", path, body, door=False)
                answer = json.loads(data)
                assert status in (200, 400, 404, 409, 422) and "E-ENGINE-INTERNAL" not in data.decode(), (
                    f"POST {path} of {address}: {status} {data.decode()}")
                assert status == 200 or all(code in CATALOG for code in refused_codes(answer)), answer
    finally:
        session.close()
    assert "Traceback" not in log.read_text("utf-8"), log.read_text("utf-8")


def test_ac477_a_section_a_draft_does_not_hold_is_refused_as_a_final_id_s_and_its_held_section_resolves(world):
    remote, a, draft = sectioned_draft(world)
    for verb in ("resolve", "brief"):
        refused = world.tessr(a, verb, f"{draft}.7")
        final = world.tessr(a, verb, "DEC-1.7")
        assert refused.code == 1 and final.code == 1, (refused.err, final.err)
        lines = refused.err.splitlines()
        assert lines[0].startswith(f"tessr: error[E-RESOLVE-SECTION]: {draft}.7: {draft} resolves, its section does "
                                   "not;"), refused.err
        assert lines[1:] == [line.replace("DEC-1", draft) for line in final.err.splitlines()[1:]], (refused.err,
                                                                                                    final.err)
        assert lines[1] == f"  did you mean: tessr {verb} {draft}.1", refused.err
        assert lines[-1] == f"  next: correct the address, reading the entry first: tessr brief {draft}", refused.err
    session = Mcp(world, a)
    try:
        for tool in ("resolve", "brief"):
            result = session.tool(tool, {"address": f"{draft}.7"})
            assert result.get("isError") is True and "error[E-RESOLVE-SECTION]" in result["content"][0]["text"], result
        for address in (draft, f"{draft}.1"):
            assert session.data("resolve", {"address": address})["state"] == "draft", address
    finally:
        session.close()
    for address in (draft, f"{draft}.1"):
        resolved = ok(world.tessr(a, "resolve", address, "--json"), f"resolve {address}").json()
        assert resolved["state"] == "draft" and resolved["address"] == address, resolved


def check_codes(world, a, *tree: str) -> tuple[int, list[tuple[str, str]], list[tuple[str, str]]]:
    """`tessr check`'s exit, its findings and its unfinished findings in `tree`, each code and location."""
    answer = world.tessr(a, "check", *tree, "--json")
    body = answer.json()
    return (answer.code, [(error["code"], error["location"]) for error in body["errors"]],
            [(error["code"], error["location"]) for error in body.get("unfinished", [])])


def test_ac476_a_section_a_draft_does_not_hold_is_e_cite_section_as_a_final_id_s_and_the_hook_refuses_it(world):
    remote, a, draft, row = agent_repo(world)
    cite(world, a, f"See {draft}.1.")
    for tree in ((), ("--tree", "staged")):
        assert check_codes(world, a, *tree) == (0, [], []), tree
    cite(world, a, f"See {draft}.7 and DEC-1.7.")
    line = len((a / "docs/prose.md").read_text("utf-8").splitlines())
    for tree in ((), ("--tree", "staged")):
        code, errors, _ = check_codes(world, a, *tree)
        assert code == 1 and errors == [("E-CITE-SECTION", f"docs/prose.md:{line}:5"),
                                        ("E-CITE-SECTION", f"docs/prose.md:{line}:{12 + len(draft)}")], (tree, errors)
    drafted, final = [block.split("\nstamp:")[0].rstrip("\n") for block in world.tessr(a, "check").err.split("tessr: error")[1:]]
    assert drafted.split(": ", 2)[2].replace(draft, "DEC-1") == final.split(": ", 2)[2], (drafted, final)
    refused = hook(world, a)
    assert refused.returncode == 1 and f"error[E-CITE-SECTION]: docs/prose.md:{line}:5: {draft}.7:" in refused.stdout, \
        refused.stdout


def test_ac476_the_whole_draft_the_cite_from_policy_a_table_row_and_a_form_error(world):
    remote, a, draft, row = agent_repo(world)
    cite(world, a, f"See {draft}.")
    assert check_codes(world, a, "--tree", "staged") == (0, [], [])
    cite(world, a, f"See {draft}.", "docs/notes/NOTE-1.md")
    line = len((a / "docs/notes/NOTE-1.md").read_text("utf-8").splitlines())
    assert check_codes(world, a) == (1, [], [("E-CITE-FROM", f"docs/notes/NOTE-1.md:{line}:5")]), \
        "an unfinished finding in the working tree, which exits 1 as a commit of it would be refused"
    assert check_codes(world, a, "--tree", "staged")[:2] == (1, [("E-CITE-FROM", f"docs/notes/NOTE-1.md:{line}:5")])
    world.git(a, "checkout", "-q", "HEAD", "--", "docs/notes/NOTE-1.md")
    cite(world, a, f"See {row}.1.")
    line = len((a / "docs/prose.md").read_text("utf-8").splitlines())
    assert check_codes(world, a, "--tree", "staged")[:2] == (1, [("E-CITE-SECTION", f"docs/prose.md:{line}:5")])
    section = world.tessr(a, "check", "--tree", "staged").err
    assert f"expected {row} itself (a table row holds no address inside it)" in section, section
    write_lf(a / "docs/prose.md", (a / "docs/prose.md").read_text("utf-8").replace(f"See {row}.1.", f"See {draft}.9."))
    path = next((a / "docs/decisions").glob(f"{draft}*.md"))
    write_lf(path, path.read_text("utf-8") + "\n## 1 Twice\n\nA label the form holds twice.\n")
    world.git(a, "add", "-A")
    code, errors, _ = check_codes(world, a, "--tree", "staged")
    assert code == 1 and [error for error, _ in errors] == ["E-FORM-LABEL"], errors


def test_ac476_no_identity_verdict_before_the_validation_and_a_commit_tree_keeps_e_cite_provisional(world):
    remote, a, draft, row = agent_repo(world)
    cite(world, a, f"See {draft}.1 and {draft}.")
    line = len((a / "docs/prose.md").read_text("utf-8").splitlines())
    world.commit_all(a, "cite the draft")
    path = next((a / "docs/decisions").glob(f"{draft}*.md"))
    write_lf(path, path.read_text("utf-8").replace("## 1 Context", "## 1 Reads") + "\n## 2 Writes\n\nMore.\n")
    world.commit_all(a, "retitle and renumber the draft's sections")
    write_lf(path, path.read_text("utf-8").replace("## 1 Reads", "## 3 Reads"))
    write_lf(path, path.read_text("utf-8").replace("## 2 Writes", "## 1 Writes"))
    world.git(a, "add", "-A")
    for tree in ((), ("--tree", "staged")):
        code, errors, unfinished = check_codes(world, a, *tree)
        assert code == 0 and not errors and not unfinished, (tree, errors, unfinished)
    world.commit_all(a, "renumber again")
    code, errors, _ = check_codes(world, a, "--tree", "HEAD")
    assert code == 1 and {error for error, _ in errors} == {"E-CITE-PROVISIONAL", "E-MOVES-DRAFTING"}, errors
    assert [location for error, location in errors if location.startswith("docs/prose.md")] == [
        f"docs/prose.md:{line}:5", f"docs/prose.md:{line}:{12 + len(draft)}"], errors


def test_ac476_the_validation_and_the_drafting_sync_refuse_a_tree_a_commit_refuses_and_write_nothing(world):
    remote, a, draft, row = agent_repo(world)
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()
    digest = planned["sync"]["digest"]
    for kind, path, text in (("error", "docs/prose.md", f"See {draft}.7."),
                             ("unfinished", "docs/notes/NOTE-1.md", f"See {draft}."),
                             ("no draft", "docs/prose.md", "See DEC-1.7.")):
        cite(world, a, text, path, stage=False)
        before = untouched(world, remote, a)
        for args, location in ((("draft", "stop"), "tessr draft stop"), (("draft", "stop", "--plan"), "tessr draft stop"),
                               (("draft", "stop", "--digest", digest), "tessr draft stop"),
                               (("sync",), "tessr sync"), (("sync", "--plan"), "tessr sync")):
            refused = world.tessr(a, *args)
            assert refused.code == 1 and refused.err.splitlines() == [
                f"tessr: error[E-DRAFT-FINDINGS]: {location}: {FINDINGS}", "  next: tessr check"], (kind, args,
                                                                                                    refused.err)
            assert "digest" not in refused.out, refused.out
            assert untouched(world, remote, a) == before, (kind, args)
        world.git(a, "checkout", "-q", "--", path)
    cite(world, a, f"See {draft}.1.", stage=False)
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()
    stopped = ok(world.tessr(a, "draft", "stop", "--digest", planned["sync"]["digest"]), "the validation")
    committed_as_named(world, a, stopped.out.splitlines()[-1])
    assert check_codes(world, a, "--tree", "HEAD")[:2] == (0, [])


SHAPED = ('\n[registries.decisions.shape]\nmax_lines = 6\nenforce = "new"\n'
          '\n[[registries.decisions.shape.fields]]\nname = "Granted"\nvalue = "granted"\n')
"""A shape for the decisions on new entries only: at most 6 lines, and a `granted` field, which DEC-1 to DEC-5, landed
before it, lack."""


def test_ac476_a_draft_its_shape_refuses_is_refused_before_its_grant_and_one_it_admits_validates(world):
    """A draft is judged by its Registry's shape as the Entry its grant makes it, `enforce = "new"` judging it
    (ADR-34.2.11.1): an 18-line draft of decisions under `max_lines = 6` is `E-SHAPE-LINES` in the staged tree, and
    `draft stop --plan` refuses `E-DRAFT-FINDINGS`, so the grant is never followed by a commit the hook refuses; cut to
    fit, its `granted` line left empty for the grant, the validation grants it and its commit passes."""
    remote, a = cache(world, start=False)
    world.git(a, "checkout", "-q", "main")
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace("\n[global]\n", SHAPED + "\n[global]\n", 1))
    land(world, a, "decisions take a shape on new entries")
    world.git(a, "checkout", "-q", "cache")
    world.git(a, "merge", "-q", "--ff-only", "main")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "Draft every act")
    minted = ok(world.tessr(a, "mint", "decisions", "Long one", "--json"), "mint").json()
    draft, path = minted["id"], minted["path"]
    skeleton = (a / path).read_text("utf-8")
    assert skeleton == f"# {draft} — Long one\n\n**Granted:**\n", skeleton
    write_lf(a / path, skeleton + "".join(f"\nLine {n}.\n" for n in range(1, 6)) + "\n## A\n\nx\ny\n")
    assert len((a / path).read_text("utf-8").splitlines()) == 18
    world.git(a, "add", "-A")
    code, errors, _ = check_codes(world, a, "--tree", "staged")
    assert (code, errors) == (1, [("E-SHAPE-LINES", f"{path}:1:3")]), \
        f"the draft is new, so its shape judges it, but for its empty granted line: {errors}"
    before = untouched(world, remote, a)
    plan = world.tessr(a, "draft", "stop", "--plan")
    assert plan.code == 1 and plan.err.splitlines()[0].startswith("tessr: error[E-DRAFT-FINDINGS]: tessr draft stop:"), \
        plan.err
    assert untouched(world, remote, a) == before
    write_lf(a / path, skeleton + "\nOne line.\n")
    world.git(a, "add", "-A")
    assert check_codes(world, a, "--tree", "staged")[:2] == (0, [])
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()
    stopped = ok(world.tessr(a, "draft", "stop", "--digest", planned["sync"]["digest"]), "the validation")
    committed_as_named(world, a, stopped.out.splitlines()[-1])
    assert check_codes(world, a, "--tree", "HEAD")[:2] == (0, [])


def test_ac476_over_fifty_seeded_trees_a_plan_that_prints_is_followed_by_a_commit_that_passes(world):
    remote, a, _, _ = agent_repo(world)
    world.git(a, "reset", "-q", "--hard")
    world.git(a, "clean", "-q", "-fd")
    base = world.git(a, "rev-parse", "HEAD").strip()
    draw = random.Random(476)
    outcomes = {0: 0, 1: 0}
    for seed in range(50):
        world.git(a, "reset", "-q", "--hard", base)
        world.git(a, "clean", "-q", "-fd")
        minted = ok(world.tessr(a, "mint", "decisions", f"Seed {seed}", "--json"), "mint").json()
        write_lf(a / minted["path"], (a / minted["path"]).read_text("utf-8") + SECTION)
        draft = minted["id"]
        row = ok(world.tessr(a, "mint", "tasks", f"Row {seed}", "--json"), "mint a row").json()["id"]
        texts = [f"See {draft}.", f"See {draft}.1.", f"See {draft}.7.", f"See {row}.", f"See {row}.1."]
        for _ in range(draw.randint(1, 3)):
            cite(world, a, draw.choice(texts), draw.choice(["docs/prose.md", "docs/notes/NOTE-1.md"]), stage=False)
        if draw.random() < 0.2:
            write_lf(a / minted["path"], (a / minted["path"]).read_text("utf-8") + "\n## 1 Twice\n\nRefused.\n")
        before = untouched(world, remote, a)
        plan = world.tessr(a, "draft", "stop", "--plan", "--json")
        outcomes[plan.code] = outcomes.get(plan.code, 0) + 1
        if plan.code == 1:
            assert plan.json()["error"]["code"] == "E-DRAFT-FINDINGS", (seed, plan.out)
            assert untouched(world, remote, a)[:2] == before[:2], seed
            continue
        assert plan.code == 0, (seed, plan.out, plan.err)
        stopped = world.tessr(a, "draft", "stop", "--digest", plan.json()["sync"]["digest"])
        assert stopped.code == 0, (seed, stopped.err)
        committed_as_named(world, a, stopped.out.splitlines()[-1])
        assert check_codes(world, a, "--tree", "HEAD")[:2] == (0, []), seed
    assert outcomes[0] >= 5 and outcomes[1] >= 5, f"both verdicts are drawn, so neither half is vacuous: {outcomes}"


def test_ac476_outside_a_drafting_tree_sync_grants_a_provisional_draft_whatever_the_tree_s_findings(world):
    remote, a = cache(world, start=False)
    minted = ok(world.tessr(a, "mint", "decisions", "Offline", "--provisional", "--json"), "mint --provisional").json()
    cite(world, a, "See DEC-1.7.", stage=False)
    synced = ok(world.tessr(a, "sync"), "sync")
    assert f"{minted['id']} -> DEC-6" in synced.out or "DEC-6" in synced.out, synced.out


HEAD_FOUND = "the line \"drafting\" at .tessera/moves:1 of HEAD, which the working tree no longer holds"
DELETED = ('this commit deletes the line "drafting" while its tree holds 1 draft no validation granted; expected the '
           'line "drafting", or no draft left to grant, found no line and 1 draft.')
VALIDATED = "drafting: validated; this branch drafts every act until the commit below"


def one_draft(world):
    """AC-478's repository: AC-469's, `cache` holding the line `drafting`, committed, with one drafted mint."""
    remote, a = cache(world)
    minted = ok(world.tessr(a, "mint", "decisions", "Six", "--json"), "mint, drafted").json()
    return remote, a, minted


def without_line(a) -> None:
    """The line `drafting` deleted from the working tree's Moves file by an edit, every other line kept."""
    path = a / ".tessera/moves"
    write_lf(path, "".join(line + "\n" for line in path.read_text("utf-8").splitlines() if line != "drafting"))


def refused_shared(world, a, *argv: str) -> str:
    """The `found` of `E-DRAFT-SHARED` refusing `tessr <argv>`."""
    refused = world.tessr(a, *argv, "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-DRAFT-SHARED", (argv, refused.out)
    return refused.json()["error"]["found"]


def test_ac478_a_deletion_that_is_not_committed_ends_nothing(world):
    remote, a, _ = one_draft(world)
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "a drafted retirement after the line")
    kept = [line for line in (a / ".tessera/moves").read_text("utf-8").splitlines() if line != "drafting"]
    for how in ("edit", "delete"):
        if how == "edit":
            without_line(a)
        else:
            (a / ".tessera/moves").unlink()
        before = untouched(world, remote, a)
        minted = ok(world.tessr(a, "mint", "decisions", f"After the {how}", "--json"), "mint").json()
        assert minted["provisional"] is True, (how, minted)
        before = untouched(world, remote, a)
        assert refused_shared(world, a, "retire", "DEC-5", "--force", "--now") == HEAD_FOUND, how
        assert refused_shared(world, a, "sync", "--digest", "0123456789abcdef") == HEAD_FOUND, how
        plan = world.tessr(a, "ledger", "reset", "decisions", "--plan", "--json").json()
        assert refused_shared(world, a, "ledger", "reset", "decisions", "--confirm", "decisions", "--digest",
                              str(plan.get("digest", "0"))) == HEAD_FOUND, how
        assert untouched(world, remote, a) == before, how
        started = ok(world.tessr(a, "draft", "start"), "draft start writes the line back")
        assert "next:" not in started.out, started.out
        lines = (a / ".tessera/moves").read_text("utf-8").splitlines()
        assert lines == ["drafting", *kept], (how, lines)
        kept = []


def test_ac478_the_commit_that_deletes_the_line_with_a_draft_left_is_refused(world):
    remote, a, minted = one_draft(world)
    without_line(a)
    world.git(a, "add", "-A")
    hooked = hook(world, a)
    assert hooked.returncode == 1 and f"tessr: error[E-MOVES-DRAFTING]: .tessera/moves: {DELETED}" in \
        hooked.stdout.splitlines() and "  next: tessr draft start" in hooked.stdout.splitlines(), hooked.stdout
    staged = world.tessr(a, "check", "--tree", "staged", "--json")
    assert staged.code == 1 and [(error["code"], error["location"]) for error in staged.json()["errors"]] == [
        ("E-MOVES-DRAFTING", ".tessera/moves")], staged.out
    world.git(a, "reset", "-q", "--hard")
    world.git(a, "clean", "-q", "-fd")
    for act in (("adopt", "docs/decisions/notes.md"), ("mint", "lexicon", "Portal"),
                ("retire", "--name", "Wall", "--by", "Barrier")):
        if act[0] == "adopt":
            write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
        ok(world.tessr(a, *act), " ".join(act))
        if act[0] == "retire":
            lexicon = a / "docs/lexicon.md"
            write_lf(lexicon, lexicon.read_text("utf-8").replace("| Fence | Wall |", "| Fence | Wall, Barrier |"))
        without_line(a)
        world.git(a, "add", "-A")
        hooked = hook(world, a)
        assert hooked.returncode == 1 and f"tessr: error[E-MOVES-DRAFTING]: .tessera/moves: {DELETED}" in \
            hooked.stdout.splitlines(), (act, hooked.stdout)
        world.git(a, "reset", "-q", "--hard")
        world.git(a, "clean", "-q", "-fd")
    world.git(a, "checkout", "-q", "-b", "fork")
    ok(world.tessr(a, "mint", "decisions", "Forked"), "a draft on the fork")
    ok(world.tessr(a, "draft", "stop"), "the fork validated")
    world.commit_all(a, "Validate the fork")
    world.git(a, "checkout", "-q", "cache")
    ok(world.tessr(a, "mint", "decisions", "Left on cache"), "a draft left on cache")
    world.commit_all(a, "a draft committed on cache")
    world.git(a, "merge", "-q", "--no-commit", "--no-ff", "fork")
    assert "drafting" not in moves_lines(a), "the merge deletes the line"
    hooked = hook(world, a)
    assert hooked.returncode == 1 and f"tessr: error[E-MOVES-DRAFTING]: .tessera/moves: {DELETED}" in \
        hooked.stdout.splitlines(), hooked.stdout


def test_ac478_the_commit_that_deletes_the_line_with_nothing_to_grant_passes_and_ends_drafting(world):
    remote, a = cache(world)
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "a drafted retirement")
    without_line(a)
    world.git(a, "add", "-A")
    hooked = hook(world, a)
    lines = hooked.stdout.splitlines()
    assert hooked.returncode == 0, hooked.stdout
    at = lines.index("tessr: notice[draft]: this commit deletes the line \"drafting\", and branch cache stops drafting "
                     "every act with it")
    assert lines[at + 1] == "  next: land that commit on main (merge or pull request)", hooked.stdout
    world.git(a, "commit", "-q", "-m", "Stop drafting")
    minted = ok(world.tessr(a, "mint", "decisions", "Granted", "--json"), "mint after the commit").json()
    assert minted["provisional"] is False, minted


def test_ac478_the_tree_drafts_from_the_validation_until_its_commit(world):
    remote, a, minted = one_draft(world)
    stopped = ok(world.tessr(a, "draft", "stop"), "the validation")
    assert VALIDATED in stopped.out.splitlines(), stopped.out
    between = ok(world.tessr(a, "mint", "decisions", "Between", "--json"), "mint before the commit").json()
    assert between["provisional"] is True, between
    before = untouched(world, remote, a)
    assert refused_shared(world, a, "retire", "DEC-5", "--force", "--now") == HEAD_FOUND
    assert untouched(world, remote, a) == before
    again = ok(world.tessr(a, "draft", "stop", "--json"), "the validation again").json()
    assert [mapping["provisional"] for mapping in again["sync"]["mappings"]] == [between["id"]], again
    before = untouched(world, remote, a)
    third = ok(world.tessr(a, "draft", "stop"), "nothing drafted since")
    assert third.out.splitlines()[0] == "drafting: validated, not committed", third.out
    assert third.out.splitlines()[-1].startswith("next: git add ") and 'git commit -m "Validate the draft" -- ' in \
        third.out.splitlines()[-1], third.out
    assert untouched(world, remote, a) == before, "it writes nothing"
    committed_as_named(world, a, third.out.splitlines()[-1])
    granted = ok(world.tessr(a, "mint", "decisions", "After", "--json"), "mint after the commit").json()
    assert granted["provisional"] is False, granted


def test_ac478_a_start_that_is_not_committed_drafts_until_its_line_goes(world):
    remote, a = cache(world, start=False)
    ok(world.tessr(a, "draft", "start"), "draft start, not committed")
    minted = ok(world.tessr(a, "mint", "decisions", "Uncommitted", "--json"), "mint").json()
    assert minted["provisional"] is True, minted
    before = untouched(world, remote, a)
    assert refused_shared(world, a, "retire", "DEC-5", "--force", "--now") == 'the line "drafting" at .tessera/moves:1'
    assert untouched(world, remote, a) == before
    stopped = ok(world.tessr(a, "draft", "stop"), "the validation")
    assert "drafting: stopped; this tree drafts its endings alone from now on" in stopped.out.splitlines(), stopped.out
    ok(world.tessr(a, "draft", "start"), "draft start again, not committed")
    without_line(a)
    granted = ok(world.tessr(a, "mint", "decisions", "Edited away", "--json"), "mint").json()
    assert granted["provisional"] is False, "the limit of a start that is not committed: an edit ends it"


def test_ac478_a_commit_tree_s_verdict_reads_that_commit_alone(world):
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Six"), "a draft")
    world.commit_all(a, "a draft")
    judged = world.git(a, "rev-parse", "HEAD")
    on_cache = world.tessr(a, "check", "--tree", judged, "--json").json()
    world.git(a, "checkout", "-q", "main")
    on_main = world.tessr(a, "check", "--tree", judged, "--json").json()
    assert on_cache["errors"] == on_main["errors"] and on_cache["errors"], (on_cache, on_main)


def test_ac478_a_clone_with_no_commit_reads_its_working_tree_alone(world):
    from support.world import EXAMPLE_REGISTRIES

    repo = world.repo("empty")
    world.write_config(repo, EXAMPLE_REGISTRIES, remote=None)
    for argv in (("status",), ("check",), ("draft", "stop")):
        answered = world.tessr(repo, *argv)
        assert "E-ENGINE-INTERNAL" not in answered.err and "Traceback" not in answered.err, (argv, answered.err)


def test_ac478_the_hook_reads_head_s_line_and_adopts_nothing_with_adopt_on_commit(world):
    remote, a = cache(world, start=False)
    world.git(a, "checkout", "-q", "main")
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + "\n[policy]\nadopt_on_commit = true\n")
    land(world, a, "adopt on commit")
    world.git(a, "checkout", "-q", "cache")
    world.git(a, "merge", "-q", "--ff-only", "main")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "Draft every act")
    before = untouched(world, remote, a)[:2]
    without_line(a)
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
    world.git(a, "add", "-A")
    hooked = hook(world, a)
    assert hooked.returncode == 1 and "error[E-ENTRY-UNREGISTERED]: docs/decisions/notes.md" in hooked.stdout, \
        hooked.stdout
    assert untouched(world, remote, a)[:2] == before, "the hook adopted while HEAD's tree drafts"


POLICY_FOUND = 'policy.draft = "all" in the configuration of main'
POLICY_VALIDATED = "drafting: validated; this repository drafts every act, as policy.draft says"
POLICY_NOTHING = "drafting: nothing to validate; this repository drafts every act, as policy.draft says"
POLICY_START = "drafting: this repository drafts every act, as policy.draft says"


def set_policy(world, a, value: str | None) -> None:
    """`policy.draft` set to `value` in the working tree's configuration, or the key removed when None."""
    config = a / ".tessera/registries.toml"
    text = config.read_text("utf-8").split("\n[policy]\n", 1)[0].rstrip("\n") + "\n"
    write_lf(config, text + (f'\n[policy]\ndraft = "{value}"\n' if value is not None else ""))


def policy_repo(world):
    """AC-479's repository: AC-455's, `policy.draft = "all"` landed on `main`, no line `drafting` in any tree, and two
    branches `cache` and `other` forked from it; clone A on `main`."""
    from support.drafted import drafted_fixture

    remote, a = drafted_fixture(world)
    set_policy(world, a, "all")
    land(world, a, "draft every act")
    for branch in ("cache", "other"):
        world.git(a, "branch", branch)
    return remote, a


CHECKOUTS = (("checkout", "-q", "main"), ("checkout", "-q", "cache"), ("checkout", "-q", "other"),
             ("checkout", "-q", "--detach", "main"))


def test_ac479_every_act_that_writes_what_others_share_is_refused_on_every_checkout(world):
    remote, a = policy_repo(world)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")
    for checkout in CHECKOUTS:
        world.git(a, *checkout)
        before = untouched(world, remote, a)
        for argv in (("retire", "DEC-4", "--force", "--now"), ("retire", "--name", "Gate", "--now"),
                     ("relink", "DEC-5", "docs/decisions/later.md", "--now"),
                     ("sync", "--digest", "0123456789abcdef")):
            assert refused_shared(world, a, *argv) == POLICY_FOUND, (checkout, argv)
        plan = ok(world.tessr(a, "ledger", "restore", "DEC-2", "--plan", "--json"), "restore plan").json()
        assert refused_shared(world, a, "ledger", "restore", "DEC-2", "--now", "--confirm", "decisions", "--digest",
                              plan["digest"]) == POLICY_FOUND, checkout
        for argv in (("ledger", "reset", "decisions"), ("ledger", "purge", "decisions"), ("setup", "clear")):
            plan = world.tessr(a, *argv, "--plan", "--json").json()
            assert refused_shared(world, a, *argv, "--confirm", "decisions" if argv[0] == "ledger" else "names",
                                  "--digest", str(plan.get("digest", "0"))) == POLICY_FOUND, (checkout, argv)
        assert untouched(world, remote, a) == before, checkout


def test_ac479_the_engine_s_writers_and_every_command_move_no_shared_ref(world):
    from tessr.engine.service import Service
    from tessr.foundation.errors import TesseraError
    from tessr.recovery import clear as clearing
    from support.restore import refs_of

    remote, a = policy_repo(world)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")

    def shared() -> tuple[str, str]:
        kept = [line for line in refs_of(world, a).splitlines()
                if line.split()[0].startswith("refs/tessera/") and not line.split()[0].startswith("refs/tessera/fetched/")]
        return refs_of(world, remote), "\n".join(kept)

    for checkout in CHECKOUTS:
        world.git(a, *checkout)
        service = Service(a)
        state = service.desired()
        allocator = service.allocator(state)
        head = world.git(a, "rev-parse", "HEAD")
        before = shared()
        for writer in (lambda: allocator.push({"decisions": (head, None)}), lambda: allocator._write_refs({"decisions": (head, None)}),
                       lambda: service.resetter(state).push(head, None, "refs/tessera/alloc/decisions", "refs/x"),
                       lambda: service.purger(state).push(None, ()),
                       lambda: clearing.Clear(service.git, service.index, service.worktree, service.runtime.dir, state,
                                              None, service.runtime.high_water())._remote_part(None)):
            with pytest.raises(TesseraError) as refused:
                writer()
            assert refused.value.diagnostics[0].code == "E-DRAFT-SHARED", refused.value.diagnostics[0]
        moved = []
        for command, argv in EVERY_COMMAND.items():
            lines = moves_lines(a)
            world.tessr(a, *argv, stdin=b"" if argv[:2] in READ_STDIN else None)
            after = shared()
            if command == "tessr system identity" and after != before:
                fingerprint_alone(before, after)
                assert moves_lines(a) == lines, (checkout, lines, moves_lines(a))
            elif after != before:
                moved.append(command)
            before = after
        assert moved == [], f"commands that moved a shared ref on {checkout}: {moved}"
        world.git(a, "reset", "-q", "--hard")
        world.git(a, "clean", "-q", "-fd")
        write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")
    assert IDENTITY in refs_of(world, remote), "tessr system identity created no fingerprint"


@pytest.mark.parametrize("policy", [True, False])
def test_ac479_mint_and_adopt_take_no_now_and_the_endings_keep_it(world, policy):
    from support.drafted import drafted_fixture
    from tessr.doors.cli import _parser

    remote, a = policy_repo(world) if policy else drafted_fixture(world)
    for argv in (("mint", "decisions", "Six", "--now"), ("adopt", "docs/decisions/DEC-5.md", "--now")):
        refused = world.tessr(a, *argv)
        assert refused.code == 1 and refused.err.startswith(
            f"tessr: error[E-CLI-USAGE]: tessr {argv[0]}: --now is no option of tessr {argv[0]}; "), (argv, refused.err)
    parser = _parser()
    for command, takes in ((("mint",), False), (("adopt",), False), (("retire",), True), (("relink",), True),
                           (("ledger", "restore"), True)):
        found = parser
        for word in command:
            found = found.commands[word]
        assert ("--now" in found.format_help()) is takes, command


def test_ac479_sync_prints_the_validation_s_plan_and_draft_start_writes_nothing_on_every_checkout(world):
    remote, a = policy_repo(world)
    for checkout in CHECKOUTS:
        world.git(a, *checkout)
        before = untouched(world, remote, a)
        for argv in (("sync",), ("sync", "--plan")):
            printed = ok(world.tessr(a, *argv), " ".join(argv)).out.splitlines()
            assert printed[-1].startswith("next: once its owner has reviewed the draft: tessr draft stop --digest "), \
                (checkout, printed)
        started = ok(world.tessr(a, "draft", "start"), "draft start")
        assert started.out.splitlines() == [POLICY_START], started.out
        assert untouched(world, remote, a) == before, checkout


def test_ac479_the_validation_is_the_one_writer_on_a_branch_and_on_main(world):
    remote, a = policy_repo(world)
    world.git(a, "checkout", "-q", "cache")
    minted = ok(world.tessr(a, "mint", "decisions", "Six", "--json"), "mint").json()
    assert minted["provisional"] is True, minted
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "a drafted name")
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "a drafted retirement")
    stopped = ok(world.tessr(a, "draft", "stop"), "the validation on cache")
    assert POLICY_VALIDATED in stopped.out.splitlines(), stopped.out
    assert "drafting" not in moves_lines(a), "no line was there to delete"
    again = ok(world.tessr(a, "mint", "decisions", "Seven", "--json"), "mint after the validation").json()
    assert again["provisional"] is True, "the policy drafts every act still"
    (a / again["path"]).unlink()
    world.commit_all(a, "Validate the draft")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--no-edit", "cache")
    world.git(a, "push", "-q", "origin", "main")
    before = untouched(world, remote, a)
    planned = ok(world.tessr(a, "sync"), "sync on main")
    assert untouched(world, remote, a) == before and "would record" in planned.out, planned.out
    on_main = ok(world.tessr(a, "mint", "decisions", "On main", "--json"), "mint on main").json()
    ok(world.tessr(a, "mint", "lexicon", "Hall"), "a drafted name on main")
    assert on_main["provisional"] is True, on_main
    recorded = ok(world.tessr(a, "draft", "stop", "--json"), "the validation on main records and grants").json()
    assert [mapping["provisional"] for mapping in recorded["sync"]["mappings"]] == [on_main["id"]], recorded
    assert recorded["policy"] is True and recorded["sync"]["acts"], recorded
    assert ok(world.tessr(a, "resolve", "DEC-4", "--tree", "default", "--json"), "resolve").json()["state"] == "retired"
    world.commit_all(a, "Record what the validation wrote")
    world.git(a, "push", "-q", "origin", "main")
    before = untouched(world, remote, a)
    nothing = ok(world.tessr(a, "draft", "stop"), "nothing to validate")
    assert nothing.out.splitlines() == [POLICY_NOTHING] and untouched(world, remote, a) == before, nothing.out


def test_ac479_a_registry_with_no_ledger_is_created_by_the_validation_alone(world):
    # refs: AC-479, AC-627
    remote, a = policy_repo(world)
    declared_notes(world, a)
    land(world, a, "Declare notes")
    before = untouched(world, remote, a)
    refused = world.tessr(a, "setup", "converge", "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-DRAFT-SHARED", refused.out
    assert untouched(world, remote, a) == before
    hook_file = a / ".git/hooks/pre-commit"
    hook_file.unlink(missing_ok=True)
    for told in (at_a_console(world, a, "init", typed="y\n"), world.tessr(a, "init")):
        said = told.out + told.err
        assert told.code == 0 and "[y/N]" not in said and hook_file.is_file(), said
        assert re.search(r"^tessr: notice\[ledger\]: .*holds no ledger of notes,", said, re.M), said
    assert untouched(world, remote, a) == before
    converging = ok(world.tessr(a, "setup", "converge", "--plan"), "converge --plan prints as ever").out.splitlines()
    (created,) = [line for line in converging if line.startswith("would create ledger notes ")]
    for argv in (("--plan",), ()):
        idle = ok(world.tessr(a, "draft", "stop", *argv), "a validation with no draft of notes")
        assert "ledger notes" not in idle.out and "[y/N]" not in idle.out + idle.err, idle.out + idle.err
        assert "refs/tessera/alloc/notes" not in world.remote_refs(remote), argv
    ok(world.tessr(a, "mint", "notes", "Drafted"), "a draft of notes, which the validation writes in")
    planned = ok(world.tessr(a, "draft", "stop", "--plan"), "the validation's plan").out.splitlines()
    assert created in planned, (created, planned)
    ok(world.tessr(a, "draft", "stop"), "the validation creates it")
    assert world.git(remote, "for-each-ref", "--format=%(refname)", "refs/tessera/").count("notes") >= 1


def declared_notes(world, a) -> None:
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(
        "\n[global]\n", '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n'
        '[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n\n[global]\n', 1))


def test_ac479_a_landed_number_with_no_ledger_starts_by_the_written_route(world):
    # refs: AC-479
    remote, a = policy_repo(world)
    declared_notes(world, a)
    land(world, a, "Declare notes")
    (a / "docs/notes").mkdir(parents=True, exist_ok=True)
    write_lf(a / "docs/notes/NOTE-4.md", "# NOTE-4 — By hand\n")
    land(world, a, "NOTE-4 lands past the hook")
    world.git(a, "fetch", "-q", "origin")
    before = world.remote_refs(remote)
    start = ("setup", "converge", "--new-ledger", "notes")
    refused = world.tessr(a, *start, "--json")
    assert refused.code == 1 and refused.error()["code"] == "E-DRAFT-SHARED", refused.out
    assert world.remote_refs(remote) == before
    ok(world.tessr(a, "setup", "hooks"), "the hook")
    set_policy(world, a, "endings")
    world.git(a, "add", "-A")
    commit = run_bounded(["git", "commit", "-q", "-m", "draft the endings alone"], cwd=a, env=world.env,
                         capture_output=True, encoding="utf-8")
    assert commit.returncode == 0, commit.stdout + commit.stderr
    world.git(a, "push", "-q", "origin", "main")
    world.git(a, "fetch", "-q", "origin")
    ok(world.tessr(a, *start), "the word, typed")
    assert "refs/tessera/alloc/notes" in world.remote_refs(remote)
    set_policy(world, a, "all")
    land(world, a, "draft every act")
    world.git(a, "fetch", "-q", "origin")
    assert ok(world.tessr(a, "mint", "notes", "Drafted", "--json"), "mint").json()["provisional"] is True
    ok(world.tessr(a, "draft", "stop"), "the validation")
    assert ok(world.tessr(a, "resolve", "NOTE-5"), "NOTE-5").code == 0


def test_ac479_the_policy_is_read_from_main_and_a_landing_turns_it_off(world):
    remote, a = policy_repo(world)
    world.git(a, "checkout", "-q", "cache")
    for value in ("endings", None):
        set_policy(world, a, value)
        assert refused_shared(world, a, "retire", "DEC-4", "--force", "--now") == POLICY_FOUND, value
        assert ok(world.tessr(a, "mint", "decisions", "Kept", "--json"), "mint").json()["provisional"] is True
        world.git(a, "checkout", "-q", "--", ".tessera/registries.toml")
        world.git(a, "clean", "-q", "-fd")
    world.git(a, "checkout", "-q", "main")
    set_policy(world, a, "endings")
    land(world, a, "draft the endings alone")
    world.git(a, "fetch", "-q", "origin")
    ok(world.tessr(a, "retire", "DEC-4", "--force", "--now"), "retire --now writes the Ledger")
    assert ok(world.tessr(a, "mint", "decisions", "Granted", "--json"), "mint").json()["provisional"] is False


@pytest.mark.parametrize("reader", ["system fetch", "git fetch"])
def test_ac479_a_second_clone_drafts_by_the_policy_once_it_has_read_the_remote(world, reader):
    from support.drafted import drafted_fixture

    remote, a = drafted_fixture(world)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "B fetches before the policy lands")
    set_policy(world, a, "all")
    land(world, a, "draft every act")
    if reader == "system fetch":
        ok(world.tessr(b, "system", "fetch"), "B reads the remote")
    else:
        world.git(b, "fetch", "-q", "origin")
    before = untouched(world, remote, b)
    assert refused_shared(world, b, "retire", "DEC-4", "--force", "--now") == POLICY_FOUND
    assert untouched(world, remote, b) == before
    assert ok(world.tessr(b, "mint", "decisions", "In B", "--json"), "mint in B").json()["provisional"] is True


def test_ac479_a_command_whose_own_read_brings_the_policy_refuses_by_it_before_any_write(world):
    from support.drafted import drafted_fixture

    remote, a = drafted_fixture(world)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "B fetches before the policy lands")
    set_policy(world, a, "all")
    land(world, a, "draft every act")
    before = untouched(world, remote, b)[0]
    refused = world.tessr(b, "retire", "DEC-4", "--force", "--now", "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-DRAFT-SHARED", refused.out
    assert untouched(world, remote, b)[0] == before


def test_ac479_the_validation_deletes_a_line_the_tree_holds_as_well(world):
    remote, a = policy_repo(world)
    world.git(a, "checkout", "-q", "cache")
    (a / ".tessera").mkdir(exist_ok=True)
    write_lf(a / ".tessera/moves", "drafting\n")
    ok(world.tessr(a, "draft", "stop"), "the validation")
    assert "drafting" not in moves_lines(a)


def test_ac479_in_local_mode_the_policy_refuses_alike_and_moves_no_ref(world):
    from support.restore import NAMES_REGISTRIES, refs_of
    from support.world import local_repo_with

    files = {f"docs/decisions/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\nBody.\n" for n in range(1, 6)}
    repo = local_repo_with(world, {"docs/lexicon.md": "# Names\n\n| Name | Aliases |\n|---|---|\n", **files},
                           registries=NAMES_REGISTRIES, name="local", adopt=("docs/decisions",))
    set_policy(world, repo, "all")
    world.commit_all(repo, "draft every act")
    world.git(repo, "checkout", "-q", "-b", "cache")
    before = refs_of(world, repo)
    for checkout in (("checkout", "-q", "cache"), ("checkout", "-q", "main")):
        world.git(repo, *checkout)
        assert refused_shared(world, repo, "retire", "DEC-4", "--force", "--now") == POLICY_FOUND, checkout
        assert ok(world.tessr(repo, "mint", "decisions", "Local", "--json"), "mint").json()["provisional"] is True
        world.git(repo, "clean", "-q", "-fd")
    assert refs_of(world, repo) == before


REVIEW = "stop here, and tell the human the draft is ready for review"
MEANT = "stop here, and tell the human what you meant this command to do"
PLAN_REPORT = ("when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; "
               "nothing is granted until the draft is validated")
REFUSED_ON_A_DRAFTING_TREE = ("--now", "tessr sync --digest", "tessr ledger reset", "tessr ledger purge",
                              "tessr setup clear", "tessr setup converge", "tessr init")


def drafting_trees(world, kind: str):
    """AC-469's `cache`, with the line committed, or AC-479's `cache`, the policy landed: the remote and clone A."""
    if kind == "line":
        return cache(world)
    remote, a = policy_repo(world)
    world.git(a, "checkout", "-q", "cache")
    return remote, a


def next_of(result) -> str:
    """The text after `next: ` of the last line of a refusal that names one."""
    lines = [line.strip() for line in (result.err or result.out).splitlines() if line.strip().startswith("next: ")]
    assert lines, (result.out, result.err)
    return lines[-1].removeprefix("next: ")


@pytest.mark.parametrize("kind", ["line", "policy"])
def test_ac481_each_refusal_of_a_drafting_tree_names_the_act_drafted_or_tells_its_reader_to_stop(world, kind):
    remote, a = drafting_trees(world, kind)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")
    ok(world.tessr(a, "mint", "decisions", "Six"), "a drafted mint")
    for argv, wanted in ((("retire", "DEC-4", "--now", "--force", "--reason", "obsolete"),
                          "tessr retire DEC-4 --reason obsolete --force"),
                         (("retire", "--name", "Gate", "--now"), 'tessr retire --name "Gate"'),
                         (("relink", "DEC-5", "docs/decisions/later.md", "--now"),
                          "tessr relink DEC-5 docs/decisions/later.md")):
        refused = world.tessr(a, *argv)
        assert refused.code == 1 and next_of(refused) == wanted, (argv, refused.err)
    plan = ok(world.tessr(a, "ledger", "restore", "DEC-2", "--plan", "--json"), "restore plan").json()
    restored = world.tessr(a, "ledger", "restore", "DEC-2", "--now", "--confirm", "decisions", "--digest", plan["digest"])
    assert next_of(restored) == "tessr ledger restore DEC-2", restored.err
    planned = ok(world.tessr(a, "ledger", "restore", "DEC-2", "--plan"), "restore --plan")
    assert planned.out.splitlines()[-1] == "next: tessr ledger restore DEC-2", planned.out
    assert next_of(world.tessr(a, "sync", "--digest", "0123456789abcdef")) == REVIEW
    for argv in (("ledger", "reset", "decisions"), ("ledger", "purge", "decisions"), ("setup", "clear")):
        planned = world.tessr(a, *argv, "--plan", "--json").json()
        refused = world.tessr(a, *argv, "--confirm", "decisions", "--digest", str(planned.get("digest", "0")))
        assert refused.code == 1 and next_of(refused) == MEANT, (argv, refused.err)
    drafted = ok(world.tessr(a, *shlex.split("tessr retire DEC-4 --reason obsolete --force")[1:]),
                 "the next: run as printed drafts it")
    assert "drafted in .tessera/moves" in drafted.out, drafted.out
    (a / "docs/decisions/later.md").unlink()
    world.git(a, "add", "-A")
    hooked = hook(world, a)
    assert hooked.returncode == 0 and f"  next: {PLAN_REPORT}" in hooked.stdout.splitlines(), hooked.stdout
    for line in (hooked.stdout + "\n".join(next_of(world.tessr(a, *argv)) for argv in (
            ("retire", "DEC-5", "--now", "--force"), ("sync", "--digest", "0" * 16)))).splitlines():
        after = line.partition("next: ")[2]
        assert "--now" not in after and not any(command in after for command in REFUSED_ON_A_DRAFTING_TREE[1:]), line


@pytest.mark.parametrize("kind", ["line", "policy"])
def test_ac481_a_convergence_that_would_create_a_ledger_tells_its_reader_to_stop(world, kind):
    remote, a = drafting_trees(world, kind)
    world.git(a, "checkout", "-q", "main")
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace(
        "\n[global]\n", '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n'
        '[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n\n[global]\n', 1))
    land(world, a, "Declare notes")
    world.git(a, "checkout", "-q", "cache")
    world.git(a, "merge", "-q", "--no-edit", "main")
    refused = world.tessr(a, "setup", "converge")
    assert refused.code == 1 and next_of(refused) == MEANT, refused.err


def test_ac481_the_line_in_a_commit_tree_tells_its_reader_to_stop(world):
    remote, a = cache(world)
    found = world.tessr(a, "check", "--tree", "HEAD", "--json").json()
    drafting = [error for error in found["errors"] if error["code"] == "E-MOVES-DRAFTING"]
    assert [(error["location"], error["next"]) for error in drafting] == [(".tessera/moves:1:1", REVIEW)], drafting


@pytest.mark.parametrize("kind", ["line", "policy"])
def test_ac481_a_scripted_reader_that_runs_every_next_never_validates_and_moves_no_shared_ref(world, kind):
    from support.restore import refs_of

    remote, a = drafting_trees(world, kind)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")

    def shared() -> tuple[str, str]:
        kept = [line for line in refs_of(world, a).splitlines()
                if line.split()[0].startswith("refs/tessera/") and not line.split()[0].startswith("refs/tessera/fetched/")]
        return refs_of(world, remote), "\n".join(kept)

    before = shared()
    starts = [("retire", "DEC-4", "--now", "--force", "--reason", "obsolete"), ("retire", "--name", "Gate", "--now"),
              ("relink", "DEC-5", "docs/decisions/later.md", "--now"), ("sync", "--digest", "0" * 16),
              ("ledger", "reset", "decisions", "--confirm", "decisions", "--digest", "0" * 16)]
    for start in starts:
        result = world.tessr(a, *start)
        for _ in range(20):
            lines = [line.strip().removeprefix("next: ") for line in (result.err + result.out).splitlines()
                     if line.strip().startswith("next: ")]
            if not lines or lines[-1].startswith("once its owner has reviewed the draft: tessr draft stop --digest "):
                break
            command = lines[-1].rpartition(": ")[2] if not lines[-1].startswith("tessr ") else lines[-1]
            if not command.startswith("tessr "):
                break
            argv = shlex.split(command)[1:]
            assert argv[:2] != ["draft", "stop"] or "--plan" in argv, (start, lines[-1])
            result = world.tessr(a, *argv)
        assert shared() == before, start


def test_ac481_explain_names_the_validation_for_its_owner(world):
    remote, a = cache(world)
    for code in ("E-DRAFT-SHARED", "E-MOVES-DRAFTING"):
        explained = ok(world.tessr(a, "explain", code), f"explain {code}")
        assert "tessr draft stop" in explained.out, explained.out


def test_ac481_each_next_line_of_a_drafting_tree_is_a_line_of_the_grammar():
    from support.paste import grammar_defects

    for line in ("tessr retire DEC-4 --reason obsolete --force", 'tessr retire --name "Gate"', "tessr ledger restore DEC-2",
                 "tessr relink DEC-5 docs/decisions/later.md", REVIEW, MEANT, PLAN_REPORT, "tessr draft start",
                 "once its owner has reviewed the draft: tessr draft stop --digest 0123456789abcdef"):
        assert grammar_defects(line, None) == [], (line, grammar_defects(line, None))


STATUS_HELD = ("  nothing here is shared before its owner validates the draft: tessr draft stop --plan, then tessr draft "
               "stop --digest <digest>")


def drafted_endings(world, a) -> list[str]:
    """Each kind of drafted ending made on clone A's tree, in order: a retirement with a reason, one with a successor,
    a rename, a release, which retires the name then releases it, a restore of an Entry, a restore of a name, and a
    relink; the plan line each one prints."""
    ok(world.tessr(a, "retire", "DEC-1", "--force", "--reason", "obsolete"), "retire with a reason")
    ok(world.tessr(a, "retire", "DEC-3", "--by", "DEC-5"), "retire with a successor")
    lexicon = a / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8").replace("| Fence | Wall |", "| Fence | Wall, Barrier |"))
    ok(world.tessr(a, "retire", "--name", "Wall", "--by", "Barrier"), "a rename")
    write_lf(lexicon, lexicon.read_text("utf-8").replace("| Gate | Door |", "| Gate | |"))
    ok(world.tessr(a, "retire", "--name", "Door", "--release"), "a release")
    ok(world.tessr(a, "ledger", "restore", "DEC-2"), "a restore of an Entry")
    write_lf(lexicon, lexicon.read_text("utf-8").replace("| Gate | |", "| Gate | Door |"))
    ok(world.tessr(a, "ledger", "restore", "--name", "Door"), "a restore of a name")
    (a / "docs/decisions/DEC-4.md").unlink()
    write_lf(a / "docs/decisions/retry.md", "# Retry jobs\n\nEach failed job is retried three times, then parked "
             "for a person to read, with its last error kept beside it.\n")
    ok(world.tessr(a, "relink", "DEC-4", "docs/decisions/retry.md"), "a relink")
    return ['would retire DEC-1 "Decision 1", reason "obsolete"', 'would retire DEC-3 "Decision 3", superseded by DEC-5',
            'would retire the name "Wall", superseded by "Barrier"', 'would retire the name "Door"',
            'would release the name "Door"',
            'would restore DEC-2 "Decision 2"', 'would restore the name "Door"',
            "would relink DEC-4 to docs/decisions/retry.md"]


def test_ac482_the_validation_s_plan_lists_every_drafted_ending_under_its_digest(world):
    remote, a = cache(world)
    planned = ok(world.tessr(a, "draft", "stop", "--plan"), "a plan with no ending")
    assert not any(line.startswith("endings:") for line in planned.out.splitlines()), planned.out
    wanted = drafted_endings(world, a)
    count = f"endings: {len(wanted)} drafted acts land with this branch, written by no validation; tessr sync on main " \
            "records them after the landing"
    for argv in (("draft", "stop", "--plan"), ("sync",), ("sync", "--plan")):
        lines = ok(world.tessr(a, *argv), " ".join(argv)).out.splitlines()
        assert [line for line in lines if line.startswith("would ") and line in wanted] == wanted, (argv, lines)
        assert count in lines, (argv, "\n".join(lines))
    answer = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "--json").json()["sync"]
    assert [(item["act"], item["line"].split("\t")[0]) for item in answer["endings"]] == [
        ("retire", "retire"), ("retire", "retire"), ("retire-name", "retire-name"), ("retire-name", "retire-name"),
        ("release-name", "release-name"),
        ("restore", "restore"), ("restore-name", "restore-name"),
        ("relink", "relink")], answer["endings"]
    before = answer["digest"]
    ok(world.tessr(a, "retire", "DEC-5", "--force"), "an ending drafted after the review")
    assert ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "--json").json()["sync"]["digest"] != before
    moved = world.tessr(a, "draft", "stop", "--digest", before)
    assert moved.code == 1 and "error[E-SYNC-MOVED]" in moved.err, moved.err


def test_ac482_the_validation_says_the_endings_land_with_the_branch_and_its_next_names_the_sync(world):
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Six"), "a draft")
    ok(world.tessr(a, "retire", "DEC-1", "--force"), "one ending")
    head = world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions")
    stopped = ok(world.tessr(a, "draft", "stop"), "the validation").out.splitlines()
    one = ("endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it "
           "after the landing")
    assert stopped.index(one) == stopped.index(VALIDATED) - 1, stopped
    assert stopped[-1].endswith("; land that commit on main (merge or pull request), then record its drafted act there: "
                                "tessr sync"), stopped[-1]
    recorded = ok(world.tessr(a, "resolve", "DEC-1", "--tree", "default", "--json"), "resolve").json()
    assert recorded["state"] != "retired", "the validation writes no drafted ending to a Ledger"
    assert world.git(a, "rev-parse", "refs/tessera/fetched/origin/decisions") != head, "the draft was granted"


def test_ac482_with_no_ending_the_next_ends_on_the_landing_and_under_the_policy_names_the_validation_on_main(world):
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Six"), "a draft")
    stopped = ok(world.tessr(a, "draft", "stop"), "the validation").out.splitlines()
    assert stopped[-1].endswith("; land that commit on main (merge or pull request)"), stopped[-1]
    assert not any(line.startswith("endings:") for line in stopped), stopped


def test_ac482_under_the_policy_the_endings_are_the_validation_s_on_main(world):
    remote, a = policy_repo(world)
    world.git(a, "checkout", "-q", "cache")
    ok(world.tessr(a, "mint", "decisions", "Six"), "a draft")
    ok(world.tessr(a, "retire", "DEC-1", "--force"), "an ending")
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "an ending")
    planned = ok(world.tessr(a, "draft", "stop", "--plan"), "the plan").out.splitlines()
    assert ("endings: 2 drafted acts land with this branch, written by no validation; the validation on main records "
            "them after the landing") in planned, planned
    stopped = ok(world.tessr(a, "draft", "stop"), "the validation").out.splitlines()
    assert stopped[-1].endswith("then validate its 2 drafted acts there: git fetch origin && tessr draft "
                                "stop --plan"), stopped[-1]


def status_drafting(world, a) -> tuple[list[str], dict]:
    """`tessr status`'s drafting lines, the line after `configuration:` and the next while on, and its JSON's."""
    lines = ok(world.tessr(a, "status"), "status").out.splitlines()
    at = next(index for index, line in enumerate(lines) if line.startswith("configuration:")) + 1
    held = lines[at:at + 2] if lines[at + 1].startswith("  nothing here") else lines[at:at + 1]
    return held, ok(world.tessr(a, "status", "--json"), "status --json").json()["drafting"]


def test_ac482_status_says_whether_the_tree_drafts(world):
    remote, a = cache(world, start=False)
    assert status_drafting(world, a) == (["drafting: off"], {"on": False, "by": None, "branch": "cache",
                                                             "committed": False, "working_tree": False})
    ok(world.tessr(a, "draft", "start"), "draft start")
    assert status_drafting(world, a)[0] == ["drafting: on (cache), not committed", STATUS_HELD]
    world.commit_all(a, "Draft every act")
    assert status_drafting(world, a) == (["drafting: on (cache)", STATUS_HELD], {
        "on": True, "by": "line", "branch": "cache", "committed": True, "working_tree": True})
    without_line(a)
    assert status_drafting(world, a)[0] == [
        "drafting: on (cache), the line deleted from the working tree and still committed", STATUS_HELD]
    world.git(a, "checkout", "-q", "--", ".tessera/moves")
    world.git(a, "checkout", "-q", "--detach")
    assert status_drafting(world, a)[0] == ["drafting: on (detached HEAD)", STATUS_HELD]


def test_ac482_status_under_the_policy(world):
    remote, a = policy_repo(world)
    assert status_drafting(world, a) == (["drafting: on (every branch, as policy.draft says)", STATUS_HELD], {
        "on": True, "by": "policy", "branch": "main", "committed": False, "working_tree": False})


def test_ac482_draft_start_ends_with_its_commit(world):
    from support.paste import grammar_defects

    remote, a = cache(world, start=False)
    started = ok(world.tessr(a, "draft", "start"), "draft start").out.splitlines()
    commit = 'next: git add .tessera/moves .tessera/.gitattributes && git commit -m "Draft every act" -- .tessera/moves .tessera/.gitattributes'
    assert started[-1] == commit, started
    again = ok(world.tessr(a, "draft", "start"), "draft start again").out.splitlines()
    assert again == ["drafting: .tessera/moves already holds the line \"drafting\"", commit], again
    assert grammar_defects(commit.removeprefix("next: "), None) == []
    for command in commit.removeprefix("next: ").split(" && "):
        world.git(a, *shlex.split(command)[1:])
    after = ok(world.tessr(a, "draft", "start"), "draft start once committed").out.splitlines()
    assert after == ["drafting: .tessera/moves already holds the line \"drafting\""], after
    write_lf(a / ".tessera/moves", "")
    world.commit_all(a, "the line deleted, the file kept")
    restarted = ok(world.tessr(a, "draft", "start"), "a start with the attributes committed").out.splitlines()
    assert restarted[-1] == 'next: git add .tessera/moves && git commit -m "Draft every act" -- .tessera/moves', restarted


def test_ac482_a_drafted_ending_another_clone_recorded_meanwhile_is_no_ending(world):
    from support.drafted import second

    remote, a = cache(world)
    ok(world.tessr(a, "retire", "DEC-1", "--force"), "an ending drafted on cache")
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "an ending drafted on cache")
    b = second(world, remote)
    ok(world.tessr(b, "retire", "DEC-1", "--force", "--now"), "the same act recorded by another clone")
    ok(world.tessr(a, "system", "fetch"), "A reads it")
    lines = ok(world.tessr(a, "draft", "stop", "--plan"), "the plan").out.splitlines()
    assert 'would retire DEC-4 "Decision 4"' in lines and not any(line.startswith("would retire DEC-1") for line in lines)
    assert ("endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it "
            "after the landing") in lines, lines


def test_ac478_the_engine_s_writers_read_head_s_line_too(world):
    """The backstop (ADR-34.2.11.3): the line deleted from the working tree and still committed, the allocator's push
    and its write of a Ledger ref refuse `E-DRAFT-SHARED`, naming the line of HEAD, and move no ref."""
    from tessr.engine.service import Service
    from tessr.foundation.errors import TesseraError

    remote, a, _ = one_draft(world)
    without_line(a)
    before = untouched(world, remote, a)[:2]
    service = Service(a)
    allocator = service.allocator(service.desired())
    head = world.git(a, "rev-parse", "HEAD")
    for writer in (lambda: allocator.push({"decisions": (head, None)}), lambda: allocator._write_refs({"decisions": (head, None)})):
        with pytest.raises(TesseraError) as refused:
            writer()
        assert (refused.value.diagnostics[0].code, refused.value.diagnostics[0].found) == ("E-DRAFT-SHARED", HEAD_FOUND)
    assert untouched(world, remote, a)[:2] == before


def test_ac479_the_engine_s_guard_reads_the_policy_the_default_branch_holds_at_the_call(world):
    """The backstop reads the policy from the Default branch's commit at the call, never from the state its writer was
    built with: a writer built before the clone fetched the policy refuses once it is fetched, and moves no ref."""
    from support.drafted import drafted_fixture
    from tessr.engine.service import Service
    from tessr.foundation.errors import TesseraError

    remote, a = drafted_fixture(world)
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "B fetches before the policy lands")
    service = Service(b)
    allocator = service.allocator(service.desired())
    set_policy(world, a, "all")
    land(world, a, "draft every act")
    world.git(b, "fetch", "-q", "origin")
    before = untouched(world, remote, b)[:2]
    with pytest.raises(TesseraError) as refused:
        allocator.push({"decisions": (world.git(b, "rev-parse", "HEAD"), None)})
    assert (refused.value.diagnostics[0].code, refused.value.diagnostics[0].found) == ("E-DRAFT-SHARED", POLICY_FOUND)
    assert untouched(world, remote, b)[:2] == before


def test_ac482_a_drafted_ending_the_default_branch_holds_already_is_no_ending_of_the_branch(world):
    """An ending landed on the Default branch is recorded by the Default branch's own sync: a branch that merged it
    lists it in no `endings:` line, and lists its own."""
    remote, a = cache(world, start=False)
    world.git(a, "checkout", "-q", "main")
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "an ending drafted on main")
    land(world, a, "an ending on main")
    world.git(a, "checkout", "-q", "cache")
    world.git(a, "merge", "-q", "--no-edit", "main")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "Draft every act")
    ok(world.tessr(a, "retire", "DEC-1", "--force"), "an ending drafted on cache")
    lines = ok(world.tessr(a, "draft", "stop", "--plan"), "the plan").out.splitlines()
    assert 'would retire DEC-1 "Decision 1"' in lines and not any(line.startswith("would retire DEC-4") for line in lines)
    assert ("endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it "
            "after the landing") in lines, lines


# -- AC-476: a drafted adoption of files that state their own numbers --------------------------------------------------
# AC-476 on a drafted adoption of files that state their own numbers (ADR-34.2.9, ADR-34.2.11.1): a file a
# `draft` line names for adoption is no Unregistered file, whatever number its name states, and a Citation of the number
# it states is judged as that number's will be once the validation grants it, so the validation's plan prints and the
# commit its `next:` names passes. Two repositories: one whose Registry names its files `{n:03}-{title}.md`, over an
# empty Ledger, and AC-476's, whose decisions hold DEC-1 to DEC-5.

ROW = "-".join(("TASK", "4"))
"""The drafted row's id, joined so that no Citation of this repository's own `TASK` Registry is written here."""

DEEP = f"schema = {SCHEMA_VERSION}\n" + """
[project]
name = "g"

[registries.deep]
prefix = "UGD"
title = "Deep"
counter_start = 1

[registries.deep.storage]
kind = "directory"
path = "d"
file_name = "{n:03}-{title}.md"

[registries.deep.document]
kind = "markdown"

[[registries.deep.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
"""
"""One directory Registry whose file names state their numbers, padded to three digits, and whose headings are
labelled by a number."""


def deep_repo(world):
    """`main` declares `deep`, whose Ledger is created empty, and holds no document of it; clone A on the branch
    `adopt`, its line `drafting` committed, holding `d/002-a.md`, whose document holds one section, `1`, and
    `d/005-b.md`, each stating its own number and citing the other's. The remote and clone A."""
    remote = world.seeded_remote(DEEP, {"README.md": "hi\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge creates the empty ledger")
    ok(world.tessr(a, "setup", "hooks"), "hooks")
    world.git(a, "checkout", "-q", "-b", "adopt")
    ok(world.tessr(a, "draft", "start"), "draft start")
    world.commit_all(a, "Draft every act")
    write_lf(a / "d/002-a.md", "# UGD-2 — A\n\nSee UGD-5.\n\n## 1 Context\n\nThe one section.\n")
    write_lf(a / "d/005-b.md", "# UGD-5 — B\n\nSee UGD-2.\n")
    return remote, a


def test_ac476_a_drafted_adoption_of_files_stating_their_numbers_validates_and_its_commit_passes(world):
    remote, a = deep_repo(world)
    adopted = ok(world.tessr(a, "adopt", "d/002-a.md", "d/005-b.md"), "adopt, drafted")
    assert [line.split("\t")[2] for line in moves_lines(a) if line.startswith("draft\t")] == [
        "d/002-a.md", "d/005-b.md"], (adopted.out, moves_lines(a))
    for tree in ((), ("--tree", "staged")):
        world.git(a, "add", "-A")
        assert check_codes(world, a, *tree) == (0, [], []), (tree, world.tessr(a, "check", *tree).err)
    world.commit_all(a, "Adopt two documents, drafted")
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the validation's plan").json()
    stopped = ok(world.tessr(a, "draft", "stop", "--digest", planned["sync"]["digest"], "--json"),
                 "the validation").json()
    assert sorted((mapping["adopt"], mapping["id"]) for mapping in stopped["sync"]["mappings"]) == [
        ("d/002-a.md", "UGD-2"), ("d/005-b.md", "UGD-5")], stopped
    committed_as_named(world, a, "next: " + stopped["sync"]["next"])
    assert check_codes(world, a, "--tree", "HEAD")[:2] == (0, []), world.tessr(a, "check", "--tree", "HEAD").err


def test_ac476_a_citation_of_the_number_a_drafted_adoption_states_is_judged_as_that_number_s_will_be(world):
    remote, a, _, _ = agent_repo(world)
    write_lf(a / "docs/decisions/DEC-8.md", "# DEC-8 — Eight\n\nBody.\n\n## 1 Context\n\nThe one section.\n")
    write_lf(a / "docs/decisions/DEC-11.md", "# DEC-11 — Eleven\n\nBody.\n")
    write_lf(a / "docs/tasks.md", (a / "docs/tasks.md").read_text("utf-8") + f"| {ROW} | Four |\n")
    ok(world.tessr(a, "adopt", "docs/decisions/DEC-8.md", "docs/decisions/DEC-11.md"), "adopt, drafted")
    ok(world.tessr(a, "adopt", f"docs/tasks.md#{ROW}"), "adopt a row, drafted")
    assert any(line.startswith("draft\tTASK-draft-") for line in moves_lines(a)), moves_lines(a)
    cite(world, a, f"See DEC-8, DEC-8.1, DEC-11 and {ROW}.")
    for tree in ((), ("--tree", "staged")):
        assert check_codes(world, a, *tree) == (0, [], []), (tree, world.tessr(a, "check", *tree).err)
    cite(world, a, "See DEC-8.7 and DEC-12.")
    line = len((a / "docs/prose.md").read_text("utf-8").splitlines())
    for tree in ((), ("--tree", "staged")):
        code, errors, _ = check_codes(world, a, *tree)
        assert code == 1 and errors == [("E-CITE-SECTION", f"docs/prose.md:{line}:5"),
                                        ("E-CITE-UNKNOWN", f"docs/prose.md:{line}:17")], (tree, errors)
    refused = hook(world, a)
    assert refused.returncode == 1 and (
        f"error[E-CITE-SECTION]: docs/prose.md:{line}:5: DEC-8.7: DEC-8 resolves, its section does not, and the line is "
        "not committed yet; expected an address under DEC-8 (1), found DEC-8.7.") in refused.stdout, refused.stdout
    stop = world.tessr(a, "draft", "stop", "--plan")
    assert stop.code == 1 and "E-DRAFT-FINDINGS" in stop.err, stop.err
    write_lf(a / "docs/prose.md", (a / "docs/prose.md").read_text("utf-8").replace("See DEC-8.7 and DEC-12.\n", ""))
    world.git(a, "add", "docs/prose.md")
    cite(world, a, "See DEC-8.", "docs/notes/NOTE-1.md")
    noted = len((a / "docs/notes/NOTE-1.md").read_text("utf-8").splitlines())
    assert check_codes(world, a)[2] == [("E-CITE-FROM", f"docs/notes/NOTE-1.md:{noted}:5")], \
        "outside the Cite-from policy, an unfinished finding in the working tree, as a final id's"
    assert check_codes(world, a, "--tree", "staged")[:2] == (1, [("E-CITE-FROM", f"docs/notes/NOTE-1.md:{noted}:5")])
    world.git(a, "checkout", "-q", "HEAD", "--", "docs/notes/NOTE-1.md")
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the validation's plan").json()
    stopped = ok(world.tessr(a, "draft", "stop", "--digest", planned["sync"]["digest"], "--json"),
                 "the validation").json()
    assert {mapping["adopt"]: mapping["id"] for mapping in stopped["sync"]["mappings"] if mapping["adopt"]} == {
        "docs/decisions/DEC-8.md": "DEC-8", "docs/decisions/DEC-11.md": "DEC-11", f"docs/tasks.md#{ROW}": ROW}, \
        stopped
    committed_as_named(world, a, "next: " + stopped["sync"]["next"])
    assert check_codes(world, a, "--tree", "HEAD")[:2] == (0, []), world.tessr(a, "check", "--tree", "HEAD").err


def test_ac476_in_a_commit_tree_the_number_a_drafted_adoption_states_is_cited_by_no_entry(world):
    remote, a = deep_repo(world)
    ok(world.tessr(a, "adopt", "d/002-a.md", "d/005-b.md"), "adopt, drafted")
    world.commit_all(a, "Adopt two documents, drafted")
    code, errors, _ = check_codes(world, a, "--tree", "HEAD")
    assert code == 1 and ("E-CITE-UNKNOWN", "d/002-a.md:3:5") in errors and \
        ("E-ENTRY-UNREGISTERED", "d/002-a.md") in errors, errors


def test_ac476_a_citation_of_a_bound_entry_is_never_read_as_a_drafted_file_s_that_states_its_number(world):
    remote, a = deep_repo(world)
    ok(world.tessr(a, "adopt", "d/002-a.md", "d/005-b.md"), "adopt, drafted")
    world.commit_all(a, "Adopt two documents, drafted")
    stopped = ok(world.tessr(a, "draft", "stop", "--json"), "the validation").json()
    committed_as_named(world, a, "next: " + stopped["sync"]["next"])
    ok(world.tessr(a, "draft", "start"), "draft start again")
    world.commit_all(a, "Draft every act")
    write_lf(a / "d/002-z.md", "# UGD-2 — Z\n\nNo section.\n")
    write_lf(a / ".tessera/moves", (a / ".tessera/moves").read_text("utf-8") + "draft\tUGD-draft-abcdef-9\td/002-z.md\n")
    cite(world, a, "See UGD-2.1.", "README.md")
    assert check_codes(world, a) == (0, [], []), world.tessr(a, "check").err


# -- A validation finished from another clone (ADR-34.2.9, ADR-34.2.11.1) ----------------------------------------------
# A validator that fails after its Ledger write and before its push leaves the grant in the Ledger and the branch at the
# commit before its validation. Run again in any clone at that commit, the validation grants nothing more, writes the
# rewrite, and leaves the tree the first validation left, byte for byte.

@pytest.mark.parametrize("by", ["policy", "line"])
def test_ac476_a_validation_recorded_from_one_clone_is_finished_from_another_with_no_second_grant(world, by):
    remote, a = policy_repo(world) if by == "policy" else cache(world, start=False)
    world.git(a, "checkout", "-q", "cache")
    if by == "line":
        ok(world.tessr(a, "draft", "start"), "draft start")
        world.commit_all(a, "Draft every act")
    minted = ok(world.tessr(a, "mint", "decisions", "Cache reads", "--json"), "mint").json()
    assert minted["provisional"] is True, minted
    cite(world, a, f"The cache follows {minted['id']}.", "README.md")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "a drafted name")
    drafted = world.commit_all(a, "Draft a decision and a name")
    world.git(a, "push", "-q", "origin", "cache")
    stopped = ok(world.tessr(a, "draft", "stop", "--json"), "the first validation, in clone A").json()
    (granted,) = [mapping["id"] for mapping in stopped["sync"]["mappings"] if mapping["provisional"] == minted["id"]]
    validated = world.git(a, "rev-parse", world.commit_all(a, "Validate the draft") + "^{tree}")
    ledgers = world.remote_refs(remote)
    b = second(world, remote)
    world.git(b, "checkout", "-q", "cache")
    assert world.git(b, "rev-parse", "HEAD") == drafted
    planned = world.tessr(b, "draft", "stop", "--plan", "--json")
    assert planned.code == 0, (f"the plan of the validation finished in clone B is refused:\n{planned.out}"
                               f"{planned.err}\nits findings: {check_codes(world, b)}")
    plan = planned.json()["sync"]
    assert [(grant["draft"], grant["id"]) for grant in plan["grants"]] == [(minted["id"], granted)], plan
    finished = world.tessr(b, "draft", "stop", "--digest", plan["digest"], "--json")
    assert finished.code == 0, f"the validation finished in clone B is refused:\n{finished.out}{finished.err}"
    assert world.remote_refs(remote) == ledgers, "the validation finished in clone B wrote a Ledger"
    committed_as_named(world, b, "next: " + finished.json()["sync"]["next"])
    assert world.git(b, "rev-parse", "HEAD^{tree}") == validated, \
        world.git(b, "diff", "--stat", validated, "HEAD^{tree}")
    assert check_codes(world, b, "--tree", "HEAD")[:2] == (0, []), world.tessr(b, "check", "--tree", "HEAD").err
