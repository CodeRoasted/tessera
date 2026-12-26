"""Where a markdown link's destination points, read from the destination alone (ADR-8.2), and the one reading of a
file's body built on it, the redirect of a duplicate (ADR-26.2.21).

- **The target** (`resolve`): a destination with a URI scheme or starting with `//` is external, and has none; else its
  path, up to its `?` or `#`, percent-decoded and resolved against the linking file's folder (against the repository
  root when it starts with `/`; an empty path is the file itself), with its fragment, percent-decoded. `check`'s arm
  C5 judges that target (`citations.links`); this module never reads a tree.
- **A redirect** (`redirect`): a file of a duplicated number whose body, after the front matter it opens with,
  holds exactly one block, a paragraph (link reference definitions aside), writes at least one link, and every link
  of it resolves to one same other file of that duplicate. No word of the prose, no front-matter field, no size and no
  URL is read."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Collection
from dataclasses import dataclass
from urllib.parse import unquote

from .markdown import parse, written_links

SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
_ABOVE_ROOT = ".."
PARAGRAPH = "paragraph"


@dataclass(frozen=True)
class Resolved:
    """Where a relative destination points: the repository path (`..`-led when above the root, `""` the root) and
    the decoded fragment, None when the destination has none."""

    path: str
    fragment: str | None

    @property
    def above_root(self) -> bool:
        return self.path == _ABOVE_ROOT or self.path.startswith(_ABOVE_ROOT + "/")


def resolve(source: str, destination: str) -> Resolved | None:
    """The target of `destination` written in the file `source`, None for an external destination."""
    if SCHEME.match(destination) or destination.startswith("//"):
        return None
    written, has_fragment, fragment = destination.partition("#")
    written = unquote(written.split("?", 1)[0], errors="surrogateescape")
    decoded = unquote(fragment, errors="replace") if has_fragment else None
    if written == "":
        return Resolved(source, decoded)
    base = "" if written.startswith("/") else posixpath.dirname(source)
    path = posixpath.normpath(posixpath.join(base, written.lstrip("/")))
    return Resolved("" if path == "." else path, decoded)


def redirect(path: str, data: bytes, paths: Collection[str]) -> str | None:
    """The file of `paths` that `path`, one of them holding `data`, is a redirect to (ADR-26.2.21), None when it is no
    redirect: its body is one paragraph, link reference definitions aside, writing at least one link, and every link
    it writes, an image or a reference definition included, resolves to one same path of `paths` other than `path`.
    Paths are from the repository root."""
    document = parse(data)
    if [block.kind for block in document.root.children] != [PARAGRAPH]:
        return None
    targets = set()
    for link in written_links(document):
        resolved = resolve(path, link.destination)
        if resolved is None:
            return None
        targets.add(resolved.path)
    if len(targets) != 1:
        return None
    (target,) = targets
    return target if target != path and target in paths else None
