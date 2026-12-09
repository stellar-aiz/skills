#!/usr/bin/env python3
"""`.atlas/` の atlas.json・layout.json・notice.json から index.html を作る。

使い方: build.py <.atlas のディレクトリ>
notice.json が無ければ、気づき無しで作る。記録に誤りがあれば、作らずに 1 で終わる。
"""
import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_lib  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "index.template.html"
# <script> の中に埋め込むので、タグと見なされうる文字を JSON のエスケープにする。
ESCAPES = {"<": "\\u003c", ">": "\\u003e", "&": "\\u0026", " ": "\\u2028", " ": "\\u2029"}


def render(atlas, layout, notice):
    derived = atlas_lib.derive(atlas)
    payload = json.dumps({"atlas": atlas, "layout": layout, "notice": notice, "derived": derived,
                          "figure": atlas_lib.figure(atlas, layout, derived)}, ensure_ascii=False, separators=(",", ":"))
    for char, escaped in ESCAPES.items():
        payload = payload.replace(char, escaped)
    text = lambda value: html.escape(str(value), quote=False)
    return (TEMPLATE.read_text(encoding="utf-8")
            .replace("__REPO__", text(atlas["repo"]))
            .replace("__COMMIT__", text(atlas["commit"]))
            .replace("__PAYLOAD__", payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("atlas_dir")
    args = parser.parse_args()
    atlas_dir = Path(args.atlas_dir)
    atlas, layout, notice = atlas_lib.load_or_fail(atlas_dir)
    errors = ["layout.json がありません"] if layout is None else atlas_lib.validate_structure(atlas, layout, notice)
    if errors:
        atlas_lib.fail(errors)
    out = atlas_dir / "index.html"
    out.write_text(render(atlas, layout, notice), encoding="utf-8")
    print(f"OK {out}" + ("" if notice is not None else "（notice.json 無し）"))


if __name__ == "__main__":
    main()
