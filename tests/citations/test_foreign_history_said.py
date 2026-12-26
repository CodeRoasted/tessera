"""What `check` and `fix` say of a rewrite of a foreign section that is not proved (ADR-33.2.6.3, ADR-26.2.5): the
candidate, its title, why its history does not prove it, and one command that reads it and writes nothing.

`pub` deleted the section `Second` from `@-1.2` with no line, wrote `First` there, then moved `First` to `@-1.3` with
its line; `priv` cites `pub::@-1.2` twice, from a tip that held `Second` there (`support.foreign_history`)."""

from __future__ import annotations

import re
import shutil

import pytest

from support import foreign_history as fh
from support.foreign_history import (MOVED, REPLACED, SECOND, Kept, Section, Step, cited, counted, followed, goes, moved,
                                     unproved)
from support.paste import printed_nexts
from support.scopes import CITING, spelled
from support.view import ok
from support.world import run_bounded, write_lf

TWICE = "# Notes\n\nSee pub::@-1.2.\n\nThen pub::@-1.2 again.\n"
CANDIDATE = spelled("tessr brief pub::@-1.3")


def replaced(world):
    """The fixture, its premise read: each Citation is refused with the rewrite that `First`'s line gives."""
    scopes = cited(world, REPLACED, TWICE)
    stale = world.tessr(scopes.priv, "check", "--json").json()["errors"]
    assert [(error["code"], error["location"]) for error in stale] == [
        ("E-CITE-STALE", f"{CITING}:3:5"), ("E-CITE-STALE", f"{CITING}:5:6")], stale
    return scopes


def refusals(err: str) -> list[str]:
    return [line for line in err.splitlines() if line.startswith("tessr: error[")]


def one_refusal(err: str) -> None:
    """`err` holds the one refusal of the two Citations, as the fixture's history has `fix` print it."""
    (said,) = refusals(err)
    assert said.startswith(spelled(f"tessr: error[E-CITE-STALE]: {CITING}:3:5: pub::@-1.2: ")), said
    for part in ('more than one section stood at @-1.2 ("First", "Second")', "and 1 more citation, in scope pub at ",
                 'takes "First" from @-1.2 to @-1.3'):
        assert spelled(part) in said, said
    lines = err.splitlines()
    (at,) = [number for number, line in enumerate(lines) if "did you mean:" in line]
    assert (lines[at].strip(), lines[at + 1].strip()) == (f"did you mean: {CANDIDATE}", '"First"'), err
    assert printed_nexts(err) == [CANDIDATE], err


def test_check_states_the_line_and_its_condition_and_fix_leaves_both_citations_with_one_refusal(world):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3, ADR-26.2.5
    scopes = replaced(world)
    for error in world.tessr(scopes.priv, "check", "--json").json()["errors"]:
        assert spelled('pub\'s .tessera/moves takes "First" from @-1.2 to @-1.3') in error["message"], error
        assert (error["expected"], error["next"]) == (spelled('pub::@-1.3, if you cited "First"'), "tessr fix"), error
    before, kept = world.tessr(scopes.priv, "check", "--fetched"), Kept(world, scopes)
    fixed = world.tessr(scopes.priv, "fix")
    unproved(fixed, 2)
    one_refusal(fixed.err)
    assert fh.notes_of(scopes) == spelled(TWICE) and not world.git(scopes.priv, "status", "--porcelain"), \
        "tessr fix wrote a file"
    kept.same("tessr fix")
    after = world.tessr(scopes.priv, "check", "--fetched")
    assert (after.code, after.out, after.err) == (before.code, before.out, before.err), "check says something else"


