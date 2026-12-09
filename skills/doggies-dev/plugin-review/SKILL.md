---
name: plugin-review
description: Plugin review. doggies の plugin の skill と開発の決まりが、doggies の決まりや内蔵 skill と重複・食い違い・越境していないかを、両方の場所つきで指摘する。plugin を作っている途中や、出す前の確認で使う。
argument-hint: "<plugin の repo のパス> [doggies の clone のパス]"
---

# plugin-review — plugin を doggies の正本と照らし合わせる

doggies の plugin の skill と開発の決まりに、doggies が既に決めていること・内蔵 skill が
持っている手順が重ねて書かれていないかを確かめ、指摘を会話に返す。**read-only**。plugin の
ファイルも doggies のファイルも変えない。命名・文体・書式の良し悪しは指摘しない。

## 1. 入力をそろえる

1. **plugin**: 1 つ目の引数（必須）の repo に `.doggies-plugin/manifest.json` が無ければ、
   「doggies の plugin の repo ではない」と返して止まる。宣言の `name`、`requires.doggies`、
   `families[].skills`（skill の葉を並べたフォルダ）を読む。
2. **doggies の正本**: 2 つ目の引数があれば、その doggies の clone の `core/` を使う。
   無ければ次の順に探し、最初に見つかった物を使う。どこからも取りに行かない。
   1. `doggies plugin schema --json` を実行し、最後の行の JSON の `payload.core_dir` が
      あればその場所（`doggies` が無い、または `core_dir` を返さない版なら次へ）。
   2. 今いるフォルダが doggies の clone なら、その `core/`。
   3. plugin の repo の隣の `doggies` フォルダ（`<plugin>/../doggies`）の `core/`。
   4. どれも無ければ、doggies の clone の場所を利用者に聞く。
   - 使う `core/` には `dogs/` と `skills/` があることを確かめる。無ければ次の候補へ進む。
   - `core_dir` で見つけたときは、版は `payload.doggies_version`。配布ビルドの `core/` の上には
     `pyproject.toml` が無いので、それは確かめない。
   - それ以外で見つけたときは、`core/` の 1 つ上の `pyproject.toml` の `name` が `doggies` であることも
     確かめ（違えば次の候補へ）、同じファイルの `version` を版とする。
   - 対象の犬は `husky`。以下の `<犬>` はこれに読み替える。
   - `core/dogs/<犬>/*.md` は全文を読む（犬への指示。照らし合わせの相手の中心）。
   - `core/skills/<犬>/basic/*/SKILL.md` は、まず frontmatter（name と description）だけを読む。
     本文は、plugin の skill と主題が重なる内蔵 skill だけ開く。
3. **plugin の skill**: 各 family の `skills` の直下の葉ごとに `SKILL.md` を読む。同梱の文章と
   コード（`references/`・`scripts/`、skill から呼ばれる `tools/` の `.py`）は、まず置き場所・版・
   内蔵 skill の名前・ほかの犬の持ち物の語で検索し、当たったファイルだけ開く。画像やデータの
   ファイルは読まない。
4. **plugin の開発の決まり**: repo のルートの `CLAUDE.md` と `AGENTS.md`（あれば）と、
   そこから `@` やリンクで直接読み込まれるファイルを読む。それより先はたどらない。

## 2. 照らし合わせる（観点は 3 つ）

plugin の skill の記述ごとに、doggies 側に同じ主題の記述があるかを探し、次のどれに当たるかを
決める。例は手がかりで、正本は doggies 側のファイルの記述。

1. **重複** — 内蔵 skill がある処理を、plugin の skill が自前で持っている
   （例: スライドの組み方、Excel の書式、Web 調査の進め方、PDF の読み方）。
   内蔵 skill を起動して、成果物に固有の観点だけを渡す形なら重複ではない。
   自前で持っている処理は 1 件にまとめ、文字の大きさなど細かい書式の値の違いは個別に指摘しない。
2. **食い違い・上書き** — doggies が `core/dogs/<犬>/*.md` で決めていることを、plugin の
   skill が書いている（例: 作業フォルダの置き場所、版のフォルダ、`outputs/`、正式版の置き場所、
   ファイル名の日付）。doggies と違う値を書いていれば食い違い、同じ値でも書き写していれば重複。
3. **越境** — plugin の skill が、内蔵 skill の手順を名前で細かく指図している、内蔵 skill の
   ファイルやスクリプトを直接読む・動かす、ほかの犬が受け持つ物（目次、`TAG.md`、
   作業フォルダの移動など）を作る・書き換える。

開発の決まり（1 の 4）は犬への指示ではなく、plugin を作る人への指示として読み、次の 2 つだけを見る。

- **食い違い** — doggies についての記述が、doggies 側の記述と違う（例: 置き場所の形）。
- **越境の指示** — doggies が受け持つ物を skill に書くよう指示している（例: 置き場所を SKILL.md に書く）。

doggies の決まりを作る人への注意として言い直しているだけなら指摘しない。ただし doggies の値
（パスの形など）を書き写していれば、doggies が変わったときにずれるので「要確認」とする。

指摘の根拠は、両側の実際の記述だけにする。迷う記述は「要確認」とする。

## 3. 返す

次の形で会話に返す。指摘が無ければ表の代わりに「指摘なし」と書き、読んだ範囲だけを示す。

```markdown
## plugin-review: {plugin の name}

- 読んだ doggies: {repo のルートの絶対パス}（版 {version}、{見つけた手順: 引数 / core_dir / 今いるフォルダ / 隣のフォルダ / 利用者の指定}）
- plugin の requires.doggies: {指定}（{この版で満たす / 満たさない}）
- 読んだ plugin の skill: {葉の名前の列}
- 読んだ plugin の開発の決まり: {ファイル名の列。無ければ「なし」}

| # | 種類（重複・食い違い・越境・要確認） | plugin 側の path:line | doggies 側の path:line（repo のルートから） | 内容（1 文） | 寄せる先 |
|---|---|---|---|---|---|
```

- 「寄せる先」は、doggies（plugin から消すか、内蔵 skill を起動する形に変える）か、
  plugin（doggies 側の決まりが plugin の成果物に合わない。doggies の Issue にする）。
- 表のあとに、直す順番の提案を 3 行までで添える。
