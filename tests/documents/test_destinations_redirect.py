"""AC-347 (ADR-26.2.21): a file of a duplicate is a redirect to another file of it when its body, after its front
matter, is one paragraph (link reference definitions aside) writing at least one link, and every link resolves to that
one other file. The mark reads no word, no front-matter field, no size and no URL.

The fixture is AC-347's: `text/2071-a.md` and `text/2071-b.md` state `RFC-2071`; `text/0001-one.md` states a number
no other file states."""

from __future__ import annotations

import pytest

from tessr.documents.destinations import redirect

A = "text/2071-a.md"
B = "text/2071-b.md"
PAIR = (A, B)
RECORD = b"# Impl trait\n\nThe record.\n\nIts second paragraph.\n"


@pytest.mark.parametrize("variant, body", [
    ("one line", "Moved to [2071-a.md](2071-a.md).\n"),
    ("front matter before the line", "---\ntitle: alias\n---\nMoved to [2071-a.md](2071-a.md).\n"),
    ("three trailing blank lines", "Moved to [2071-a.md](2071-a.md).\n\n\n\n"),
    ("a ./ path and a fragment", "Moved to [the summary](./2071-a.md#summary).\n"),
    ("a reference link, its definition after", "Moved to [the record][1].\n\n[1]: 2071-a.md\n"),
    ("an image to the same file", "![moved](2071-a.md) Moved to [2071-a.md](2071-a.md).\n"),
    ("a root-led path", "Moved to [2071-a.md](/text/2071-a.md).\n"),
    ("a percent-encoded path", "Moved to [2071-a.md](2071%2Da.md).\n"),
])
def test_ac347_a_one_paragraph_body_linking_only_another_file_of_the_duplicate_is_a_redirect(variant, body):
    found = redirect(B, body.encode("utf-8"), PAIR)
    assert found == A, f"{variant}: {B} holding {body!r} should be a redirect to {A}, found {found!r}"


@pytest.mark.parametrize("variant, body", [
    ("an https URL to the same file", "Moved to [2071-a.md](https://github.com/o/r/blob/main/text/2071-a.md).\n"),
    ("a scheme-relative URL naming the path", "Moved to [2071-a.md](//text/2071-a.md).\n"),
    ("a relative link beside a URL", "Moved to [2071-a.md](2071-a.md), mirrored at [it](https://example.org/a).\n"),
    ("a heading before the line", "# Moved\n\nMoved to [2071-a.md](2071-a.md).\n"),
    ("a second paragraph after it", "Moved to [2071-a.md](2071-a.md).\n\nSee also the discussion.\n"),
    ("a second target in the paragraph", "Moved to [2071-a.md](2071-a.md), after [one](0001-one.md).\n"),
    ("no link", "Moved to 2071-a.md.\n"),
    ("front matter status: Moved, no link", "---\nstatus: Moved\n---\nMoved.\n"),
    ("a link to itself", "This is [2071-b.md](2071-b.md).\n"),
    ("a link to its own fragment", "See [below](#summary).\n"),
    ("a reference definition alone", "[1]: 2071-a.md\n"),
    ("an empty file", ""),
    ("a list holding the link", "- Moved to [2071-a.md](2071-a.md).\n"),
    ("a link to a file of no duplicate", "See [one](0001-one.md).\n"),
    ("a reference definition to another file", "Moved to [the record][1].\n\n[1]: 2071-a.md\n[2]: 0001-one.md\n"),
])
def test_ac347_anything_else_is_no_redirect(variant, body):
    found = redirect(B, body.encode("utf-8"), PAIR)
    assert found is None, f"{variant}: {B} holding {body!r} should be no redirect, found a redirect to {found!r}"


def test_ac347_two_files_that_link_only_each_other_are_both_redirects():
    a = b"Moved to [2071-b.md](2071-b.md).\n"
    b = b"Moved to [2071-a.md](2071-a.md).\n"
    assert (redirect(A, a, PAIR), redirect(B, b, PAIR)) == (B, A), "a mutual pair marks each file, a chain is not followed"


def test_ac347_the_record_itself_is_no_redirect():
    assert redirect(A, RECORD, PAIR) is None, f"{A}, a heading and two paragraphs, was marked"


def test_ac347_a_file_of_no_duplicate_is_never_marked():
    """`redirect` is asked only of a duplicate's files, and its target must be one of them: a file linking a file of a
    duplicate from outside it names no other path of its own list."""
    found = redirect("text/0001-one.md", b"See [2071-a.md](2071-a.md).\n", ("text/0001-one.md",))
    assert found is None, f"text/0001-one.md, of no duplicate, was marked a redirect to {found!r}"
