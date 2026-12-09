"""stickers.py — 修正指示のステッカー（付箋）の決まり（標準ライブラリだけで動く）

人がスライドに貼る修正指示は、先頭を次のどれかで書く（大文字・小文字は問わない）。
どれで書いても同じ指示として読む。人への確認（エージェント→人）は @you。
"""

NOTE_PREFIXES = ("@agent", "@claude", "@codex", "@gemini")
NOTE_DEFAULT = "@agent"           # スキルが付箋を作るときの既定の書き出し
QUESTION_PREFIX = "@you"
NOTE_LABEL = "@agent・@claude・@codex・@gemini"   # 案内・一覧での呼び方


def note_prefix(text):
    """修正指示の書き出し（@agent など）を返す。指示でなければ None"""
    t = (text or "").lstrip().lower()
    for p in NOTE_PREFIXES:
        if t.startswith(p) and (len(t) == len(p) or not (t[len(p)].isalnum() or t[len(p)] == "_")):
            return p
    return None


def is_note_text(text):
    return note_prefix(text) is not None


def is_question_text(text):
    return (text or "").lstrip().lower().startswith(QUESTION_PREFIX)
