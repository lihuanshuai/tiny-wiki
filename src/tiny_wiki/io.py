"""File IO helpers with explicit UTF-8 and LF handling."""

from pathlib import Path


def read_text(path: Path) -> str:
    """Read a UTF-8 text file while keeping newline handling explicit."""
    with path.open("r", encoding="utf-8", newline="\n") as file:
        return file.read()


def write_text(path: Path, text: str) -> None:
    """Write a UTF-8 text file using LF newlines."""
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(text)

