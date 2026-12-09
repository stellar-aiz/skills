"""deps.py — 依存の確認（標準ライブラリだけで動く）

  python3 deps.py        # 依存を確かめ、足りないものと入れ方を出す
                         # 終了コード：0＝全部ある、1＝Python のパッケージが足りない（先へ進めない）、
                         #             2＝rhodopsin だけが無い（画像にする段階までは進められる）

各スクリプトは、最初に require_python() を呼び、Python のパッケージが足りなければ、
読み込みのエラーの代わりに、足りないものと入れ方を出して止まる。
rhodopsin（画像化）は、画像にする段階（ラフ・検品）で要る。find_rhodopsin() で探す。
"""
import importlib.util
import shutil
import subprocess
import sys

# （import する名前, pip の名前）
PACKAGES = [("pptx", "python-pptx"), ("PIL", "Pillow"), ("matplotlib", "matplotlib"), ("lxml", "lxml")]
RHODOPSIN_URL = "https://github.com/otiai10/rhodopsin"


def missing_python():
    """入っていない Python のパッケージの pip の名前"""
    return [pip for mod, pip in PACKAGES if importlib.util.find_spec(mod) is None]


def _python_command():
    """入れ方に書く python。PATH の python3 と同じなら python3、違えば（venv など）そのパス"""
    import os
    here = os.path.realpath(sys.executable) if sys.executable else None
    on_path = shutil.which("python3")
    if not here or (on_path and os.path.realpath(on_path) == here):
        return "python3"
    return sys.executable


def python_hint(missing):
    py = _python_command()
    return "\n".join([
        "スライド作成スキルに必要な Python のパッケージが入っていません：" + "、".join(missing),
        "次のコマンドで入れてから、もう一度実行してください。",
        "",
        f"    {py} -m pip install {' '.join(missing)}",
        "",
        "「externally-managed-environment」と出て入れられないときは、venv を作って入れ、",
        "その python3 でスクリプトを動かしてください。",
        "",
        "    python3 -m venv ~/.venvs/slides",
        f"    ~/.venvs/slides/bin/python -m pip install {' '.join(p for _, p in PACKAGES)}",
    ])


def require_python():
    """Python のパッケージが足りなければ、入れ方を出して止まる（非 0 で終わる）"""
    missing = missing_python()
    if missing:
        sys.stderr.write("[ERROR] " + python_hint(missing) + "\n（理由：python_deps_missing）\n")
        raise SystemExit(1)


def find_rhodopsin():
    """PATH の rhodopsin を探し、この環境で実際に動くか（--version）まで確かめる。
    (実行ファイル or None, 探した結果の名前, 版 or 使えないときの理由の文)。
    名前は found / not_on_path / launch_failed / version_failed"""
    c = shutil.which("rhodopsin")
    if not c:
        return None, "not_on_path", "PATH に rhodopsin が無い"
    try:
        r = subprocess.run([c, "--version"], capture_output=True, text=True, timeout=30)
    except OSError as e:
        return None, "launch_failed", f"{c} を起動できない：{e}"
    if r.returncode != 0:
        return None, "version_failed", f"{c} が動かない：" + (r.stderr or r.stdout).strip()[:200]
    return c, "found", r.stdout.strip()


# 配布版（GitHub の Releases の ZIP）がある環境：(sys.platform の頭, machine) → target
_RELEASE_TARGETS = {
    ("darwin", "arm64"): "aarch64-apple-darwin",
    ("win32", "amd64"): "x86_64-pc-windows-msvc",
    ("linux", "x86_64"): "x86_64-unknown-linux-gnu",
}


def _release_target():
    import platform
    key = ("win32" if sys.platform.startswith("win") else sys.platform.split("-")[0], platform.machine().lower())
    return _RELEASE_TARGETS.get(key)


def rhodopsin_hint(why):
    lines = [
        f"スライドを画像にする rhodopsin が使えません（{why}）。",
        "ラフの一覧と検品は画像で確かめるので、rhodopsin を入れてからもう一度実行してください。",
        "",
    ]
    target = _release_target()
    if target:
        lines += [
            "この環境向けの配布版があります。次のページから rhodopsin-<版>-" + target + ".zip を取り、",
            "中の rhodopsin を PATH の通ったフォルダ（例：~/.local/bin）に置いてください。",
            "",
            f"    {RHODOPSIN_URL}/releases",
        ]
        if target.endswith("apple-darwin"):
            lines += ["", "ブラウザで取ったときは、最初に一度だけ次を実行します（署名の無い実行ファイルのため）。",
                      "", "    xattr -d com.apple.quarantine <置いた場所>/rhodopsin"]
    else:
        lines += [
            "この環境向けの配布版は無いので、Rust（cargo）で入れてください。",
            "入れたら、~/.cargo/bin が PATH に入っていることを確かめてください。",
            "",
            "    cargo install rhodopsin --locked",
        ]
    return "\n".join(lines)

def main():
    missing = missing_python()
    binary, _, info = find_rhodopsin()
    print("依存の確認")
    for mod, pip in PACKAGES:
        print(f"  {'OK  ' if pip not in missing else '無い'}  {pip}")
    print(f"  {'OK  ' if binary else '無い'}  " + (info if binary else "rhodopsin"))
    if missing:
        print("\n" + python_hint(missing))
    if not binary:
        print("\n" + rhodopsin_hint(info))
        print("\n（rhodopsin は画像にする段階で要る。それまでの骨子づくりは、入れずに進められる）")
    if missing:
        sys.exit(1)
    if not binary:
        sys.exit(2)
    print("\nすべて揃っています。")


if __name__ == "__main__":
    main()
