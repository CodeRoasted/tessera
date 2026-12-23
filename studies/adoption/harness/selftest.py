#!/usr/bin/env python3
"""Proves that the harness detects: plants faults in a copy of a real repository, replays them, and checks that each is
recorded at the commit that made it. `python3 -I selftest.py --src <govuk-aws bare repository> --out <folder>`"""
import argparse
import importlib.util
import json
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("trial", HERE / "trial.py")
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)

ADR = "docs/architecture/decisions"
GUIDE = "docs/guides/planted.md"
CONFIG = f"""schema = 15

[project]
name = "govuk-aws"

[allocator]
remote = "origin"

[registries.decisions]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "{ADR}"
file_name = "{{n:04}}-{{title}}.md"
"""
failures = []


def expect(what: str, true: bool, found="") -> None:
    print(f"{'ok  ' if true else 'FAIL'} {what}{'' if true else f': {found}'}")
    if not true:
        failures.append(what)


def plant(source: Path, folder: Path, env: dict) -> tuple[Path, dict[str, str]]:
    """A bare repository holding `source`'s history and a synthetic window, and each planted commit by name."""
    work, bare, made = folder / "work", folder / "planted.git", {}
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)

    def git(*args, where=work):
        done = subprocess.run(["git", *args], cwd=where, env=env, capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"git {args}: {done.stderr}")
        return done.stdout.strip()

    def commit(name):
        git("add", "-A")
        git("commit", "-q", "-m", name)
        made[name] = git("rev-parse", "HEAD")

    def write(path, text, add=False):
        full = work / path
        full.write_text((full.read_text() if add else "") + text)

    git("clone", "-q", "--shared", str(source), str(work), where=folder)
    git("config", "user.name", "planter"), git("config", "user.email", "planter@example.invalid")
    git("checkout", "-q", "-B", "main")
    made["start"] = git("rev-parse", "HEAD")
    link = "../architecture/decisions/"
    write(GUIDE, f"# Planted\n\nAs ADR-23 says, see [data]({link}0023-use-separate-data-repository.md).\n\n"
                 f"Layout: [ten]({link}0010-terraform-directory-structure.md).\n\n"
                 "L'été, déjà décidé: ADR-12 et `ADR-13`, ADR 14.\n")
    commit("clean guide")
    write(GUIDE, "\nBroken: ADR-99.\n", add=True), commit("broken citation")  # tessr:ignore an id of the planted copy, not of this repository
    write(GUIDE, "\nA harmless line.\n", add=True), commit("same file again")
    (work / ADR / "0023-use-separate-data-repository.md").unlink()
    commit("delete cited document")
    write(f"{ADR}/0033-second.md", "# 33. Second\n\nTwo documents, one number.\n"), commit("duplicate number")
    git("mv", f"{ADR}/0010-terraform-directory-structure.md", f"{ADR}/0010-layout.md"), commit("rename cited document")
    git("mv", f"{ADR}/0011-migration-strategy.md", f"{ADR}/0011-plan.md")
    text = (work / ADR / "0011-plan.md").read_text()
    write(f"{ADR}/0011-plan.md", text.replace("strategy", "plan") + "\nEdited.\n"), commit("rename and edit")
    write(f"{ADR}/0040-new.md", "# 40. New\n\nText.\n"), write(GUIDE, "\nSee ADR-40.\n", add=True)  # tessr:ignore an id of the planted copy, not of this repository
    commit("new document and its citation")
    kept = (work / GUIDE).read_text()
    write(GUIDE, kept.replace("ADR-99", "ADR-9")), commit("repair")  # tessr:ignore an id of the planted copy, not of this repository
    write(GUIDE, kept), commit("broken again")
    git("checkout", "-q", "-b", "side"), write("docs/guides/side.md", "# Side\n\n[gone](nowhere.md)\n")
    git("add", "-A"), git("commit", "-q", "-m", "on the side branch"), git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "-m", "merge with a broken link", "side")
    made["merge with a broken link"] = git("rev-parse", "HEAD")
    git("clone", "-q", "--bare", "--shared", str(work), str(bare), where=folder)
    return bare, made


def run(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(HERE / "trial.py"), *map(str, args)], text=True)


