# consulting family

コンサルティングの成果物を作るためのスキル群。共通契約（`contracts/`）は持たず、
各スキルが自己完結する。

## 含まれるスキル

| スキル | 対象 | 出すもの |
|---|---|---|
| `slides` | 戦略コンサル品質の PowerPoint 資料 | ストーリー → ロジック → ラフ画像 → 作図 → 検品の順で作った `.pptx`。ほかの人が作った PPTX を、その書式のまま直すこともできる |

## slides

### 用意するもの

- python3 と、`python-pptx`・`Pillow`・`matplotlib`・`lxml`

  ```bash
  python3 -m pip install python-pptx Pillow matplotlib lxml
  ```

- 画像化用の `rhodopsin`（[otiai10/rhodopsin](https://github.com/otiai10/rhodopsin)）を
  PATH に置く。検品とラフは画像で確かめるので必須。無ければ理由を出して止まる
  - macOS（Apple Silicon）・Windows（x64）・Linux（x86_64）は、
    [Releases](https://github.com/otiai10/rhodopsin/releases) の ZIP を取り、中の `rhodopsin` を
    PATH の通ったフォルダに置く。macOS でブラウザから取ったときは、最初に一度
    `xattr -d com.apple.quarantine <置いた場所>/rhodopsin` を実行する（署名の無い実行ファイルのため）
  - ほかの環境は、Rust（cargo）で crates.io から入れる

    ```bash
    cargo install rhodopsin --locked
    ```

揃っているかは `python3 skills/consulting/slides/deps.py`（plugin として入れた場合はそのフォルダの `deps.py`）で確かめられる。
スキルも作業の最初にこれを動かし、足りないものと入れ方を知らせる。

ネット・LibreOffice・ブラウザは使わない。Anthropic の `/pptx` にも依存しない。

### 使い方

1. **頼む**：ブリーフ（`references/06_storyline_process.md` の Step 0）を渡す。書きかけでも
   よい（空欄は Claude が質問にして返す）
2. **答える**：段階の終わりごとに「次は〇〇に進みますか？」と聞かれるので返事をする

   | 言いたいこと | 返事の例 |
   |---|---|
   | 次へ進める | OK／進めて |
   | 直してからもう一度見たい | 3と4を1枚にまとめて |
   | 前の段階に戻る | ストーリーに戻って、市場の章を1枚足して |
   | まとめて任せる | 最後まで任せる（①ストーリーの確認だけは取る） |
   | スライド上で直す | `@agent`（`@claude`・`@codex`・`@gemini` でもよい）で始まる付箋を貼った PPTX を渡す（手順は 07） |
   | 外で作られた資料を直す | PPTX を添付して「3枚目の表に東北を足して」（手順は 08） |

3. **育てる**：修正のたびに「03_design_rules.md に追記しますか？」と聞かれるので、
   今後も守りたいものは追記する

### 中身

| 仕組み | ファイル | 役割 |
|---|---|---|
| テンプレート | `01_template.pptx` | 定位置・色・フォント・11 レイアウトを持つ骨組み。特定の会社のブランドは載せていない（値の持ち主） |
| 対応表 | `template_profile.toml` | 役割（強調色・レイアウト・枠）とテンプレートの対応 |
| ルール | `references/03_design_rules.md` | 1枚1メッセージ・色の意味・文字・チャートのルール。役割名だけで書く |
| ハウスルール | `references/10_house_rules.md` | 会社ごとの作法 |
| 検品 | `references/04_final_check_rules.md` | lint・画像の目視・構造・数字・言い切りの一覧 |
| 型の見本帳 | `02_chart_patterns.pptx`・`references/05*_pattern*.md` | 型の見本と解説 |
| 進め方 | `references/06_storyline_process.md`・`rough.py` | ストーリー → ロジック → ラフ → 作図 |
| ステッカー | `references/07_review_with_stickers.md` | スライド上の付箋で直す |
| 外の PPTX の編集 | `references/08_edit_external_pptx.md`・`pptx_edit.py` | その資料の書式のまま直す |
| 道具 | `slide_kit.py`・`deck_tools.py`・`template_profile.py`・`chart_preview.py` | 部品と検品 |
| 作例 | `sample/` | 骨子 → ラフ → ステッカー付き v1 → 反映後 v2（数字は架空） |

### テンプレートを自社のものにする

PPTX を添付して「このPPTXに合わせてテンプレートを作り直して」と頼む（`deck_tools.py adopt`）。
骨組みはそのままで、色・フォント・ロゴ・組織名を取り込む。自作のテンプレートの骨組みを
そのまま使うときは「このテンプレートを使って」と頼む（`deck_tools.py profile-init`）。
どちらも色の意味は人が確かめる。手順は `slides/SKILL.md`「テンプレートを替えるとき」。

### クレジット

「AI臭の言い換え集」「誠実さのルール」などの一部と見本帳の4型は、
carnot-tech/consulting-pptx-skill（MIT License）を参考に書き直したもの。
ライセンス文と同梱フォント（SIL OFL）・アイコン（Lucide, ISC）の表示は
`slides/THIRD_PARTY_NOTICES.md`。
