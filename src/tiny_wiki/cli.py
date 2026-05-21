"""Command line interface."""

from __future__ import annotations

import argparse
from pathlib import Path

from tiny_wiki.index import WikiIndex
from tiny_wiki.linkify import link_file


def main(argv: list[str] | None = None) -> int:
    """Run the tiny-wiki CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    index = WikiIndex.from_dir(args.root)
    return args.handler(index, args)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tiny-wiki", description="Index Markdown wiki links.")
    subparsers = parser.add_subparsers(required=True)

    list_parser = _add_root_parser(subparsers, "list", "List indexed notes.")
    list_parser.set_defaults(handler=_cmd_list)

    links_parser = _add_note_parser(subparsers, "links", "Show forward links.")
    links_parser.set_defaults(handler=_cmd_links)

    backlinks_parser = _add_note_parser(subparsers, "backlinks", "Show backlinks.")
    backlinks_parser.set_defaults(handler=_cmd_backlinks)

    missing_parser = _add_root_parser(subparsers, "missing", "Show unresolved links.")
    missing_parser.add_argument("note", nargs="?", help="Limit output to one note.")
    missing_parser.set_defaults(handler=_cmd_missing)

    path_parser = _add_root_parser(subparsers, "path", "Show a shortest path.")
    path_parser.add_argument("start")
    path_parser.add_argument("end")
    path_parser.add_argument(
        "--direction",
        choices=("forward", "backward", "both"),
        default="forward",
    )
    path_parser.set_defaults(handler=_cmd_path)

    components_parser = _add_root_parser(subparsers, "components", "Show connected components.")
    components_parser.set_defaults(handler=_cmd_components)

    linkify_parser = _add_root_parser(subparsers, "linkify", "Add wiki links to a Markdown file.")
    linkify_parser.add_argument("file", type=Path)
    linkify_parser.add_argument("--write", action="store_true", help="Write changes instead of previewing.")
    linkify_parser.add_argument("--current-note", help="Override current note name for self-link skipping.")
    linkify_parser.add_argument("--max-per-target", type=int, default=1)
    linkify_parser.set_defaults(handler=_cmd_linkify)

    return parser


def _add_root_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    name: str,
    help_text: str,
) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(name, help=help_text)
    parser.add_argument("root", type=Path)
    return parser


def _add_note_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    name: str,
    help_text: str,
) -> argparse.ArgumentParser:
    parser = _add_root_parser(subparsers, name, help_text)
    parser.add_argument("note")
    return parser


def _cmd_list(index: WikiIndex, _args: argparse.Namespace) -> int:
    for note in index:
        parts = [note.name]
        if note.aliases:
            parts.append(f"aliases={','.join(note.aliases)}")
        if note.tags:
            parts.append(f"tags={','.join(note.tags)}")
        print("  ".join(parts))
    return 0


def _cmd_links(index: WikiIndex, args: argparse.Namespace) -> int:
    _print_lines(index.forward_links(args.note))
    return 0


def _cmd_backlinks(index: WikiIndex, args: argparse.Namespace) -> int:
    _print_lines(index.backlinks(args.note))
    return 0


def _cmd_missing(index: WikiIndex, args: argparse.Namespace) -> int:
    if args.note:
        _print_lines(index.missing_links(args.note))
        return 0

    missing = index.missing_links()
    for note, targets in missing.items():
        print(f"{note}: {', '.join(targets)}")
    return 0


def _cmd_path(index: WikiIndex, args: argparse.Namespace) -> int:
    path = index.shortest_path(args.start, args.end, direction=args.direction)
    if path is None:
        print("No path")
        return 1
    print(" -> ".join(path))
    return 0


def _cmd_components(index: WikiIndex, _args: argparse.Namespace) -> int:
    for component in index.connected_components():
        print(", ".join(component))
    return 0


def _cmd_linkify(index: WikiIndex, args: argparse.Namespace) -> int:
    result = link_file(
        args.file,
        index,
        current_note=args.current_note,
        max_links_per_target=args.max_per_target,
        write=args.write,
    )
    if args.write:
        print(f"Updated {args.file}")
    elif result:
        print(result)
    else:
        print("No changes")
    return 0


def _print_lines(lines: tuple[str, ...]) -> None:
    for line in lines:
        print(line)

