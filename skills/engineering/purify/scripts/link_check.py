#!/usr/bin/env python3
"""文書へのリンクとパス参照が実在するかを repo 全体で検査する。

使い方:
    link_check.py <repo-root> [--doc-dirs docs,knowledge]

見るもの:
  1. md 内の相対リンク `[..](path.md#anchor)`（存在と、同一ファイル内 anchor の見出し）
  2. コード・テスト・CI・md の散文中に現れる `<doc-dir>/<name>.md` 形のパス参照
壊れているものを列挙し、あれば exit 1。git 管理下のファイルだけを見る。標準ライブラリだけで動く。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

TEXT_EXT = {".md", ".py", ".ts", ".tsx", ".js", ".rs", ".swift", ".yml", ".yaml", ".toml", ".json5", ".html", ".sh", ".ps1"}


PLACEHOLDER = re.compile(r"YYYY|slug|[<>{}]|ファイル名|example|\.\.\.")


def resolves(root: Path, src: Path, ref: str) -> bool:
    """repo root 相対、または参照元ファイルの各祖先相対のどちらかで実在すれば OK
    （`knowledge/x.md` のような相対パスは、文書のあるサブツリー内の別ディレクトリを指すことがある）。"""
    if (root / ref).exists():
        return True
    for anc in [src.parent, *src.parent.parents]:
        if (anc / ref).exists():
            return True
        if anc == root:
            break
    return False


def slug(heading: str) -> str:
    h = heading.strip("# ").strip().lower()
    h = re.sub(r"[`*_]", "", h)
    h = re.sub(r"[^\w\- ぁ-んァ-ン一-龥ー（）]", "", h)
    return h.replace(" ", "-")


def headings(path: Path) -> set[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return set()
    out = set()
    for h in re.findall(r"^#+ .*$", text, re.M):
        s = slug(h)
        out.add(s)
        out.add(s.replace("（", "").replace("）", ""))
    return out


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    doc_dirs = ["docs", "doc", "knowledge", "adr", "decisions"]
    if "--doc-dirs" in sys.argv:
        doc_dirs = sys.argv[sys.argv.index("--doc-dirs") + 1].split(",")
    path_re = re.compile(r"(?:" + "|".join(re.escape(d) for d in doc_dirs) + r")/[A-Za-z0-9_./-]+\.md")
    bad: list[tuple[str, str]] = []
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True).stdout.split("\0")
    for rel_path in tracked:
        p = root / rel_path
        if not rel_path or p.suffix not in TEXT_EXT or "node_modules" in p.parts:
            continue
        if True:
            try:
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel = str(p.relative_to(root))
            for m in path_re.finditer(text):
                if PLACEHOLDER.search(m.group(0)):
                    continue
                if not resolves(root, p, m.group(0)):
                    bad.append((rel, m.group(0)))
            if p.suffix == ".md":
                for m in re.finditer(r"\]\(([^)\s]+)\)", text):
                    target = m.group(1)
                    if target.startswith(("http://", "https://", "mailto:")) or PLACEHOLDER.search(target):
                        continue
                    fpath, _, anchor = target.partition("#")
                    tp = (p.parent / fpath).resolve() if fpath else p
                    if fpath and not tp.exists():
                        bad.append((rel, target))
                        continue
                    if anchor and tp.suffix == ".md" and anchor.lower() not in headings(tp):
                        bad.append((rel, target + "  (anchor)"))
    if bad:
        for rel, t in bad:
            print(f"BROKEN  {rel}: {t}")
        print(f"\n{len(bad)} 件")
        return 1
    print("broken link なし")
    return 0


if __name__ == "__main__":
    sys.exit(main())
