"""Every command that a text of the package prints is one that somebody judged: it reads, or it writes in the one form
named here with the reason why no work is lost under it and no file goes with it unnamed. A command with no judgement, a
folder or the whole tree named, a commit or a push that says less than what it takes: each is a finding. The forms whose
reason is a condition ("only where the path is free") have that condition run in the tests that the reason names."""

from __future__ import annotations

import ast
import functools
import re

import pytest

from support.paste import judge
from support.texts import constants, sources, texts

CONFIG = ".tessera/registries.toml"
PATHS = r"\{\}(?: \{\})*"
"""Paths that the engine writes, each its own word."""
COMMAND = re.compile(r"(?<![\w./<`-])(git|mv|cp|rm|ln|rsync|tee|dd|truncate|mkdir)(?= )"
                     r"((?: -C <[^>]+>| -[cC] \S+| --git-dir=\S+| (?:\{\})+(?:-c \S+)?(?= [a-z-]| \{\}-c )| (?:\{\})+(?=[a-z]))*) ?([^;&|\n]*)")
"""A program that may write a file, git's options before its verb, those that the engine fills in when it runs among
them, and its words up to the end of the command."""
REDIRECTS = re.compile(r"(?:^|&& |; |: )(?:tessr|git|cat|echo|printf)\b[^;&|\n]*?>>? ?\S")
"""A command whose answer goes to a file, read once what a reader fills and what a quote holds are gone (`FILLED`)."""
FILLED = re.compile(r"<[^<>]+>|\"[^\"]*\"|->|>=")

READS = {"blame", "cat-file", "check-ignore", "diff", "fsck", "grep", "log", "ls-files", "ls-remote", "merge-base", "rev-list", "rev-parse",
         "show", "status", "var", "version"}
"""The verbs of git that write nothing a reader works on."""

FORMS = {
    # what git keeps beside the files
    "git fetch": (r"(?:--unshallow|\{\}(?: \{\}(?::\{\})?)?|origin)?", "no ref is forced, so git refuses to lose a commit"),
    "git remote": (r"(?:add \S+ (?:\{\}|<[^>]+>)|rename \S+ \S+|set-head \S+ (?:--auto|<branch>\S*)|set-branches --add \{\} '\*').*",
                   "it writes git's own configuration"),
    "git config": (r"(?:\{\} <path>|user\.(?:name|email) \"<\w+>\"?)", "it writes git's own configuration"),
    "git replace": (r"--convert-graft-file", "it writes what git's graft file says as refs"),
    "git init": ("", "it creates a repository, and in one that stands writes over nothing"),
    "git symbolic-ref": (r"HEAD refs/heads/\{\}", "only for a branch with no commit"),
    "git update-ref": (r"(?:\{\}|refs/tessera/alloc/\{\}) \{\}(?: ?\{\}| '')?", "it names the value that it replaces, or creates the ref"),
    # what takes files into the history, or out to others
    "git add": (rf"(?:-f )?{PATHS}", "each file by its name"),
    "git commit": (r"-m \{\}(?: -- \{\})?", "the one writer adds the names wherever the index holds another file: "
                   "test_cli_printed_commits.py, test_cli_printed_refusals.py"),
    "git push": (r"(?:-u )?(?:\{\} \{\}(?::\{\})?|fork <branch>)", "one remote and one branch or ref, never forced"),
    # what writes over the files of the working tree
    "git checkout": (rf"(?:HEAD -- (?:\{{\}}|{re.escape(CONFIG)})|\{{\}}\^? -- \{{\}})",
                     "only where nothing stands at the path: test_cli_printed_refusals.py"),
    "git restore": (rf"--staged -- {PATHS}", "it takes a file out of the index and leaves the file"),
    "git mv": (r"(?:(?:-- )?(?:\{\}|<file>)(?: (?:\{\}/?|<[^>]+>/?))*)?", "git refuses to replace a file"),
    "mv": (r"-n(?: (?:-- )?(?:\{\}|<file>)(?: (?:\{\}/?|<[^>]+>/?))*)?", "-n replaces no file"),
    "mkdir": (r"-p (?:-- )?(?:\{\}|<folder>|docs/adr|~/\.config/fish/completions)", "it creates folders alone"),
    "git reflog": ("", "alone it reads; its other words, expire and delete, are no form"),
    "git reset": (r"--keep ORIG_HEAD", "git refuses it over an edit of a file that it would change"),
    "git merge": (r"(?:--ff-only |--no-edit (?:\{\})?)?\{\}(?:\{\})?", "git refuses it over an uncommitted change that it would lose"),
    "git pull": (r"\{\} \{\}", "it fetches and merges as git merge does"),
    "git switch": (r"(?:-c <branch>|\{\})", "git refuses it over an uncommitted change that it would lose"),
    "git revert": (r"--no-edit \{\}", "git refuses it over a staged file or an edit of a file that it writes"),
    "git update-index": (rf"(?:-q --refresh|(?:--no-assume-unchanged |--no-skip-worktree |\{{\}} )+-- {PATHS})", "it writes no file"),
    "git diff-tree": (rf"-p --binary --no-ext-diff \{{\}} \{{\}} -- {PATHS}", "it writes no file"),
    "git am": ("", "the name of an operation under way, and no command"),
    "git apply": (r"--index --whitespace=nowarn", "git refuses the whole patch over a later edit: test_cli_printed_undos.py"),
}
"""Each command that writes, its one form, and why it destroys no work and takes no file unnamed."""

