#!/usr/bin/env python3
"""md の段落・箇条書き内の桁折り返しを 1 行に畳む。

使い方:
    unwrap_md.py <file.md> [...]

保つもの: frontmatter、見出し、表、code fence の中、引用の境界、リスト項目の境界、空行。
CJK 同士の接合はスペース無し、ASCII が絡む接合はスペース 1 つ。`**Key**: value` を行頭に持つ
連続行（記録の冒頭の Date / Status 等）は畳まない。書き換えたファイル名と減った行数を出す。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MARKER = re.compile(r"^(\s*)([-*+]|\d+\.)\s")
BOLD_KEY = re.compile(r"^\*\*[^*]+\*\*:")


def cjk(c: str) -> bool:
    return ord(c) > 0x2E80


def unwrap(text: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    fence = False
    fm = bool(lines) and lines[0] == "---"
    for idx, line in enumerate(lines):
        if fm:
            out.append(line)
            if idx > 0 and line == "---":
                fm = False
            continue
        st = line.strip()
        if st.startswith(("```", "~~~")):
            fence = not fence
            out.append(line)
            continue
        if fence:
            out.append(line)
            continue
        boundary = (
            st == ""
            or st.startswith("#")
            or st.startswith("|")
            or MARKER.match(line)
            or st.startswith("<")
            or BOLD_KEY.match(st)
            or re.match(r"^\[\^?[\w-]+\]:", st)
        )
        prev = out[-1] if out else ""
        ps = prev.strip()
        prev_text = (
            ps != ""
            and not ps.startswith("#")
            and not ps.startswith("|")
            and not ps.startswith("```")
            and not ps.endswith("  ")
            and not ps.startswith("<")
            and not BOLD_KEY.match(ps)
        )
        quote, prev_quote = st.startswith(">"), ps.startswith(">")
        if prev_text and not boundary and quote == prev_quote:
            cont = st[1:].strip() if quote else st
            if cont == "":
                out.append(line)
                continue
            base = prev.rstrip()
            sep = "" if (cjk(base[-1]) and cjk(cont[0])) else " "
            out[-1] = base + sep + cont
        else:
            out.append(line)
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    total = 0
    for arg in sys.argv[1:]:
        p = Path(arg)
        s = p.read_text(encoding="utf-8")
        u = unwrap(s)
        if u != s:
            p.write_text(u, encoding="utf-8")
            d = s.count("\n") - u.count("\n")
            total += d
            print(f"{d:5d} 行を畳んだ  {p}")
    print(f"合計 {total} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
