"""A fragment that differs from one anchor by letter case alone is refused, its `next:` naming that anchor (site-links C6,
`studies/adoption/designs/site-links-contract.md`, not minted): in every repository, with no key."""

from __future__ import annotations

from support.fixing import offered
from support.sites import check, configuration, ok, project, shown, write

ANCHOR = "E-LINK-ANCHOR"
PAGE = "docs/page.md"
OTHER_NEXT = "correct the fragment, or add the heading or the anchor it names"


def page(link: str, body: str = "## Trouble shooting") -> dict[str, str]:
    return {PAGE: f"# Page\n\n[x]({link})\n\n{body}\n"}


def named(anchor: str) -> str:
    return f"correct the fragment to #{anchor}, or add the heading or the anchor it names"


def test_the_next_line_names_the_one_anchor_that_differs_by_case(world):
    """site-links C6: the verdict, the code and the message stay, and the `next:`, done, ends the finding."""
    repo = project(world, configuration(), page("#Trouble-Shooting"))
    refused = world.tessr(repo, "check")
    assert refused.code == 1 and refused.err == (
        f"tessr: error[E-LINK-ANCHOR]: {PAGE}:3:1: the link to #Trouble-Shooting: {PAGE} holds no anchor "
        f"#Trouble-Shooting; expected a heading's anchor or an HTML id or name of {PAGE}, found #Trouble-Shooting.\n"
        f"  next: {named('trouble-shooting')}\n"), shown(refused)
    assert [error["rewrites"] for error in offered(world, repo)] == [[]], "two ways, so fix plans none"
    write(repo, page("#trouble-shooting"))
    assert ok(world.tessr(repo, "check")).err == ""


def test_the_anchor_is_written_as_the_page_writes_it(world):
    """site-links 2.3: the anchor holds the capitals here, so a `next:` that writes the link in lower case is wrong; and
    the page may be another file."""
    repo = project(world, configuration(), {**page("other.md#foo"), "docs/other.md": '# Other\n\n<a id="Foo"></a>\n'})
    errors = check(world, repo, "worktree").json()["errors"]
    assert [(error["code"], error["next"]) for error in errors] == [(ANCHOR, named("Foo"))], errors


def test_two_anchors_that_differ_by_case_or_none_name_neither(world):
    """site-links C6: `#FOO` beside `Foo` and `foo`; and a fragment no case explains."""
    anchors = '<a id="Foo"></a>\n<a id="foo"></a>\n\n## Trouble shooting'
    repo = project(world, configuration(), page("#FOO", anchors))
    for link in ("#FOO", "#nothing"):
        write(repo, page(link, anchors))
        errors = offered(world, repo)
        assert [(error["code"], error["next"], error["rewrites"]) for error in errors] == [(ANCHOR, OTHER_NEXT, [])]
    write(repo, page("#TROUBLE-shooting", anchors))
    assert [error["next"] for error in check(world, repo, "worktree").json()["errors"]] == [named("trouble-shooting")]
