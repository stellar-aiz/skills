"""deck_log.py — 止まるときの決まりと、スキルの置き場を書き換えない決まり

生成・検品の入口（Deck.save・pptx_edit.save・deck_tools.py render）は、止まるときに
理由の名前（output_exists・rhodopsin_unavailable など）を付けて非 0 で終わる。
スキルの正本へ書こうとして止められたときも、guard() が理由の名前を付けて止める。
"""
import contextlib
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def ref_path(name):
    """references/ の説明書のパス"""
    return os.path.join(HERE, "references", name)


def stop(reason, message):
    """理由の名前を付けて止まる（非 0 で終わる）"""
    sep = "\n" if "\n" in message else ""
    raise SystemExit(f"[ERROR] {message}{sep}（理由：{reason}）")


def refuse_existing(path, overwrite):
    """成果物の保存先が既にあれば止める（overwrite=True は作り直す前提の物だけ）"""
    if os.path.exists(path) and not overwrite:
        root, ext = os.path.splitext(os.path.basename(path))
        m = re.search(r"_v(\d+)$", root)
        nxt = f"{root[:m.start()]}_v{int(m.group(1)) + 1}" if m else f"{root}_v2"
        stop("output_exists", f"{path} は既にある。上書きしないので、版を上げた別名（例：{nxt}{ext}）で保存する")


def _in_skill_dir(path):
    try:
        return path is not None and os.path.commonpath([os.path.abspath(path), HERE]) == HERE
    except ValueError:  # 別ドライブ（Windows）
        return False


@contextlib.contextmanager
def guard():
    """スキルの正本へ書こうとして OS に止められたら、skill_dir_read_only の名前で止める。
    ここは止まった理由に名前を付けて作業コピーへ案内するだけ"""
    try:
        yield
    except PermissionError as e:
        if not _in_skill_dir(e.filename):
            raise
        stop("skill_dir_read_only",
             f"スキルの正本（{HERE}）は書き換えられない。"
             "スキルのフォルダを作業用のフォルダへ写し（例：cp -R <SKILL_DIR> 作業用のフォルダ/slides）、"
             "写したフォルダのスクリプトで実行する（SKILL.md「テンプレートを替えるとき」）")
