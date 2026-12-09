---
name: atlas
description: Atlas. いまのコードの型・データ・外との接点と、境界を通らない参照を、.atlas/ の記録と図にするときに使う。
---

# atlas — いまの構造と境界を、記録と図にする

対象リポジトリのいまのコードを読み、`.atlas/` に次の 4 つを作る。すでにあれば更新する。

| ファイル | 中身 | 作り方 |
|---|---|---|
| `atlas.json` | 事実。型、参照、境界の定義、データ、外との接点 | コードを読んで書く |
| `layout.json` | 描画。図に出す箱、まとまり、位置 | 決めて書く |
| `notice.json` | 気づき。対象の id、事実、場所、確かめていないこと | 読んで気づいたら書く |
| `index.html` | 上の 3 つを埋め込んだ図 | `scripts/build.py` が作る |

`index.html` は 3 つのタブ（型と境界、データ、外との接点）を持ち、どのタブも
「箱、線、境界、1 か所にまとまっていないもの（赤）」で描く。

## 重要

- 書くのは、いまコードにあることだけ。決めただけで実装していない設計は書かない。
- `atlas.json` に評価や意見を書かない。読んで気づいたことは `notice.json` に書く。
- 赤の数は書かない。`atlas.json` の参照と定義から、スクリプトが計算する。
- 場所は必ず実在の `file` と行番号で書く。記憶や推測で書かない。
- 変えるのは `.atlas/` の中だけ。コミットや push は、指示があるまでしない。

## 手順

### 1. 状態を確かめる

- リポジトリのルートと、`git rev-parse --short HEAD` のコミットを控える。
- `.atlas/atlas.json` が無ければ初回、あれば更新（「更新」の節）として進める。
- 作業ツリーに未コミットの変更があれば、含めて読んだことを報告に書く。

### 2. 範囲を決める

製品のコードがあるディレクトリを `scope.roots` に書く。テスト、生成物、取り込んだ
外部のコードは外す。範囲の近くにあって読まなかったもの（テスト、テンプレート、
静的なファイルなど）を `scope.excluded` に書く。

### 3. 型と参照を取り出す

[references/extraction.md](references/extraction.md) の手順で、範囲の中の型をすべて
`types.nodes` に、型から型への参照をすべて `types.refs` に書く。図に出すかどうかは、
ここでは考えない。

### 4. 境界を定義する

[references/criteria.md](references/criteria.md) の基準で、境界を `types.boundaries`
に書く。境界ごとに、隠す側、境界になっている型、通ってよい型を決める。
コードに形のある境界が無ければ、`boundaries` は空にして、報告にそう書く。

境界や型のまとまりが GoF のデザインパターンの形をしていれば、
[references/patterns.md](references/patterns.md) に従って `types.patterns` に書く。
図では、境界が壁に、パターンが決まった形になる。当てはまるものが無ければ書かない。

### 5. データと、外との接点を書く

- `data`: 保存するデータ（テーブル、ファイル）と項目、データどうしのつながり、
  どの型がどこで読む・書くか、データごとの窓口の型。
- `ext`: 外から入ってくる口と、出ていく先（API、ほかのプロセス、環境変数、
  ほかのツールのファイルなど）、どの型がどこで触るか。

窓口の基準は criteria.md にある。

### 6. 検査する

```bash
python3 scripts/check.py <リポジトリ>/.atlas
```

非 0 のときは、出た原因を `atlas.json` で直す。exit 0 になるまで先へ進まない。
この時点では、`layout.json` と `notice.json` は無くてよい（あれば一緒に検査される）。
項目の定義は [references/schema.md](references/schema.md) にある。

### 7. 配置を決め、図を作る

[references/layout.md](references/layout.md) の手順で `layout.json` を書き、
検査を通してから、図を作って画像で確かめる。

```bash
python3 scripts/check.py <リポジトリ>/.atlas && python3 scripts/build.py <リポジトリ>/.atlas
```

### 8. 気づきを書く

読む途中で気づいた事実を `notice.json` に書く。1 件ごとに、対象の箱か線の id、
事実、場所、確かめていないことを書く。「どう直すか」は書かない。気づきが無ければ
`notices` を空の一覧にする。書いたら、検査と生成をやり直す。

### 9. 報告する

次を、会話に短く返す。

- `index.html` のパス
- 型・参照・データ・外のものの数と、3 つのタブの赤の数（`check.py` の出力）。
  赤の数え方は、型と境界とデータが「場所の行の数」、外との接点が「外のものの数」
- 図に出していない型の数
- 確かめていないこと（読んでいない範囲、取り出しの漏れの心配、目で見ていない表示）

## 更新

- `atlas.json` の `commit` から HEAD までに変わったファイルを、
  `git diff --name-status <commit>..HEAD -- <roots>` で出す。
- 先に検査を実行し、ずれた場所の一覧を出す。直す範囲の目安になる。
- 変わったファイルについて、型、参照、読み書き、外との接点を取り直す。行番号は
  ファイル全体で取り直す。差分の中身を読み、消えた型と、消えた参照（型は残って
  いても、使う行が無くなったもの）を消す。
- `commit` を HEAD に書き換え、検査を通す。検査は変わっていないファイルの場所も
  確かめるので、ずれた行番号はここで見つかる。
- `types.patterns`: 役に書いた型と参照が残っているかを確かめ、形が変わっていれば直す。
- `layout.json`: 消えた id の箱を消し、新しい箱を足す。残る箱の位置は変えない。
- `notice.json`: いまの気づきは残す。指す先が消えたものは、事実を確かめ直して
  直すか消す。変わったところを読んで新しく気づいたことは、足す。

## 参照

- [references/schema.md](references/schema.md) — 3 つの JSON の項目
- [references/criteria.md](references/criteria.md) — 境界・パターン・窓口とみなす基準、
  図に出す箱の基準、タブを足す条件
- [references/patterns.md](references/patterns.md) — パターンの種類、役の名前、
  成り立ちの最低条件、図の形
- [references/extraction.md](references/extraction.md) — 型と参照の取り出し方
- [references/layout.md](references/layout.md) — 配置の決め方と確かめ方
- `scripts/check.py` / `scripts/build.py` — 検査と生成（Python の標準ライブラリのみ）
