#!/usr/bin/env python3
"""文書の棚卸し: サイズ / 最終更新日 / コミット数 / 参照元 を表にする。

使い方:
    inventory.py <repo-root> [path ...]

path を省略すると、よくある置き場（CLAUDE.md / AGENTS.md / docs / doc / knowledge / adr /
decisions / .claude/rules / repo 直下の *.md）を候補にする。参照元はコード・テスト・CI・他文書からの
grep（ファイル名の一致）で数え、消したら何が壊れるかの材料にする。標準ライブラリだけで動く。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "target", "dist", "build", ".worktrees", "__pycache__", ".ruff_cache"}
TEXT_EXT = {".md", ".py", ".ts", ".tsx", ".js", ".rs", ".swift", ".yml", ".yaml", ".toml", ".json", ".json5", ".html", ".sh", ".ps1", "Makefile"}
DEFAULT_CANDIDATES = ["CLAUDE.md", "AGENTS.md", "docs", "doc", "knowledge", "adr", "decisions", ".claude/rules"]


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True).stdout.strip()


def iter_docs(root: Path, targets: list[str]) -> list[Path]:
    docs: list[Path] = []
    for t in targets:
        p = root / t
        if p.is_file() and p.suffix in {".md", ".html", ".txt", ".json"}:
            docs.append(p)
        elif p.is_dir():
            for dp, dns, fns in os.walk(p):
                dns[:] = [d for d in dns if d not in SKIP_DIRS]
                docs.extend(Path(dp) / f for f in fns if f.endswith((".md", ".html", ".txt")))
    if not targets or targets == DEFAULT_CANDIDATES:
        docs.extend(p for p in root.glob("*.md") if p.name not in {"README.md", "CLAUDE.md", "AGENTS.md"})
    return sorted(set(docs))


def iter_text_files(root: Path):
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True).stdout.split("\0")
    for rel in tracked:
        p = root / rel
        if rel and (p.suffix in TEXT_EXT or p.name == "Makefile") and "node_modules" not in p.parts:
            yield p


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    targets = sys.argv[2:] or DEFAULT_CANDIDATES
    docs = iter_docs(root, targets)
    if not docs:
        print("文書が見つかりません")
        return 1
    names = {d.name: d for d in docs}
    refs: dict[str, set[str]] = {d.name: set() for d in docs}
    docset = set(docs)
    for p in iter_text_files(root):
        if p in docset:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name in names:
            if name in text and name not in {"README.md", "CLAUDE.md", "AGENTS.md"}:
                refs[name].add(str(p.relative_to(root)))
    rows = []
    for d in docs:
        rel = str(d.relative_to(root))
        size = d.stat().st_size
        last = git(root, "log", "-1", "--format=%ad", "--date=short", "--", rel) or "-"
        commits = git(root, "rev-list", "--count", "HEAD", "--", rel) or "0"
        rows.append((size, last, int(commits), len(refs[d.name]), rel))
    rows.sort(key=lambda r: -r[0])
    print(f"{'bytes':>8}  {'last':<10}  {'cmt':>3}  {'refs':>4}  path")
    for size, last, commits, n, rel in rows:
        print(f"{size:>8}  {last:<10}  {commits:>3}  {n:>4}  {rel}")
    print(f"\n合計 {sum(r[0] for r in rows):,} bytes / {len(rows)} 本")
    with_refs = [(rel, sorted(refs[Path(rel).name])) for *_, rel in rows if refs[Path(rel).name]]
    if with_refs:
        print("\n参照元（消す・改名するなら追随が要る）:")
        for rel, srcs in with_refs:
            print(f"- {rel}: " + ", ".join(srcs[:8]) + (" …" if len(srcs) > 8 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
