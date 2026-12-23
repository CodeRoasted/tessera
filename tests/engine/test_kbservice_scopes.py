"""A scoped argument asked of the files a knowledge folder serves: a scope no part has is refused by name, one file with
no scope included (ADR-38.2.4); two files that disagree about one commit name the way out; the text of `brief` says what
its JSON does of a Citation of another part (ADR-38.2.3)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.kbimport import cli, exported, folder, stop, trust
from support.kbrepos import CONFIG, URL_BASE, Sandbox, foreign

HISTORY = 'schema = 1\n[views.{0}]\ninclude = ["*"]\nhistory = true\n{1}'


@pytest.fixture
def box(tmp_path):
    made = Sandbox(tmp_path / "sandbox")
    yield made
    made.stop()


def repository(box: Sandbox, scope: str | None, titles: tuple[str, ...]) -> Path:
    """A clone whose configuration declares `scope`, or none, holding one decision per title, landed."""
    clone = box.initialised(box.bare(f"{scope or 'plain'}.git"), scope or "plain")
    config = clone / CONFIG
    text = re.sub(r"(?m)^scope = .*\n", "", config.read_text("utf-8"))
    if scope is not None:
        text = re.sub(r"(?m)^(name = .*\n)", rf'\1scope = "{scope}"\n', text, count=1)
        assert f'scope = "{scope}"' in text, text
    if text != config.read_text("utf-8"):
        box.write(config, text)
        box.commit_all(clone, "the scope")
        box.push(clone)
        box.tessr(clone, "init")
    box.identity(clone)
    for title in titles:
        box.tessr(clone, "mint", "adr", title)
    box.commit_all(clone, "decisions")
    box.push(clone)
    return clone


@pytest.mark.parametrize("command", ["brief", "resolve", "find"])
def test_a_scoped_argument_of_one_file_with_no_scope_is_refused_by_the_scope(box, tmp_path, command):
    # refs: AC-578, ADR-38.2.4
    clone = repository(box, None, ("First",))
    file = exported(box, clone, tmp_path / "out")
    served = folder(tmp_path / "served" / ".tessera" / "kb", [file], trust(trusted=(file.name,))).parents[1]
    argv = ("find", foreign("zed", "adr"), "First") if command == "find" else (command, foreign("zed", "ADR-1"))
    answer = cli(box, served, *argv, "--json")
    stop(box, served / ".tessera" / "kb")
    assert answer.returncode == 1, answer.stdout + answer.stderr
    assert json.loads(answer.stdout)["error"]["code"] == "E-KB-NO-PART", answer.stdout


def citing(box: Sandbox) -> tuple[Path, Path]:
    """`lib`, holding two decisions, and `app`, whose decision cites `lib`'s first, `lib` fetched."""
    lib = repository(box, "lib", ("Shared rule", "Later rule"))
    app = repository(box, "app", ("App rule",))
    config = app / CONFIG
    box.write(config, config.read_text("utf-8") + f'\n[scopes.lib]\nurl = "{URL_BASE}lib.git"\n')
    box.commit_all(app, "declares lib")
    box.push(app)
    box.tessr(app, "system", "fetch")
    [entry] = (app / "docs/adr").glob("*1*.md")
    box.write(entry, entry.read_text("utf-8") + f"\nIt follows {foreign('lib', 'ADR-1')}.\n")
    box.commit_all(app, "cites lib")
    box.push(app)
    return lib, app


def both(box: Sandbox, lib: Path, app: Path, out: Path) -> list[Path]:
    return [exported(box, app, out, "app", HISTORY.format("app", 'open = ["lib"]\n')),
            exported(box, lib, out, "lib", HISTORY.format("lib", ""))]


def merged(box: Sandbox, files: list[Path], kb: Path):
    folder(kb, files, trust(trusted=tuple(file.name for file in files)))
    return cli(box, kb.parent, "kb", "merge", str(kb), "--out", str(kb.parent / "all.kb.zip"))


def test_the_next_of_two_files_that_disagree_about_one_commit_leads_to_a_merge(box, tmp_path):
    # refs: ADR-26.2.24.2, ADR-38.2.3
    lib, app = citing(box)
    box.tessr(lib, "retire", "--now", "ADR-1", "--by", "ADR-2")
    refused = merged(box, both(box, lib, app, tmp_path / "one"), tmp_path / "first-kb")
    assert refused.returncode == 1 and "E-KB-MERGE" in refused.stderr, refused.stdout + refused.stderr
    line = refused.stderr[refused.stderr.index("next: "):]
    if "tessr system fetch" in line:
        box.tessr(app, "system", "fetch")
    again = merged(box, both(box, lib, app, tmp_path / "two"), tmp_path / "second-kb")
    assert again.returncode == 0, f"done as told, {line}\n{again.stderr}"


def test_the_text_of_brief_names_both_commits_of_a_citation_that_changed(box, tmp_path):
    # refs: ADR-38.2.3
    lib, app = citing(box)
    cited = box.git(lib, "rev-parse", "HEAD").strip()
    [entry] = [path for path in (lib / "docs/adr").glob("*.md") if "Shared rule" in path.read_text("utf-8")]
    box.write(entry, entry.read_text("utf-8") + "\nThe rule holds for no part.\n")
    box.commit_all(lib, "the rule changes")
    box.push(lib)
    target = box.git(lib, "rev-parse", "HEAD").strip()
    files = both(box, lib, app, tmp_path / "out")
    served = folder(tmp_path / "served" / ".tessera" / "kb", files,
                    trust(trusted=tuple(file.name for file in files))).parents[1]
    asked = foreign("app", "ADR-1")
    said = cli(box, served, "brief", asked, "--json").stdout
    text = cli(box, served, "brief", asked)
    stop(box, served / ".tessera" / "kb")
    assert "foreign-changed" in said and cited in said and target in said, said
    assert text.returncode == 0, text.stderr
    assert cited[:7] in text.stdout and target[:7] in text.stdout, text.stdout


def test_the_text_of_brief_lists_the_citers_of_the_other_parts(box, tmp_path):
    # refs: ADR-38.2.5
    lib, app = citing(box)
    files = both(box, lib, app, tmp_path / "out")
    served = folder(tmp_path / "served" / ".tessera" / "kb", files,
                    trust(trusted=tuple(file.name for file in files))).parents[1]
    asked, citer = foreign("lib", "ADR-1"), foreign("app", "ADR-1")
    said = cli(box, served, "brief", asked, "--json")
    text = cli(box, served, "brief", asked)
    stop(box, served / ".tessera" / "kb")
    assert citer in str(json.loads(said.stdout)["across"]["citers"]), said.stdout
    assert text.returncode == 0 and citer in text.stdout, text.stdout + text.stderr
