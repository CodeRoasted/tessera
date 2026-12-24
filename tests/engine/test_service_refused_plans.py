"""Plans and hooks that must say no: an adoption's plan refuses what its apply would, and the commit hook withholds
while the staged configuration does not validate."""

from __future__ import annotations

from support.check import shim
from support.names import GLOBAL_REGISTRIES, NAMES, NAMES_HEADER, NAMES_REGISTRIES
from support.world import FORMS_REGISTRIES, local_repo_with, run_bounded, write_lf

CONFIG = ".tessera/registries.toml"


def registry(key: str, prefix: str, name: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{name}"\nnames = ["{name}"]\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


def test_the_plan_of_a_registry_s_names_refuses_a_bound_one_and_one_bound_to_another(world):
    # refs: AC-259
    repo = local_repo_with(world, {NAMES: NAMES_HEADER}, NAMES_REGISTRIES + GLOBAL_REGISTRIES)
    before = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, before + registry("log", "LOG", "Journal"))
    adopted = world.tessr(repo, "adopt", f"{CONFIG}#Journal", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    again = world.tessr(repo, "adopt", f"{CONFIG}#Journal", "--plan", "--json")
    assert (again.code, again.error()["code"]) == (1, "E-ADOPT-KNOWN"), again.out
    write_lf(repo / CONFIG, before + registry("diary", "DIA", "journal"))
    taken = world.tessr(repo, "adopt", f"{CONFIG}#journal", "--plan", "--json")
    assert (taken.code, taken.error()["code"]) == (1, "E-NAME-TAKEN"), taken.out


def test_the_hook_names_the_missing_key_of_a_staged_configuration_that_also_moves_a_storage(world, tmp_path):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"},
                           FORMS_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n", adopt=("docs/dec",))
    assert world.tessr(repo, "setup", "hooks").code == 0
    text = (repo / CONFIG).read_text("utf-8")
    assert text.count('prefix = "DEC"\n') == text.count('path = "docs/dec"') == 1, text
    write_lf(repo / CONFIG, text.replace('prefix = "DEC"\n', "").replace('path = "docs/dec"', 'path = "records"'))
    write_lf(repo / "docs/dec/later.md", "# Later\n")
    world.git(repo, "add", "-A")
    committed = run_bounded(["git", "commit", "-m", "Move the decisions"], cwd=repo, env={**world.env, **shim(tmp_path)},
                            capture_output=True, encoding="utf-8")
    printed = committed.stdout + committed.stderr
    assert committed.returncode != 0 and "E-ENGINE-INTERNAL" not in printed, printed
    assert "registries.dec.prefix" in printed and "withheld\tdocs/dec/later.md" in printed, printed
