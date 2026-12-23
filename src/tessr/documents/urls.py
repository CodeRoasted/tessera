"""The URLs a configuration declares (ADR-draft-4ba790-1): the templates of `links.urls`, where the files of the tree
are served, and of `registries.<key>.urls`, which URLs carry an Entry's number; what a template may be, what a URL
that matches one reads as, and where a URL written bare in a text ends. Tessera knows no host: a URL that no template
matches reads as nothing."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import quote, unquote

from .destinations import Resolved

SCHEME = "https://"
PATH, NUMBER, TITLE = "{path}", "{n}", "{title}"
_FIELD = re.compile(r"\{path\}|\{n\}|\{title\}")
_FIELDS = {PATH: r"(?P<path>[^?#]*)", NUMBER: r"(?<![0-9])(?P<n>[0-9]+)(?![0-9])", TITLE: r"[^/?#]+"}
README = "README.md"
"""The file a host shows for its folder: the URL of a folder names it."""


def template_fault(text: str, path: bool) -> str | None:
    """Why `text` is no template of `links.urls` (`path`) or of a Registry's `urls`, or None for one that is."""
    if not text.startswith(SCHEME):
        return f"it does not begin {SCHEME}"
    host, slash, _ = text[len(SCHEME):].partition("/")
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
    cut = text.index("/", len(SCHEME))
    return text[:cut].lower() + text[cut:]


def _pattern(template: str) -> str:
    host, _, rest = template[len(SCHEME):].partition("/")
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
    return destination.startswith(("http://", SCHEME))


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
