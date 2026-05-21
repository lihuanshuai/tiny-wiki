# tiny-wiki

`tiny-wiki` 是一个简洁的 Python 包，用 Markdown 文件组织小型知识库，支持类似
Obsidian 的 `[[name]]` 与 `[[name|alias]]` wiki 链接。

## 特性

- 按目录递归索引 `.md` 文件，文件名（不含扩展名）作为唯一知识节点。
- 使用 YAML 解析 front matter 中的 `tags`、`aliases` 字段。
- 支持正向链接、反向链接、缺失链接、最短路径、连通分量等图查询。
- 支持自动为指定 Markdown 文本添加 wiki 链接，并提供 diff 预览模式。
- 运行时仅依赖 `PyYAML`。
- 同时提供 Python API 与命令行。

## 安装

```bash
pip install -e .
```

## Markdown 约定

文件名必须唯一，例如：

```text
vault/
  Python.md
  Graph.md
  Markdown.md
```

`Python.md` 示例：

```markdown
---
tags: [language, programming]
aliases:
  - py
  - Python language
---

Python can be used to build a [[Graph|knowledge graph]] from [[Markdown]].
```

支持的 wiki 链接格式：

- `[[Markdown]]`
- `[[Graph|knowledge graph]]`

> 路径拼接建议使用 `Path(__file__).parent / "vault"`，避免 Windows 反斜杠转义问题。

## Python API

```python
from pathlib import Path

from tiny_wiki import WikiIndex, add_wiki_links, preview_file_links

root = Path(__file__).parent / "examples" / "vault"
wiki = WikiIndex.from_dir(root)

print(wiki.forward_links("Python"))
print(wiki.backlinks("Markdown"))
print(wiki.shortest_path("Python", "Graph"))

path = root / "Draft.md"
print(preview_file_links(path, wiki))

linked = add_wiki_links(
    "Python and Markdown make a small knowledge graph.",
    wiki,
)
print(linked)
```

## CLI

```bash
tiny-wiki list examples/vault
tiny-wiki links examples/vault Python
tiny-wiki backlinks examples/vault Markdown
tiny-wiki missing examples/vault
tiny-wiki path examples/vault Python Graph
tiny-wiki components examples/vault
tiny-wiki linkify examples/vault examples/vault/Draft.md
tiny-wiki linkify examples/vault examples/vault/Draft.md --write
```

`linkify` 默认只输出 unified diff 预览；增加 `--write` 才会写回文件。

## 示例输出

```text
$ tiny-wiki backlinks examples/vault Markdown
Python
Graph
```

完整 API 示例见 `examples/api_usage.py`，示例知识库见 `examples/vault/`。

## 设计说明

- 索引阶段一次性构建正向邻接表与反向邻接表。
- 正向/反向链接查询为 `O(出度)` / `O(入度)`。
- 最短路径、连通分量等图算法基于集合邻接表，复杂度为 `O(V + E)`。
- 自动链接时按名称长度降序匹配，优先链接更具体的术语，并跳过 front matter、代码块、
  行内代码、已有 wiki 链接与 Markdown 链接。