REPAIR, GITIO, DENIED = "foundation/repair.py", "foundation/gitio.py", "foundation/denied.py"
HELD = {
    (REPAIR, ""): {
        "git init": (r"-q --bare \{\}(?:\{\})?", "the repair's own repository; in one that stands it changes no file"),
        "git fetch": (r"-q \{\} '\+refs/\*:refs/all/\*'|(?:-q --no-tags|--no-tags --no-write-fetch-head) --no-auto-maintenance \{\}",
                      "every ref goes into the repair's own repository; an object asked by its id writes no ref"),
        "git index-pack": (r"\{\}", "it writes the index of a whole pack again"),
    },
    (REPAIR, "into_new"): {
        "mkdir": (r"\{\}", "with no -p it stops the line where the folder stands: test_check_damaged_twice.py"),
        "mv": (r"\{\} \{\}/", "into the folder that the command before it has made: test_check_damaged_twice.py"),
    },
    ("registries/adoption.py", "removed_number_error"): {
        "mkdir": (r"\{\}", "with no -p it stops the line where the folder stands"),
        "mv": (r"\{\} \{\}/", "into the folder that the command before it has made: test_granting_kept_numbers.py"),
    },
    (REPAIR, "pack_line"): {
        "git pack-objects": (r"--all --keep-unreachable \{\} < /dev/null", "it writes new files alone"),
        "mv": (r"\{\} \{\}/?", "into the repair's own folder, where mv refuses a pack that is not empty, then to the name that "
                               "this move has freed: test_check_damaged_twice.py"),
    },
    (REPAIR, "store_line"): {"mv": (r"\{\} \{\}(?:\{\})?", "only where the store has no folder of packs")},
    ("citations/rewritten.py", ""): {
        "mv": (r'"\$\(git rev-parse --git-path SQUASH_MSG\)" "\$\(git rev-parse --git-path MERGE_MSG\)"',
               "two files of git's own: it replaces the list of the files in conflict alone: test_cli_squash_hook.py"),
    },
    ("foundation/hooksfolder.py", "refusing"): {
        "git config": (r"--show-origin core\.hooksPath", "a name with no value after it: git reads the setting and says which file holds it"),
    },
    (GITIO, "_rewritten"): {"git symbolic-ref": (r"HEAD refs/heads/<branch>\{\}", "only for a HEAD that git cannot read; it writes "
                                                                              "no other file")},
    ("foundation/cloneowner.py", "trusting"): {"git config": ("", "where the refusal is located: the name of git's command alone")},
    (DENIED, "_swapped"): {
        "mkdir": (r"tessera\.\{\}\.new", "with no -p it stops the line where the folder stands: test_engine_accounts_copy.py"),
        "cp": (r"-RP \{\} tessera\.\{\}\.new", "into the folder that the command before it has made"),
        "mv": (r"tessera tessera\.\{\}|tessera\.\{\}\.new tessera \)", "to a name that nothing held when it was printed, then to the "
                                                                       "name that this move has freed: test_engine_accounts_copy.py"),
    },
    (DENIED, "writable"): {
        "cp": (r'-RP "\$p" "\$p\.\{\}\.new"', "only where nothing stands at that name: the line asks it first"),
        "mv": (r'"\$p" "\$p\.\{\}"|"\$p\.\{\}\.new" "\$p"', "to a name that nothing held when it was printed, then to the name that this "
                                                             "move has freed: test_engine_accounts_killed.py"),
    },
    (DENIED, "killed"): {"mv": (r"\{\} \{\}", "only where nothing stands at the place, a folder of git's or a file that its next "
                                               "command writes again: test_engine_accounts_killed.py")},
    (DENIED, "_left"): {"git worktree": ("repair", "it writes where the worktrees and their repository find each other")},
    (DENIED, "last_answer"): {"git worktree": (r"repair \{\}", "it writes where the worktrees and their repository find each other")},
    (GITIO, "merge_heads"): {"git merge": (r"--quit", "it keeps the index and every file: test_cli_printed_during_a_merge.py")},
    ("registries/converge.py", "allow_row"): {
        "git rm": (r"--cached", "the one file named after it, which stays on the disk, and git refuses it where the index alone "
                   "holds a text: test_cli_linked_storage.py"),
    },
}
"""The forms of the lines about git's own files, those that repair its store among them (ADR-29.2.5), each admitted in its module, or its function,
alone, where it replaces the general one."""

