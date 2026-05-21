from pathlib import Path

from tiny_wiki import WikiIndex, preview_file_links


def main() -> None:
    root = Path(__file__).parent / "vault"
    wiki = WikiIndex.from_dir(root)

    print("Notes:", ", ".join(note.name for note in wiki))
    print("Python links:", ", ".join(wiki.forward_links("Python")))
    print("Markdown backlinks:", ", ".join(wiki.backlinks("Markdown")))
    print("Python -> Graph:", " -> ".join(wiki.shortest_path("Python", "Graph") or ()))
    print(preview_file_links(root / "Draft.md", wiki))


if __name__ == "__main__":
    main()