def test_the_plan_and_the_json_answer_list_what_is_not_proved(world):
    # refs: AC-draft-17c682-3, ADR-26.2.5
    scopes = replaced(world)
    planned = world.tessr(scopes.priv, "fix", "--plan")
    unproved(planned, 2, "tessr fix --plan", planned=True)
    one_refusal(planned.err)
    for argv in (("fix", "--plan", "--json"), ("fix", "--json")):
        answer = world.tessr(scopes.priv, *argv).json()
        assert [(item["code"], item["location"]) for item in answer["unproved"]] == [
            ("E-CITE-STALE", f"{CITING}:3:5"), ("E-CITE-STALE", f"{CITING}:5:6")], answer
        plan = answer["fix_plan"]
        assert [(item["location"], item["planned"]) for item in plan["rewrites"]] == [
            (f"{CITING}:3:5", False), (f"{CITING}:5:6", False)], plan
        assert (plan["diff"], plan["planned"], plan["not_planned"], answer["written"]) == ("", 0, 0, []), answer
    assert fh.notes_of(scopes) == spelled(TWICE)


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_the_next_line_of_a_rewrite_not_proved_pasted_in_a_shell_prints_the_candidate_s_title(world, shell):
    # refs: AC-draft-17c682-3
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")
    scopes = replaced(world)
    fixed = world.tessr(scopes.priv, "fix")
    unproved(fixed, 2)
    (line,) = printed_nexts(fixed.err)
    ran = run_bounded([shutil.which(shell), "-c", line], cwd=scopes.priv, env=world.env, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0 and "First" in ran.stdout and line == CANDIDATE, f"{line}\n{ran.stdout}{ran.stderr}"


def test_a_rewrite_not_proved_in_a_debt_file_is_printed_and_does_not_set_the_exit(world):
    # refs: AC-draft-17c682-3, ADR-26.2.5
    scopes = replaced(world)
    fh.in_debt(world, scopes, CITING)
    fixed = world.tessr(scopes.priv, "fix", CITING)
    assert fixed.code == 0 and counted(0, 0, 2) in fixed.out.splitlines(), f"exit {fixed.code}: {fixed.out}{fixed.err}"
    one_refusal(fixed.err)
    assert fh.notes_of(scopes) == spelled(TWICE)


def test_once_the_person_writes_the_address_check_passes_and_fix_has_nothing_to_do(world):
    # refs: AC-draft-17c682-3
    scopes = replaced(world)
    unproved(world.tessr(scopes.priv, "fix"), 2)
    write_lf(scopes.priv / CITING, spelled(TWICE.replace("@-1.2", "@-1.3")))
    ok(world.tessr(scopes.priv, "check"), "check of the addresses written by hand")
    fixed = world.tessr(scopes.priv, "fix")
    assert (fixed.code, fixed.out) == (0, counted(0, 0) + "\n"), fixed.out + fixed.err


PLANTED = "\x1b]0;planted\x07"


@pytest.mark.parametrize("where", ["git's words", "the titles"])
def test_no_byte_that_a_terminal_obeys_is_printed_of_a_history(world, where):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3
    first = Section(2, f"First{PLANTED}")
    scopes = followed(world, [moved(SECOND)] if where == "git's words" else [
        Step([Section(4, "Fourth")]), Step([first, Section(4, "Fourth")]), moved(first, beside=[Section(4, "Fourth")])])
    if where == "git's words":
        shim = fh.shimmed(world, scopes)
        shim.acts(1, "fail", says=f"fatal: {PLANTED} no such history")
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    assert ("no such history" if where == "git's words" else "more than one section stood at ") in found.err, found.err
    raw = sorted({letter for letter in found.out + found.err if ord(letter) < 32 and letter != "\n"})
    assert not raw, f"printed raw: {raw} in {found.err!r}"


def test_a_document_that_stood_at_a_path_with_a_line_feed_is_past_the_limits(world):
    # refs: AC-draft-17c682-3, ADR-33.2.6.2
    """`pub` moved the document to such a path and back."""
    odd, text = "docs/adr/odd\nname.md", fh.document(SECOND)
    scopes = followed(world, [fh.commits({fh.ENGINE_FILE: None, odd: text}, {odd: None, fh.ENGINE_FILE: text}),
                              moved(SECOND)])
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    assert "pub's history cannot be read whole (it is past the limits of fix)" in found.err, found.err
    assert fh.notes_of(scopes) == spelled("See pub::@-1.2.\n")


SHOWN = 200
"""The most characters that are printed of one title."""


@pytest.mark.parametrize("length", [SHOWN, SHOWN + 1])
def test_a_long_title_is_printed_as_its_first_200_characters_by_check_and_by_fix(world, length):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3
    """The title stands in the message, in `expected`, in the reason, and under the candidate."""
    title = "First " + "".join(chr(ord("a") + number % 26) for number in range(length - len("First ")))
    long, fourth = Section(2, title), Section(4, "Fourth")
    scopes = followed(world, [Step([fourth]), Step([long, fourth]), moved(long, beside=[fourth])])
    said = f'"{title[:SHOWN]}…"' if length > SHOWN else f'"{title}"'
    (stale,) = world.tessr(scopes.priv, "check", "--json").json()["errors"]
    fixed = world.tessr(scopes.priv, "fix")
    unproved(fixed, 1)
    (left,) = world.tessr(scopes.priv, "fix", "--json").json()["unproved"]
    taken = spelled(f"pub's .tessera/moves takes {said} from @-1.2 to @-1.3")
    assert taken in stale["message"] and stale["expected"] == spelled(f"pub::@-1.3, if you cited {said}"), stale
    for text in (world.tessr(scopes.priv, "check").err, fixed.err, left["message"]):
        assert taken in text and (length == SHOWN or title not in text), text
    for text in (fixed.err, left["message"]):
        assert spelled(f'more than one section stood at @-1.2 ({said}, "Second")') in text, text
    assert said in [line.strip() for line in fixed.err.splitlines()], fixed.err
    assert [f'"{found["title"]}"' for found in left["suggestions"]] == [said], left


def test_titles_of_more_than_1000_characters_in_all_end_with_how_many_more_there_are(world):
    # refs: AC-draft-17c682-3, ADR-33.2.6.3
    """Twelve titles of 150 characters stood there, and `Second`, which comes last: six of them are under 1,000."""
    titles = [f"A{number:02} {'t' * 146}" for number in range(12)]
    scopes = followed(world, [fh.commits(*({fh.ENGINE_FILE: fh.document(Section(2, title))} for title in titles),
                                         {fh.ENGINE_FILE: fh.document(SECOND)}), moved(SECOND)])
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    said = ", ".join(f'"{title}"' for title in titles[:6])
    assert spelled(f"more than one section stood at @-1.2 ({said} and 7 more)") in found.err, found.err


# -- why the history does not prove it, where it is not another section ---------------------------------------------

def test_the_error_of_git_is_given_with_the_user_and_the_password_of_a_url_removed(world):
    # refs: AC-draft-17c682-3
    """The fetch of the history fails with an error that git itself could write; the git here never hides a password, as
    some versions do."""
    scopes = cited(world, [MOVED])
    shim = fh.shimmed(world, scopes)
    world.tessr(scopes.priv, "fix", "--plan")
    fetches = [told["history"] for told in shim.started() if told["history"] and "fetch" in told["argv"]]
    assert fetches, "tessr fix fetched no history"
    shim.acts(fetches[0], "fail",
              says="fatal: unable to access 'https://someone:s3cret@example.invalid/pub.git/': no route\n"
                   "fatal: a second line")
    found = world.tessr(scopes.priv, "fix")
    unproved(found, 1)
    said = "pub's history cannot be read whole (fatal: unable to access 'https://example.invalid/pub.git/': no route)"
    assert said in found.err and not re.search("someone|s3cret|a second line", found.out + found.err), found.err


def test_an_object_of_the_history_that_is_missing_is_said_and_not_asked_for_again(world):
    # refs: AC-draft-17c682-3, AC-draft-17c682-2, ADR-33.2.6.2
    """After the last fetch of the read, its repository loses the contents of the version of `@-1` that `priv` cited."""
    scopes = cited(world, [Step([SECOND, Section(5, "Fifth")]), MOVED])
    world.git(scopes.pub_remote, "config", "uploadpack.allowFilter", "true")
    lost = world.git(scopes.pub, "rev-parse", spelled(f"HEAD~1:{fh.ENGINE_FILE}"))
    shim, kept = fh.shimmed(world, scopes), Kept(world, scopes)
    shim.acts(lists=True)
    world.tessr(scopes.priv, "fix", "--plan")
    fetches = [told["history"] for told in shim.started() if told["history"] and "fetch" in told["argv"]]
    assert fetches and lost in shim.objects()[-1]["blob"], "the read never held the version it is to lose"
    shim.acts(lists=True, loses_after=fetches[-1], loses=lost)
    found = world.tessr(scopes.priv, "fix")
    assert shim.acted and lost not in shim.objects()[-1]["blob"], "the object is still held"
    unproved(found, 1)
    assert "pub's history cannot be read whole (an object of it is missing)" in found.err, found.err
    assert len(shim.fetches()) == len(fetches), f"it was fetched again: {shim.fetches()}"
    assert fh.notes_of(scopes) == spelled("See pub::@-1.2.\n")
    kept.same("tessr fix")


@pytest.mark.parametrize("recorded", [False, True], ids=["a line with no body", "the same line with its body"])
def test_a_line_that_records_no_body_does_not_say_which_of_two_left(world, recorded):
    # refs: AC-draft-17c682-3, ADR-33.2.6.1
    """`First` stands at `@-1.2` with two bodies, after `Second` was renamed with its body kept. With the body recorded
    the same history proves the rewrite: the control."""
    edited = Section(2, "First", "The second section, edited.")
    scopes = cited(world, [Step([Section(2, "First", SECOND.words)]), Step([edited]),
                           Step([edited._replace(number=3)], [goes(edited, 3, body=recorded)])])
    found = world.tessr(scopes.priv, "fix")
    if recorded:
        fh.written(found, scopes, "See pub::@-1.3.\n")
        return
    unproved(found, 1)
    assert spelled('its line does not say which "First" left @-1.2') in found.err, found.err
    assert fh.notes_of(scopes) == spelled("See pub::@-1.2.\n")
