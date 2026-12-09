#!/usr/bin/env python3
"""`.atlas/` の記録を検査する。誤りがあれば、原因を出して 1 で終わる。

使い方: check.py <.atlas のディレクトリ> [--repo <リポジトリのルート>]
--repo を省くと、.atlas の親ディレクトリをルートにする。
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_lib  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("atlas_dir")
    parser.add_argument("--repo")
    args = parser.parse_args()
    atlas_dir = Path(args.atlas_dir)
    atlas, layout, notice = atlas_lib.load_or_fail(atlas_dir)
    errors = atlas_lib.validate_structure(atlas, layout, notice) \
        or atlas_lib.validate_places(atlas, notice, args.repo or atlas_dir.resolve().parent)
    if errors:
        atlas_lib.fail(errors)
    derived = atlas_lib.derive(atlas)
    missing = [name for name, value in (("layout.json", layout), ("notice.json", notice)) if value is None]
    print(f"OK 境界を通らない参照 {derived['types']['count']} ・ 窓口を通らない読み書き {derived['data']['count']}"
          f" ・ 触る型が 2 つ以上ある外のもの {derived['ext']['count']}"
          + (f"（{'、'.join(missing)} は無いので見ていません）" if missing else ""))


if __name__ == "__main__":
    main()