LEDGER = "registries/ledger.py"
JOINED = {("recovery/clear.py", "_undo", "git push {}"): "one remote, then one refspec for each ref: AC-462 reads the line",
          (LEDGER, "deletion", "git push {} {} {}"): "it deletes one ref, under a lease on the value read: ADR-1.2, ADR-13.2",
          (LEDGER, "deletion", "git update-ref -d {} {}"): "it deletes one ref while it holds the value read: ADR-1.2, ADR-13.2"}
"""Each text whose words a list, or the function that writes it, completes, by that function: the text as it stands, and no
form."""

PROSE = ("git restore could not", "git apply applies", "git fetch and git pull", "git pull bring", "git fetch it would",
         "git fetch from fetching", "git branch name", "git commit would", "git merge would", "git reset may", "git rm --cached ")
"""Sentences that name a git command and print none."""

TIED = {(DENIED, "last_answer", r"printf 'gitdir: %s\n' {} > {}"): "the link of a worktree, which git worktree repair writes too",
        (DENIED, "last_answer", r"printf '%s\n' {} > {}"): "the mark of the clone that the copy replaces, a file of tessr's own"}
"""Each redirection that ties a copy of the clone to what names the old one: test_engine_accounts_copy.py runs them."""

FISH = "tessr system completion fish > "
"""The one redirection printed: it writes the completion file that its own line names, which `tessr` alone writes."""


@functools.cache
def package() -> tuple[dict[str, str], dict[str, str]]:
    """The package's modules, read once, and their constants."""
    modules = sources()
    return modules, constants(modules)


@functools.cache
def printed(source: str) -> tuple[tuple[str, str], ...]:
    """Each text of a module, its constants written in it, with the function that holds it."""
    return tuple((function, text) for _, function, text in texts(source, package()[1]))


def words(tail: str) -> str:
    """The words of a command, without the prose or the quote that ends it."""
    return re.split(r"[`\"]?(?:, |\. |: |\)|$)", tail, maxsplit=1)[0].strip().rstrip("`.")


def unjudged(modules: dict[str, str]) -> list[str]:
    """Each command of the package's texts that no form admits, or that no judgement names."""
    found = []
    for name, source in modules.items():
        for function, text in printed(source):
            place = f"{name}: in {function}"
            if REDIRECTS.search(FILLED.sub("", text)) and FISH not in text and (name, function, text) not in TIED:
                found.append(f"{place}: a file written over by a redirection: {text!r}")
            for read in COMMAND.finditer(text):
                program, tail = read[1], read[3]
                if program == "git":
                    verb, _, tail = tail.partition(" ")
                    verb = verb.strip("`.,:)'\"")
                    if verb not in judge()._verbs()["git"]:
                        continue  # a sentence about git
                    if verb in READS:
                        continue
                    program = f"git {verb}"
                command = f"{program} {tail}"
                if command.startswith(PROSE) or (name, function, command) in JOINED:
                    continue
                form = {**FORMS, **HELD.get((name, ""), {}), **HELD.get((name, function), {})}.get(program)
                if form is None:
                    found.append(f"{place}: a command that nobody judged: {command!r}")
                elif not any(re.fullmatch(form[0], read) for read in (words(tail), tail)):
                    found.append(f"{place}: no form admits it: {command!r}")
        found.extend(bare_moves(name, source))
    return found


