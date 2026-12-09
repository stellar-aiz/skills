# 記録・手順書・憲章の書式

## 置き場は docs/ の 3 種と入口

| 置き場 | 何を置くか | frontmatter | 更新 |
|---|---|---|---|
| `docs/constitution.md` | 憲章。正典はここだけ | — | 原則が変わったとき |
| `docs/*.md` | 今のコードで正しいことが求められる手順書・対応表・外部向け説明 | `kind: guide` | 古くなったら直す |
| `docs/history/YYYYMMDD_slug.md` | 日付順の記録。決定（なぜそう決めたか）と調査・PoC・実機 acceptance・根本原因 | `date` / `kind` / `principles` / `status` | 更新しない。消してよい |

入口（`CLAUDE.md` / `AGENTS.md`）は作業規約と憲章の読み込み指示だけを持つ（§入口からの読み込み）。

`decisions/` と `reports/` にディレクトリを分けない。区別は `kind` で足りる。

これ以外の置き場（`adr/`・`decisions/`・`knowledge/`・`doc/`・`.claude/rules/`・生成された地図・各モジュール直下の `README.md`）は、上の置き場へ畳むか消す。パッケージ配布物として README が要るもの（npm 等）だけは残す。

## 記録の frontmatter

```yaml
---
date: 2026-07-02
kind: decision            # decision | report
principles: [confinement, minimum-deps]   # 適用した憲章の原則 id。report には付けない
status: obsolete          # 任意。obsolete（現行の挙動の根拠にしない）| unimplemented（合意のみでコードが無い）
reason: 対象の X は #NNN で廃止。Y へ移った   # status を付けたときだけ
---
```

印の無い記録は「書かれた日付の時点で正しかったもの」として読む。食い違いが分かったら本文は直さず `status` と `reason` を足す。

## 決定の記録（decision）の本文

3KB 目安。2 節だけ。

```markdown
# <決定を 1 文で>

**Date**: YYYY-MM-DD（改訂があれば「改訂 YYYY-MM-DD」。本文は改訂後のみ）
**Status**: Accepted。<実装状況が部分的なら明記: 「前提条件のみ実装済み」等>
**正本（コード）**: `path/to/module.py`（何が書いてあるか）/ `tests/...`（何を固定しているか）

## 決定

<何をどうすると決めたか。派生する不変則があれば箇条書き>

## なぜ

<コードから読めない理由。却下した代替は 1 行ずつ。受容した弱点は「見落としではなく判断」と分かる形で>
```

落とすもの: 比較表、PR 計画と完了条件、実測値の羅列、初版からの訂正履歴、完了済みの段階的移行、docstring と同文の実装詳細。残すもの: コードや他文書から**節の名前で参照されている節**（名前ごと）。

## docs/README.md

1KB 目安。置き場の表、記録の足し方、`status` の意味、手順書の一覧。索引表は作らない（`ls docs/history` で足りる）。

```markdown
# docs — 記録

**設計の正典は [`constitution.md`](constitution.md) の憲章。** それ以外の文書はその適用記録であって正典ではなく、コードと食い違ったらコードが正しい。

| 置き場 | 中身 | frontmatter |
|---|---|---|
| `docs/constitution.md` | 憲章。原則が変わったときだけ直す | — |
| `docs/*.md` | 手順書（<一覧をリンクで>）。古くなったら直す | `kind: guide` |
| `docs/history/` | 日付順の記録。更新しない、消してよい | `date` / `kind` / `principles` / `status` |

記録を足すときは `docs/history/YYYYMMDD_slug.md` に frontmatter を付けて置く。決定は「決定」と「なぜ」の 2 節、3KB 以内。訂正は本文を書き換え、対象が消えたら削除する。今の仕様と食い違うと分かったら本文は直さず `status: obsolete` と `reason` を足す。
```

## 憲章（docs/constitution.md）

```markdown
# 憲章 — N 原則

設計判断はこの N つから導く。

## 1. <一語の名前> — <一文の定義>

<なぜこれが最優先か。1〜2 文。製品の置かれた現実（利用者・配布先）から書く>

- <派生する不変則。2〜4 行。コードから読めないものだけ>

正本: `path/to/module.py`、`tests/...`
```

原則は 5 つまで。作業規約（YAGNI、勝手に実装しない）は原則ではなく入口ファイルの「作業原則」節へ。開発体制（担当領域の分離）も原則ではなく入口ファイルの別節へ。

## 入口からの読み込み

憲章は毎セッション読まれて初めて効く。Markdown のリンクはエージェントが自動では辿らないので、リンクだけで済ませない。

- `CLAUDE.md` がある repo: 冒頭に `@docs/constitution.md` を置く。Claude Code は起動時にこの import を展開する。`CLAUDE.md` が `AGENTS.md` をリンクで指すだけの repo でも、import は `CLAUDE.md` 側に置く
- `AGENTS.md` だけの repo: import 構文が無い。冒頭に「設計判断の前に `docs/constitution.md` を読む」と明記するか、憲章を `AGENTS.md` に inline で置くかを owner に選ばせる。inline を選んだら、置き場の表と `docs/README.md` の `docs/constitution.md` を `AGENTS.md` に読み替える

## 文中の改行

段落・箇条書きの中で桁折り返ししない（1 文 or 1 項目 = 1 行）。表・code block・見出しはそのまま。`scripts/unwrap_md.py` が既存文書を畳む。