def engines(folder: Path) -> list[int]:
    return [pid for clone in (folder / "trees").glob("*/*") for pid in trial.engine_processes(clone)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    env = trial.environment(out / "home")
    bare, made = plant(Path(args.src).resolve(), out / "planted", env)
    names = {sha: name for name, sha in made.items()}
    config = out / "registries.toml"
    config.write_text(CONFIG)
    common = ("--out", out / "trial", "--config", config)
    run("prepare", *common, "--src", bare, "--from-sha", made["start"], "--to-sha", made["merge with a broken link"])
    run("replay", *common)
    replay = json.loads((out / "trial/replay.json").read_text())
    refusals = json.loads((out / "trial/replay/refusals.json").read_text())
    commits = {names[c["commit"]]: c for c in map(json.loads, (out / "trial/replay/commits.jsonl").read_text().splitlines())}
    at: dict[str, list] = {name: [] for name in made}
    for item in refusals:
        at[names[item["commit"]]].append(item)
    seen = {name: sorted((i["code"], i["file"].rsplit("/", 1)[-1]) for i in items) for name, items in at.items()}
    planted = "planted.md"
    wanted = {
        "clean guide": [], "broken citation": [("E-CITE-UNKNOWN", planted)], "same file again": [],
        "delete cited document": [("E-ENTRY-UNBOUND", "0023-use-separate-data-repository.md"), ("E-LINK-TARGET", planted)],
        "duplicate number": [("E-ENTRY-UNREGISTERED", "0033-second.md")],
        # The project's own ADR 17 links ADR 10 twice, so the planted rename breaks those two as well.
        "rename cited document": [("E-LINK-TARGET", "0017-terraform-data-structure.md")] * 2 + [("E-LINK-TARGET", planted)],
        "rename and edit": [("E-ENTRY-UNBOUND", "0011-migration-strategy.md"), ("E-ENTRY-UNREGISTERED", "0011-plan.md")],
        "new document and its citation": [("E-CITE-UNKNOWN", planted), ("E-ENTRY-UNREGISTERED", "0040-new.md")],
        "repair": [], "broken again": [("E-CITE-UNKNOWN", planted)],
        "merge with a broken link": [("E-LINK-TARGET", "side.md")]}
    for name, codes in wanted.items():
        expect(f"{name}: {codes or 'nothing new'}", seen[name] == codes, seen[name])
    expect("an old finding is not recorded twice", commits["same file again"]["verdict"] == "refused_for_older_findings",
           commits["same file again"]["verdict"])
    expect("the repair is seen", commits["repair"]["findings_gone"] == 1, commits["repair"])
    expect("the duplicate's adoption fails, and says so", [i["followed"]["worked"] for i in at["duplicate number"]]
           == [False], at["duplicate number"])
    for name in ("rename and edit", "new document and its citation"):
        expect(f"{name}: the printed next: clears it", all(i["cleared_by_following"] for i in at[name]), at[name])
    expect("the renames are listed", [r["to"].rsplit("/", 1)[-1] for c in commits.values() for r in c["document_renames"]]
           == ["0010-layout.md", "0011-plan.md"], [c["document_renames"] for c in commits.values()])
    expect("the hook missed nothing the whole check finds", replay["missed_by_hook"] == 0, replay["missed_by_hook"])
    expect("the closing check agrees with the replay", replay["closing_check"]["equals_the_replay_state"],
           replay["closing_check"])
    expect("every refusal has a null class", all(i["class"] is None for i in refusals))

    print("-- the hook git runs prints what the replay ran")
    recorder = trial.Recorder(out / "hook", env)
    with trial.Tree(out / "trial/trees/hook", "planted", env, 600) as tree:
        tree.create(recorder, bare, made["clean guide"])
        (tree.clone / ".tessera").mkdir()
        (tree.clone / ".tessera/registries.toml").write_text(CONFIG)
        recorder.git(tree.clone, "add", "-A"), recorder.git(tree.clone, "commit", "-q", "-m", "configuration")
        recorder.git(tree.clone, "push", "-q", "origin", "main")
        recorder.tessr(tree.clone, "setup", "converge")
        with open(tree.clone / GUIDE, "a") as file:
            file.write("\nBroken: ADR-99.\n")  # tessr:ignore an id of the planted copy, not of this repository
        recorder.git(tree.clone, "add", "-A")
        ran = recorder.tessr(tree.clone, "system", "pre-commit", extra={"GIT_INDEX_FILE": str(tree.clone / ".git/index")})
        recorder.tessr(tree.clone, "setup", "hooks")
        real = trial.execute(["git", "commit", "-m", "x"], tree.clone, env, 120)
    same = [re.sub(r"\s+", " ", text) for text in (ran.out + ran.err, real.out + real.err)]
    expect("the installed hook refuses with the same text", ran.code == real.code == 1 and same[0] == same[1], same)

    print("-- the census")
    run("prepare", *common, "--src", bare, "--commit", made["clean guide"], "--from-sha", made["start"],
        "--to-sha", made["merge with a broken link"])
    run("land", *common), run("citations", *common)
    places = [o for o in json.loads((out / "trial/citations/occurrences.json").read_text()) if o["file"] == GUIDE]
    got = {o["match"]: (o["read"], o["in_markdown_code"]) for o in places if o["pattern"] == "ADR n"}
    expect("read after accents, unread in code, unread with a space",
           got == {"ADR-23": (True, False), "ADR-12": (True, False), "ADR-13": (False, True), "ADR 14": (False, False)}, got)

    print("-- limits, and engines")
    run("replay", *common, "--commit-limit", "0.05", "--max-commits", "2")
    value = json.loads((out / "trial/replay.json").read_text())
    expect("a commit over its limit is no pass", value["verdicts"] == {"timeout": 2}, value["verdicts"])
    run("replay", *common, "--total-limit", "2")
    value = json.loads((out / "trial/replay.json").read_text())
    expect("a stopped replay says where", not value["complete"] and "stopped at commit" in value["stopped"], value["stopped"])
    print(f"     {value['stopped']}")
    process = subprocess.Popen([sys.executable, "-I", str(HERE / "trial.py"), "replay", *map(str, common)])
    until = time.monotonic() + 60
    while not engines(out / "trial") and time.monotonic() < until:
        time.sleep(0.1)
    alive = len(engines(out / "trial"))
    process.send_signal(signal.SIGTERM)
    process.wait(60)
    expect("a terminated run had an engine, and leaves none", alive > 0 and not engines(out / "trial"), alive)
    print(f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