def bare_moves(name: str, source: str) -> list[str]:
    """A choice of the word before a path between `git mv` and `mv` with no `-n`."""
    return [f"{name}:{node.lineno}: a move that replaces a file: mv" for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.IfExp) for word in (node.body, node.orelse)
            if isinstance(word, ast.Constant) and word.value == "mv"]


@pytest.mark.parametrize("planted, what", [
    ('f"mv {path} {to}"', "no form admits"),
    ('f"mv -- {path} {to}"', "no form admits"),
    ('f"mv -f {path} {to}"', "no form admits"),
    ("f\"{'git mv' if tracked else 'mv'} {path} {to}\"", "a move that replaces"),
    ('f"git mv -f {path} {to}"', "no form admits"),
    ('f"git restore --staged --worktree -- {path}"', "no form admits"),
    ('f"git restore -- {path}"', "no form admits"),
    ('"git restore --staged -- ."', "no form admits"),
    ('f"git checkout --conflict=diff3 -- {path}"', "no form admits"),
    ('f"git checkout {ref} -- {REGISTRIES_FILE}"', "no form admits"),
    ('f"git checkout {ref} -- .tessera"', "no form admits"),
    ('f"git checkout {ref}"', "no form admits"),
    ('"git checkout ."', "no form admits"),
    ('f"git switch -f {branch}"', "no form admits"),
    ('f"git switch --discard-changes {branch}"', "no form admits"),
    ('f"git reset --hard {ref}"', "no form admits"),
    ('"git reset --merge ORIG_HEAD"', "no form admits"),
    ('"git merge --abort"', "no form admits"),
    ('"git clean -fd"', "nobody judged"),
    ('"git stash push"', "nobody judged"),
    ('f"git rm -- {path}"', "nobody judged"),
    ('f"git rebase {ref}"', "nobody judged"),
    ('f"git apply {patch}"', "no form admits"),
    ('f"rm -rf {path}"', "nobody judged"),
    ('f"cp {path} {to}"', "nobody judged"),
    ('f"git show {ref}:{path} > {path}"', "a redirection"),
    ('"git add ."', "no form admits"),
    ('"git add -A"', "no form admits"),
    ('"git add docs"', "no form admits"),
    ('f"git add {folder}/"', "no form admits"),
    ('f"git commit -a -m {message}"', "no form admits"),
    ('f"git commit -am {message}"', "no form admits"),
    ('"git commit --no-edit"', "no form admits"),
    ('f"git commit --no-verify -m {message}"', "no form admits"),
    ('f"git commit --amend -m {message}"', "no form admits"),
    ('"git push"', "no form admits"),
    ('f"git push {remote}"', "no form admits"),
    ('f"git push --force {remote} {branch}"', "no form admits"),
    ('f"git push {remote} +{oid}:{ref}"', "no form admits"),
    ('f"git push {remote} :{ref}"', "no form admits"),
    ('f"git push --all {remote}"', "no form admits"),
    ('f"git fetch {remote} +{ref}:{ref}"', "no form admits"),
    ('f"git -C {top} clean -fd"', "nobody judged"),
    ('f"git {leads}clean -fd"', "nobody judged"),
    ('f"git {leads}update-ref -d {ref}"', "no form admits"),
    ('f"git {apart}-c include.path={config} fetch -q {source} \'+refs/*:refs/heads/*\'"', "no form admits"),
    ('f"git {leads}{graph} reset --hard"', "no form admits"),
    ('f"git {leads}{graph} -c core.bare=false reset --hard"', "no form admits"),
    ('f"git --git-dir={folder} gc --prune=now"', "nobody judged"),
    ('f"git {leads}index-pack {pack}"', "nobody judged"),
    ('"git merge --quit"', "no form admits"),
    ('"git reflog expire --expire=now --all"', "no form admits"),
    ('f"git reflog delete {entry}"', "no form admits"),
    ("'mv \"$(git rev-parse --git-path SQUASH_MSG)\" \"$(git rev-parse --git-path MERGE_MSG)\"'", "no form admits"),
    ('f"mkdir {folder}"', "no form admits"),
    ('f"git init -q --bare {folder}"', "no form admits"),
])
def test_the_search_finds_each_command_that_destroys_or_takes_too_much(planted, what):
    # refs: ADR-26.2.24.2
    found = unjudged({"engine/planted.py": f"def say():\n    return f'to do it: ' + {planted} + '; or keep it'\n"
                      if "if tracked" not in planted else f"def say():\n    return {planted}\n"})
    assert len(found) == 1 and what in found[0], found


