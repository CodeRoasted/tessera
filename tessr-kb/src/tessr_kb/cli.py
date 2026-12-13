"""The `tessr-kb` command (ADR-30.2.8): `export`, one view of the knowledge base written at a commit."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .errors import Refusal
from .export import command

USAGE = """\
usage: tessr-kb <command> [<arguments>]

Write one view of a Tessera Knowledge base at a commit, into one zip file read
with no tool.

  export     write one view's knowledge base file at a commit, or --plan it
"""


class Parser(argparse.ArgumentParser):
    """A parser whose usage error is a refusal of `tessr-kb`'s own shape, exit 2."""

    def error(self, message: str) -> None:
        raise Refusal("E-KB-USAGE", self.prog, message, next=f"run {self.prog} --help", exit=2)


class Top(Parser):
    """The command's own parser: its help is `USAGE`, word for word."""

    def format_help(self) -> str:
        return USAGE


def parser() -> Parser:
    top = Top(prog="tessr-kb", usage="tessr-kb <command> [<arguments>]", add_help=True)
    top.add_argument("--version", action="version", version=f"tessr-kb {__version__}")
    commands = top.add_subparsers(dest="command", required=True, parser_class=Parser)
    export = commands.add_parser("export", prog="tessr-kb export",
                                 help="write one view's knowledge base file at a commit, or --plan it")
    export.add_argument("view")
    export.add_argument("--policy", default="views.toml", help="the view policy file (default: views.toml)")
    export.add_argument("--tree", default="default", help="the tree to export, as tessr reads it (default: default)")
    export.add_argument("--out", help="the file to write (default: <view>.kb.zip)")
    export.add_argument("--plan", action="store_true", help="write nothing: print what the view shows and leaves")
    export.add_argument("--json", action="store_true")
    return top


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    as_json = "--json" in arguments
    try:
        args = parser().parse_args(arguments)
        return command.export(args)
    except Refusal as refusal:
        return refusal.report(as_json)
