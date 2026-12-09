# 3 つの JSON の項目

ここに無い項目を書くと、`scripts/check.py` が誤りにする。パスはすべて、
リポジトリのルートからの相対で書く。

## 場所（3 つの JSON で共通）

```json
{ "file": "src/store/notes.py", "lines": [6, 12] }
```

- `file`: リポジトリのルートからのパス
- `lines`: 1 から数えた行番号の一覧。範囲は 1 行ずつ並べる

## atlas.json

| 項目 | 中身 |
|---|---|
| `version` | `1` |
| `repo` | リポジトリの名前 |
| `commit` | 確かめたコミット |
| `scope` | `roots`（読んだディレクトリの一覧）。任意で `excluded`（外したもの）、`note` |
| `types` | `nodes`、`refs`、`boundaries`。任意で `patterns` |
| `data` | `stores`、`relations`、`access` |
| `ext` | `things`、`touches` |

### types

`nodes`（型。範囲の中のものをすべて書く）

| 項目 | 中身 |
|---|---|
| `id` | 一意の名前。ふつうは型の名前。入れ子は `外側.内側`。それでも重なるときは、パスを前に付ける |
| `name` | コードに書かれている名前。宣言の行に、この文字列が書かれていること |
| `kind` | その言語での種類（class、struct、interface など）。型を持たないファイルを 1 つの型として書くときは `module` |
| `place` | 宣言の場所。`lines` は宣言の 1 行。`module` のときは 1 行目で、`name` はファイル名かディレクトリ名 |
| `in` | 任意。入れ子のとき、外側の型の `id` |

`refs`（型から型への参照。1 組に 1 つ）

| 項目 | 中身 |
|---|---|
| `id` | `<from>><to>`（例: `App>NoteStore`） |
| `from` / `to` | 型の `id` |
| `kind` | `use`（使う）か `implement`（実装する、継承する） |
| `places` | 参照が書かれている場所の一覧。それぞれの行に、`to` の `name` が書かれていること |

`boundaries`（境界の定義）

| 項目 | 中身 |
|---|---|
| `id` / `name` | 短い記号と、表示する名前 |
| `shape` | 境界の形（どの protocol、どの窓口のクラスか）を 1 文で |
| `via` | 境界になっている型の `id` の一覧 |
| `inside` | 隠す側。`types`（型の `id`）か `dirs`（パスの先頭。`/` で終える）で指す |
| `same_side` | 隠す側と同じ側にいて、直接使ってよい範囲。形は `inside` と同じ |
| `allowed` | 境界の外にいるが、直接使ってよい型（登録する場所など） |
| `hides` / `shows` | 隠しているものと、見せているもの |

境界を通らない参照は、「`to` が `inside` にあり、`from` が `allowed` に無く、
書かれている場所が `same_side` に無い参照」として計算される。数は、その場所の
行の数で数える。

`patterns`（GoF のパターン。任意）

| 項目 | 中身 |
|---|---|
| `id` | 一意の名前 |
| `kind` | パターンの種類。[patterns.md](patterns.md) の 23 種のどれか |
| `roles` | 役の名前から、型の `id` の一覧へ。役の名前と、成り立ちの最低条件は patterns.md にある |
| `boundary` | 任意。このパターンが形を作っている境界の `id` |

### data

`stores`（保存するデータ）

| 項目 | 中身 |
|---|---|
| `id` / `name` | 一意の名前と、表示する名前（テーブル名、ファイル名） |
| `kind` | table、file、key-value など |
| `type` | 任意。中身を表すコード上の型 |
| `fields` | 項目の一覧。それぞれ `name`、`type`、任意で `key`（キーなら `true`）。構造が無ければ空 |
| `window` | 窓口。このデータに触ってよい型の `id` の一覧。窓口に無い型の `access` が赤になり、数は場所の行の数で数える |

`relations`（データどうしのつながり）

| 項目 | 中身 |
|---|---|
| `id` | 一意の名前 |
| `from` / `to` | `store`（データの `id`）と `field`（項目の `name`）。例: `{ "store": "post", "field": "author_id" }` |
| `kind` | `fk`（データベースが守る外部キー）、`ref`（コードが守る参照）、`contain`（中に含む） |
| `from_card` / `to_card` | `one` か `many` |
| `label` | 任意。線に添える短い説明 |

`access`（読み書き）

| 項目 | 中身 |
|---|---|
| `id` | 一意の名前 |
| `type` | 読み書きする型の `id` |
| `store` | データの `id` |
| `mode` | `read` か `write` |
| `places` | 場所の一覧 |

### ext

`things`（外のもの）

| 項目 | 中身 |
|---|---|
| `id` / `name` | 一意の名前（型の `id` と重ねない）と、表示する名前 |
| `dir` | `in`（外から入ってくる口）か `out`（出ていく先） |
| `note` | 任意。短い補足 |

`touches`（触る）

| 項目 | 中身 |
|---|---|
| `id` | 一意の名前 |
| `type` | 触る型の `id` |
| `thing` | 外のものの `id` |
| `verb` | 読む、書く、呼ぶ、起動する、受ける など |
| `places` | 場所の一覧 |

## layout.json

| 項目 | 中身 |
|---|---|
| `version` | `1` |
| `types` | `boxes` と、任意で `groups`、`order` |
| `data` / `ext` | `boxes` |

- `boxes`: `{ "<id>": [x, y] }`。位置は箱の左上。ここにある id だけが図に出る。書ける id は、
  タブごとに決まっている。

  | タブ | `boxes` に書ける id |
  |---|---|
  | `types` | 型（`types.nodes`） |
  | `data` | データ（`data.stores`）だけ。型は書かない。読み書きする型は、箱を押すと右に出る |
  | `ext` | 外のもの（`ext.things`）と、`ext.touches` に出てくる型 |

- `groups`: `name` と `members`（箱の id の一覧）。図の中で、箱をまとめて囲む。
- `order`: 境界の `id` の並び順。図の上から、この順に壁を並べる。書くときは、すべての
  境界の `id` を 1 回ずつ書く。無ければ、`boundaries` に書いた順。

`atlas.json` に境界かパターン（[patterns.md](patterns.md)）が 1 つでもあるとき、型と境界のタブの位置は生成の
ときに計算される。`types.boxes` の位置と `groups` は使われず、`boxes` は「図に出す
型の一覧」としてだけ読まれる。境界になっている型、パターンの役に書いた型、境界を
通らない参照の両端の型は、`boxes` に無くても図に出る。

## notice.json

| 項目 | 中身 |
|---|---|
| `version` | `1` |
| `notices` | 気づきの一覧。無ければ空 |

気づき 1 件の項目。

| 項目 | 中身 |
|---|---|
| `id` | 番号 |
| `tab` | `types`、`data`、`ext` のどれか |
| `targets` | 対象の id の一覧。箱（型、データ、外のもの）か、線（`refs`、`relations`、`access`、`touches`） |
| `fact` | 気づいた事実を 1〜2 文で |
| `places` | 任意。根拠の場所 |
| `unverified` | 任意。確かめていないこと |
