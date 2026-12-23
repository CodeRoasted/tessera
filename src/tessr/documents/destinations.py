"""Where a markdown link's destination points, read from the destination alone (ADR-8.2), and the one reading of a
file's body built on it, the redirect of a duplicate (ADR-26.2.21).

- **The target** (`resolve`): a destination with a URI scheme or starting with `//` is external, and has none; else its
  path, up to its `?` or `#`, percent-decoded and resolved against the linking file's folder (against the repository
  root when it starts with `/`; an empty path is the file itself), with its fragment, percent-decoded. `check`'s arm
  C5 judges that target (`citations.links`); this module never reads a tree.
- **A redirect** (`redirect`): a file of a duplicated number whose body, after the front matter it opens with,
  holds exactly one block, a paragraph (link reference definitions aside), writes at least one link, and every link
  of it resolves to one same other file of that duplicate. No word of the prose, no front-matter field, no size and no
  URL is read.
- **A declared URL** (`UrlTemplates`, ADR-draft-4ba790-1): the templates of `links.urls`, where the files of the tree
  are served, and of `registries.<key>.urls`, which URLs carry an Entry's number; what a template may be, what a URL
  that matches one reads as, and where a URL written bare in a text ends. Tessera knows no host: a URL that no template
  matches reads as nothing."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Collection, Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import quote, unquote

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
    written = unquote(written.split("?", 1)[0], errors="replace")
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


# -- the URLs a configuration declares ----------------------------------------------------------------------

HTTPS = "https://"
PATH, NUMBER, TITLE = "{path}", "{n}", "{title}"
_FIELD = re.compile(r"\{path\}|\{n\}|\{title\}")
_FIELDS = {PATH: r"(?P<path>[^?#]*)", NUMBER: r"(?<![0-9])(?P<n>[0-9]+)(?![0-9])", TITLE: r"[^/?#]+"}
README = "README.md"
"""The file a host shows for its folder: the URL of a folder names it."""


def template_fault(text: str, path: bool) -> str | None:
    """Why `text` is no template of `links.urls` (`path`) or of a Registry's `urls`, or None for one that is."""
    if not text.startswith(HTTPS):
        return f"it does not begin {HTTPS}"
    host, slash, _ = text[len(HTTPS):].partition("/")
    if not host or not slash or "{" in host or "}" in host:
        return "it names no host followed by a / before its first placeholder"
    if "?" in text or "#" in text:
        return "it holds a ? or a #"
    fields = _FIELD.findall(text)
    if set(_FIELD.sub("", text)) & {"{", "}"}:
        return "it holds a brace that is no placeholder's"
    if path:
        return None if fields == [PATH] and text.endswith(PATH) else f"it does not hold {PATH} once, at its end"
    if fields not in ([NUMBER], [NUMBER, TITLE]):
        return f"it does not hold {NUMBER} once, then {TITLE} at most once, and no other placeholder"
    return f"nothing stands between {NUMBER} and {TITLE}" if NUMBER + TITLE in text else None


def lead(template: str) -> str:
    """The text before a template's first placeholder, its host in lower case: two templates of one lead cannot be told
    apart by a URL."""
    text = template[:_FIELD.search(template).start()]
    cut = text.index("/", len(HTTPS))
    return text[:cut].lower() + text[cut:]


def _pattern(template: str) -> str:
    host, _, rest = template[len(HTTPS):].partition("/")
    out, position = [rf"https?://(?i:{re.escape(host)})/"], 0
    for field in _FIELD.finditer(rest):
        out += [re.escape(rest[position:field.start()]), _FIELDS[field.group()]]
        position = field.end()
    out.append(re.escape(rest[position:]))
    return "".join(out) + r"(?=[/?#]|\Z)"


@dataclass(frozen=True)
class PathUrl:
    """A URL read by a template of `links.urls`: where its path points from the repository root, its fragment decoded,
    and the characters of the URL its `{path}` stands for."""

    resolved: Resolved
    start: int
    end: int


@dataclass(frozen=True)
class NumberUrl:
    """A URL read by a template of a Registry's `urls`: that Registry's key and the number it carries."""

    registry: str
    number: int


@dataclass(frozen=True)
class UrlTemplates:
    """The templates one configuration declares: `links.urls`, and each Registry's `urls` by its key. False when it
    declares none."""

    paths: tuple[str, ...] = ()
    numbers: tuple[tuple[str, str], ...] = ()

    def __bool__(self) -> bool:
        return bool(self.paths or self.numbers)

    @property
    def texts(self) -> set[str]:
        return {*self.paths, *(template for _, template in self.numbers)}

    def declares(self, registry: str) -> bool:
        return any(key == registry for key, _ in self.numbers)

    def read(self, url: str) -> PathUrl | NumberUrl | None:
        """What `url` reads as, by the template of the longest text before its first placeholder among those that match
        it; None when none does."""
        for registry, pattern in _compiled(self):
            match = pattern.match(url)
            if match is None:
                continue
            if registry is not None:
                return NumberUrl(registry, int(match.group("n")))
            _, mark, fragment = url.partition("#")
            path = posixpath.normpath(unquote(match.group("path"), errors="replace").lstrip("/") or ".")
            return PathUrl(Resolved("" if path == "." else path,
                                    unquote(fragment, errors="replace") if mark else None), *match.span("path"))
        return None

    def elsewhere(self, registry: str, number: int, url: str) -> bool:
        """Whether `url`, the destination of a link whose text writes the id `number` of `registry`, places that id
        elsewhere: the Registry declares `urls`, and `url` carries that number by one of them or matches no template."""
        if not self.declares(registry) or not is_url(url):
            return False
        read = self.read(url)
        return read is None or read == NumberUrl(registry, number)


@lru_cache(maxsize=64)
def _compiled(templates: UrlTemplates) -> tuple[tuple[str | None, re.Pattern[str]], ...]:
    """Each template's pattern with its Registry's key, None for a path's, the longest lead first."""
    held = [*((None, template) for template in templates.paths), *templates.numbers]
    return tuple((key, re.compile(_pattern(template)))
                 for key, template in sorted(held, key=lambda item: -len(lead(item[1]))))


def is_url(destination: str) -> bool:
    return destination.startswith(("http://", HTTPS))


def matching(texts: Iterable[str]) -> re.Pattern[str] | None:
    """The pattern of a URL that one of the templates `texts` matches; None for no template."""
    found = [_pattern(text).replace("?P<path>", "?:").replace("?P<n>", "?:") for text in sorted(texts)]
    return re.compile("|".join(found)) if found else None


_BARE = re.compile(r"https?://[^\s<>\"`\[\]{}|\\^]+")


def bare_urls(text: str) -> Iterator[tuple[int, int]]:
    """Each URL written bare in one line: where it starts and ends. Punctuation that closes the sentence around it is no
    part of it, nor a `)` it opens no `(` for."""
    for found in _BARE.finditer(text):
        url = found.group()
        while url[-1] in "?!.,:*_~';" or url[-1] == ")" and url.count(")") > url.count("("):
            url = url[:-1]
        yield found.start(), found.start() + len(url)


def written_path(path: str) -> str:
    """A repository path as a URL holds it, every byte but an unreserved character's and `/` percent-encoded."""
    return quote(path, safe="/", errors="surrogateescape")
