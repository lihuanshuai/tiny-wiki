"""Markdown parsing utilities."""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath, PureWindowsPath

import yaml

from tiny_wiki.io import read_text
from tiny_wiki.models import Note, WikiLink

FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\n(?P<meta>.*?)\n---[ \t]*(?:\n|\Z)", re.DOTALL)
WIKI_LINK_RE = re.compile(r"(?<!!)\[\[(?P<body>[^\]\n]+)\]\]")


def parse_note(path: Path) -> Note:
    """Parse a Markdown file into a note."""
    text = read_text(path)
    metadata, body = split_front_matter(text)
    fields = parse_front_matter(metadata)
    aliases = _metadata_list(fields, "aliases")
    tags = tuple(_clean_tag(tag) for tag in _metadata_list(fields, "tags") if tag)
    return Note(
        name=path.stem,
        path=path,
        tags=tuple(tag for tag in tags if tag),
        aliases=aliases,
        links=tuple(parse_wiki_links(body)),
        body=body,
    )


def split_front_matter(text: str) -> tuple[str, str]:
    """Return `(front_matter, body)` for a Markdown document."""
    match = FRONT_MATTER_RE.match(text)
    if not match:
        return "", text
    return match.group("meta"), text[match.end() :]


def parse_wiki_links(text: str) -> list[WikiLink]:
    """Parse Obsidian-style wiki links from Markdown text."""
    links: list[WikiLink] = []
    for match in WIKI_LINK_RE.finditer(text):
        raw_body = match.group("body").strip()
        target, separator, alias = raw_body.partition("|")
        clean_target = normalize_link_target(target)
        clean_alias = alias.strip() if separator and alias.strip() else None
        if clean_target:
            links.append(WikiLink(target=clean_target, alias=clean_alias, raw=match.group(0)))
    return links


def normalize_link_target(target: str) -> str:
    """Normalize a wiki link target to the note name portion."""
    clean = target.strip().split("#", 1)[0].strip()
    if clean.endswith(".md"):
        clean = clean[:-3]
    if "/" in clean:
        return PurePosixPath(clean).stem
    if "\\" in clean:
        return PureWindowsPath(clean).stem
    return clean


def parse_front_matter(metadata: str) -> dict[str, object]:
    """Parse YAML front matter and keep only supported wiki metadata."""
    if not metadata.strip():
        return {}

    loaded = yaml.safe_load(metadata)
    if not isinstance(loaded, Mapping):
        return {}

    fields: dict[str, object] = {}
    for key in ("tags", "aliases"):
        value = loaded.get(key)
        if value is not None:
            fields[key] = value
    return fields


def _metadata_list(fields: dict[str, object], *keys: str) -> tuple[str, ...]:
    values: list[str] = []
    for key in keys:
        value = fields.get(key.casefold())
        if isinstance(value, list | tuple):
            values.extend(str(item).strip() for item in value if str(item).strip())
        elif isinstance(value, str):
            values.append(value.strip())
    return tuple(dict.fromkeys(values))


def _clean_tag(tag: str) -> str:
    return tag.strip().lstrip("#")