@pytest.mark.parametrize("name, function, planted", [
    (REPAIR, "aside", 'f"mv {path} {kept}"'),
    (REPAIR, "aside", 'f"mv {path} {kept}/"'),
    (REPAIR, "into_new", 'f"mkdir -p {folder} && mv {path} {folder}/"'),
    (REPAIR, "into_new", 'f"mkdir {folder} && mv -f {path} {folder}/"'),
    (REPAIR, "into_new", 'f"mkdir {folder} && mv {path} {folder}"'),
    (REPAIR, "pack_line", 'f"git {apart}fetch -q {source} \'+refs/*:refs/*\'"'),
    (REPAIR, "pack_line", 'f"git {leads}pack-objects --all {to} && git {leads}prune-packed"'),
    (REPAIR, "object_line", 'f"git {leads}pack-objects --all --keep-unreachable {to} < /dev/null"'),
    ("citations/rewritten.py", "", "'mv \"$(git rev-parse --git-path SQUASH_MSG)\" \"$(git rev-parse --git-path MERGE_MSG)\" && '"
                                   "'git commit --no-edit'"),
    ("citations/rewritten.py", "", "'mv \"$(git rev-parse --git-path SQUASH_MSG)\" docs/kept.md'"),
    ("foundation/hooksfolder.py", "refusing", 'f"git config core.hooksPath {folder}"'),
    ("foundation/hooksfolder.py", "refusing", 'f"git config --show-origin core.hooksPath {folder}"'),
    ("foundation/hooksfolder.py", "refusing", '"git config --unset core.hooksPath"'),
    ("foundation/hooksfolder.py", "makeable", '"git config --show-origin core.hooksPath"'),
    (GITIO, "merge_heads", '"end the merge: git merge --abort"'),
    ("registries/converge.py", "allow_row", '"git rm"'),
    ("registries/converge.py", "allow_row", '"git rm -f --cached"'),
    ("registries/converge.py", "allow_row", '"git rm -r --cached"'),
    ("registries/converge.py", "allow_storage", '"git rm --cached"'),
    (LEDGER, "deletion", 'f"git push --force {remote} {gone}"'),
    (LEDGER, "deletion", 'f"git push {remote} {gone}{more} --force"'),
    (LEDGER, "deletion", 'f"git update-ref -d {ref}"'),
    (LEDGER, "foreign_head", 'f"git push {lease} {remote} {gone}"'),
    (LEDGER, "foreign_head", 'f"git update-ref -d {ref} {value}"'),
])
def test_a_form_of_the_repair_lines_is_admitted_in_its_own_place_alone(name, function, planted):
    # refs: ADR-26.2.24.2, ADR-29.2.5
    assert unjudged({name: f"def {function}():\n    return {planted}\n" if function else f"LINE = {planted}\n"}), "admitted"


def test_the_search_passes_each_form_that_was_judged():
    # refs: ADR-26.2.24.2
    held = ('f"mv -n -- {a} {b}"', "f\"{'git mv' if tracked else 'mv -n'} {a} {b}\"", 'f"git checkout HEAD -- {REGISTRIES_FILE}"',
            'f"git checkout {ref} -- {path}"', 'f"git restore --staged -- {path}"', 'f"git add {path} && git commit -m {m} -- {path}"',
            'f"git push {remote} {branch}"', '"git reset --keep ORIG_HEAD"', 'f"git diff {ref} -- {path}"')
    found = unjudged({"engine/planted.py": "".join(f"def say{at}():\n    return {text}\n" for at, text in enumerate(held))})
    assert found == [], "\n".join(found)


def test_every_command_that_the_package_prints_is_one_that_was_judged():
    # refs: ADR-26.2.24.2, AC-39
    modules, _ = package()
    read = [found[0] for source in modules.values() for _, text in printed(source) for found in COMMAND.finditer(text)]
    assert len(read) > 100 and any("git push" in text for text in read), "the premise: the commands are read"
    found = unjudged(modules)
    assert found == [], f"{len(found)} of {len(read)}:\n" + "\n".join(found)


def test_each_text_that_a_list_completes_is_still_written():
    # refs: ADR-26.2.24.2
    """An allowance for a text that the package no longer holds would admit the next one written there."""
    held = {(name, function, f"{found[1]} {found[3]}") for name, source in package()[0].items()
            for function, text in printed(source) for found in COMMAND.finditer(text)}
    assert [key for key in JOINED if key not in held] == []
