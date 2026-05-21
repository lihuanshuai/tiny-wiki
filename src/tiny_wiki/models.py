"""Public data models."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class WikiLink:
    """A `[[target]]` or `[[target|alias]]` link found in Markdown."""

    target: str
    alias: str | None = None
    raw: str = ""

    @property
    def label(self) -> str:
        """Return the visible text for this link."""
        return self.alias or self.target


@dataclass(frozen=True, slots=True)
class Note:
    """A Markdown note indexed by file stem."""

    name: str
    path: Path
    tags: tuple[str, ...]
    aliases: tuple[str, ...]
    links: tuple[WikiLink, ...]
    body: str

