"""Automatic wiki-link insertion and diff previews."""

from __future__ import annotations

import difflib
import re
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path

from tiny_wiki.index import WikiIndex
from tiny_wiki.io import read_text, write_text
from tiny_wiki.parser import FRONT_MATTER_RE

PROTECTED_PATTERNS = (
    re.compile(r"\[\[[^\]\n]+\]\]"),
    re.compile(r"`[^`\n]+`"),
    re.compile(r"\[[^\]\n]+\]\([^\)\n]+\)"),
)
FENCE_RE = re.compile(r"^[ \t]*(```|~~~)")


def add_wiki_links(
    text: str,
    index: WikiIndex,
    *,
    current_note: str | None = None,
    max_links_per_target: int = 1,
) -> str:
    """Return Markdown text with known note names and aliases wrapped as wiki links."""
    if max_links_per_target < 1:
        return text

    candidates = index.link_candidates(exclude=current_note)
    if not candidates:
        return text

    label_to_target = {label: target for label, target in candidates}
    pattern = _candidate_pattern(label_to_target)
    protected_spans = _protected_spans(text)
    starts = [start for start, _ in protected_spans]
    linked_counts: dict[str, int] = defaultdict(int)

    def replace(match: re.Match[str]) -> str:
        if _is_protected(match.start(), match.end(), protected_spans, starts):
            return match.group(0)

        label_key = match.group(0).casefold()
        target = label_to_target[label_key]
        if linked_counts[target] >= max_links_per_target:
            return match.group(0)

        linked_counts[target] += 1
        visible = match.group(0)
        if visible.casefold() == target.casefold():
            return f"[[{target}]]"
        return f"[[{target}|{visible}]]"

    return pattern.sub(replace, text)


def preview_file_links(
    path: str | Path,
    index: WikiIndex,
    *,
    current_note: str | None = None,
    max_links_per_target: int = 1,
) -> str:
    """Return a unified diff preview for automatic links in `path`."""
    file_path = Path(path)
    original = read_text(file_path)
    note_name = current_note or file_path.stem
    updated = add_wiki_links(
        original,
        index,
        current_note=note_name,
        max_links_per_target=max_links_per_target,
    )
    if original == updated:
        return ""
    return "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=str(file_path),
            tofile=f"{file_path} (linked)",
            lineterm="\n",
        )
    )


def link_file(
    path: str | Path,
    index: WikiIndex,
    *,
    current_note: str | None = None,
    max_links_per_target: int = 1,
    write: bool = False,
) -> str:
    """Link a file and either return a diff preview or write the updated file."""
    file_path = Path(path)
    original = read_text(file_path)
    note_name = current_note or file_path.stem
    updated = add_wiki_links(
        original,
        index,
        current_note=note_name,
        max_links_per_target=max_links_per_target,
    )
    if not write:
        return preview_file_links(
            file_path,
            index,
            current_note=note_name,
            max_links_per_target=max_links_per_target,
        )
    if original != updated:
        write_text(file_path, updated)
    return updated


def _candidate_pattern(label_to_target: dict[str, str]) -> re.Pattern[str]:
    alternatives = [re.escape(label) for label in label_to_target]
    alternatives.sort(key=len, reverse=True)
    body = "|".join(alternatives)
    return re.compile(rf"(?<![\w])(?:{body})(?![\w])", re.IGNORECASE)


def _protected_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    spans.extend(_front_matter_spans(text))
    spans.extend(_fenced_code_spans(text))
    for pattern in PROTECTED_PATTERNS:
        spans.extend((match.start(), match.end()) for match in pattern.finditer(text))
    return _merge_spans(spans)


def _front_matter_spans(text: str) -> list[tuple[int, int]]:
    match = FRONT_MATTER_RE.match(text)
    if not match:
        return []
    return [(match.start(), match.end())]


def _fenced_code_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start: int | None = None
    position = 0
    for line in text.splitlines(keepends=True):
        if FENCE_RE.match(line):
            if start is None:
                start = position
            else:
                spans.append((start, position + len(line)))
                start = None
        position += len(line)
    if start is not None:
        spans.append((start, len(text)))
    return spans


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not spans:
        return []
    spans.sort()
    merged = [spans[0]]
    for start, end in spans[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def _is_protected(
    start: int,
    end: int,
    spans: list[tuple[int, int]],
    starts: list[int],
) -> bool:
    index = bisect_right(starts, start) - 1
    if index < 0:
        return False
    protected_start, protected_end = spans[index]
    return protected_start <= start and end <= protected_end
