"""Wiki index and graph algorithms."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Iterator
from pathlib import Path

from tiny_wiki.models import Note, WikiLink
from tiny_wiki.parser import normalize_link_target, parse_note


def normalize_name(name: str) -> str:
    """Normalize note names for case-insensitive lookup."""
    return normalize_link_target(name).casefold()


class WikiIndex:
    """In-memory index for a Markdown wiki directory."""

    def __init__(self, notes: Iterable[Note]) -> None:
        self._notes: dict[str, Note] = {}
        self._canonical_names: dict[str, str] = {}
        self._alias_to_name: dict[str, str] = {}

        for note in notes:
            key = normalize_name(note.name)
            if key in self._notes:
                other = self._notes[key]
                raise ValueError(f"Duplicate markdown filename: {other.path} and {note.path}")
            self._notes[key] = note
            self._canonical_names[key] = note.name

        for key, note in self._notes.items():
            for alias in note.aliases:
                alias_key = normalize_name(alias)
                if alias_key in self._alias_to_name and self._alias_to_name[alias_key] != key:
                    raise ValueError(f"Duplicate alias {alias!r}: {note.path}")
                if alias_key not in self._notes:
                    self._alias_to_name[alias_key] = key

        self._forward: dict[str, set[str]] = {key: set() for key in self._notes}
        self._reverse: dict[str, set[str]] = {key: set() for key in self._notes}
        self._missing: dict[str, set[str]] = {key: set() for key in self._notes}
        self._build_graph()

    @classmethod
    def from_dir(cls, root: str | Path) -> WikiIndex:
        """Build an index from all Markdown files under `root`."""
        root_path = Path(root)
        notes = [parse_note(path) for path in sorted(root_path.rglob("*.md"))]
        return cls(notes)

    @property
    def notes(self) -> tuple[Note, ...]:
        """Return notes sorted by name."""
        return tuple(sorted(self._notes.values(), key=lambda note: note.name.casefold()))

    def __iter__(self) -> Iterator[Note]:
        return iter(self.notes)

    def get(self, name: str) -> Note:
        """Return a note by filename stem or alias."""
        return self._notes[self.resolve_key(name)]

    def resolve_key(self, name: str) -> str:
        """Resolve a filename stem or alias to the internal note key."""
        key = normalize_name(name)
        if key in self._notes:
            return key
        if key in self._alias_to_name:
            return self._alias_to_name[key]
        raise KeyError(f"Unknown note: {name}")

    def resolve_name(self, name: str) -> str:
        """Resolve a filename stem or alias to the canonical note name."""
        return self._canonical_names[self.resolve_key(name)]

    def forward_links(self, name: str) -> tuple[str, ...]:
        """Return canonical names linked from `name`."""
        key = self.resolve_key(name)
        return self._sorted_names(self._forward[key])

    def backlinks(self, name: str) -> tuple[str, ...]:
        """Return canonical names linking to `name`."""
        key = self.resolve_key(name)
        return self._sorted_names(self._reverse[key])

    def missing_links(self, name: str | None = None) -> dict[str, tuple[str, ...]] | tuple[str, ...]:
        """Return unresolved wiki link targets.

        With `name`, returns only missing targets for that note. Without it, returns a mapping
        from note name to missing targets.
        """
        if name is not None:
            return tuple(sorted(self._missing[self.resolve_key(name)], key=str.casefold))

        result: dict[str, tuple[str, ...]] = {}
        for key, missing in self._missing.items():
            if missing:
                result[self._canonical_names[key]] = tuple(sorted(missing, key=str.casefold))
        return dict(sorted(result.items(), key=lambda item: item[0].casefold()))

    def neighbors(self, name: str, *, direction: str = "both") -> tuple[str, ...]:
        """Return neighboring notes in `forward`, `backward`, or `both` directions."""
        key = self.resolve_key(name)
        if direction == "forward":
            keys = self._forward[key]
        elif direction == "backward":
            keys = self._reverse[key]
        elif direction == "both":
            keys = self._forward[key] | self._reverse[key]
        else:
            raise ValueError("direction must be 'forward', 'backward', or 'both'")
        return self._sorted_names(keys)

    def shortest_path(
        self,
        start: str,
        end: str,
        *,
        direction: str = "forward",
    ) -> tuple[str, ...] | None:
        """Return the shortest path between two notes using BFS."""
        start_key = self.resolve_key(start)
        end_key = self.resolve_key(end)
        if start_key == end_key:
            return (self._canonical_names[start_key],)

        queue: deque[str] = deque([start_key])
        previous: dict[str, str | None] = {start_key: None}
        while queue:
            current = queue.popleft()
            for neighbor in self._neighbor_keys(current, direction):
                if neighbor in previous:
                    continue
                previous[neighbor] = current
                if neighbor == end_key:
                    return self._reconstruct_path(previous, end_key)
                queue.append(neighbor)
        return None

    def connected_components(self) -> tuple[tuple[str, ...], ...]:
        """Return weakly connected components sorted by size descending."""
        remaining = set(self._notes)
        components: list[tuple[str, ...]] = []

        while remaining:
            start = remaining.pop()
            stack = [start]
            component = {start}
            while stack:
                current = stack.pop()
                for neighbor in self._forward[current] | self._reverse[current]:
                    if neighbor in component:
                        continue
                    component.add(neighbor)
                    remaining.discard(neighbor)
                    stack.append(neighbor)
            components.append(self._sorted_names(component))

        return tuple(sorted(components, key=lambda item: (-len(item), item[0].casefold())))

    def link_candidates(self, *, exclude: str | None = None) -> tuple[tuple[str, str], ...]:
        """Return `(label, canonical_name)` candidates for automatic linking."""
        exclude_key = self.resolve_key(exclude) if exclude else None
        candidates: dict[str, str] = {}

        for key, note in self._notes.items():
            if key == exclude_key:
                continue
            candidates.setdefault(note.name.casefold(), note.name)
            for alias in note.aliases:
                candidates.setdefault(alias.casefold(), note.name)

        return tuple(
            sorted(
                ((label, target) for label, target in candidates.items()),
                key=lambda item: (-len(item[0]), item[0]),
            )
        )

    def _build_graph(self) -> None:
        for source_key, note in self._notes.items():
            for link in note.links:
                target_key = self._resolve_link_key(link)
                if target_key is None:
                    self._missing[source_key].add(link.target)
                    continue
                if target_key == source_key:
                    continue
                self._forward[source_key].add(target_key)
                self._reverse[target_key].add(source_key)

    def _resolve_link_key(self, link: WikiLink) -> str | None:
        key = normalize_name(link.target)
        if key in self._notes:
            return key
        return self._alias_to_name.get(key)

    def _neighbor_keys(self, key: str, direction: str) -> set[str]:
        if direction == "forward":
            return self._forward[key]
        if direction == "backward":
            return self._reverse[key]
        if direction == "both":
            return self._forward[key] | self._reverse[key]
        raise ValueError("direction must be 'forward', 'backward', or 'both'")

    def _sorted_names(self, keys: Iterable[str]) -> tuple[str, ...]:
        return tuple(sorted((self._canonical_names[key] for key in keys), key=str.casefold))

    def _reconstruct_path(self, previous: dict[str, str | None], end_key: str) -> tuple[str, ...]:
        path: list[str] = []
        current: str | None = end_key
        while current is not None:
            path.append(self._canonical_names[current])
            current = previous[current]
        path.reverse()
        return tuple(path)

