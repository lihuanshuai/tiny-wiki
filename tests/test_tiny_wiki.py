from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tiny_wiki import WikiIndex, add_wiki_links, preview_file_links  # noqa: E402


class TinyWikiTest(unittest.TestCase):
    def test_links_backlinks_and_graph_queries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write(
                root / "Python.md",
                """---
tags: [language]
aliases:
  - py
---

Python links to [[Markdown|md]] and [[Graph]].
""",
            )
            _write(root / "Markdown.md", "Markdown links to [[Graph]].\n")
            _write(root / "Graph.md", "Graph links to nothing.\n")

            index = WikiIndex.from_dir(root)

            self.assertEqual(index.forward_links("Python"), ("Graph", "Markdown"))
            self.assertEqual(index.backlinks("Graph"), ("Markdown", "Python"))
            self.assertEqual(index.resolve_name("py"), "Python")
            self.assertEqual(index.shortest_path("Python", "Graph"), ("Python", "Graph"))
            self.assertEqual(index.connected_components(), (("Graph", "Markdown", "Python"),))

    def test_missing_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write(root / "A.md", "See [[Missing]].\n")

            index = WikiIndex.from_dir(root)

            self.assertEqual(index.missing_links("A"), ("Missing",))
            self.assertEqual(index.missing_links(), {"A": ("Missing",)})

    def test_front_matter_only_uses_tags_and_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write(
                root / "Python.md",
                """---
tags: [language]
tag: ignored
aliases: [py]
alias: ignored-alias
alises: ignored-typo
---
""",
            )

            note = WikiIndex.from_dir(root).get("Python")

            self.assertEqual(note.tags, ("language",))
            self.assertEqual(note.aliases, ("py",))

    def test_add_wiki_links_skips_protected_regions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write(root / "Python.md", "---\naliases: [py]\n---\n")
            _write(root / "Markdown.md", "")
            _write(root / "Draft.md", "")
            index = WikiIndex.from_dir(root)

            linked = add_wiki_links(
                "Python, `Python`, [[Python]], [Python](https://example.com), py and Markdown.",
                index,
                current_note="Draft",
                max_links_per_target=2,
            )

            self.assertEqual(
                linked,
                "[[Python]], `Python`, [[Python]], [Python](https://example.com), "
                "[[Python|py]] and [[Markdown]].",
            )

    def test_preview_file_links_outputs_diff(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write(root / "Python.md", "")
            draft = root / "Draft.md"
            _write(draft, "Python is here.\n")
            index = WikiIndex.from_dir(root)

            diff = preview_file_links(draft, index)

            self.assertIn("-Python is here.", diff)
            self.assertIn("+[[Python]] is here.", diff)


def _write(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(text)


if __name__ == "__main__":
    unittest.main()
