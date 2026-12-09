# Knowledge Contract

knowledge family の consumer skill（`/ingest` / `/wikify` など）と、プロジェクトの
knowledge base（LLM Wiki）との間の契約。

consumer skill 本体（各 `SKILL.md`）はプロジェクト固有の知識（ディレクトリ名・
スタック・ドメイン語彙など）を一切持たない。knowledge base の**場所**は本契約の
発見規則（§1）で解決し、**内部構造**は root からの相対レイアウト（§2）として定義する。

## 1. knowledge root の発見（Discovery）

consumer skill は knowledge root を以下の優先順位で解決する。
**ディレクトリ名の規約（`knowledge/` 等）に依存した推測はしない**。

### 1.1 frontmatter 宣言（最優先）

プロジェクトが repo root の `CLAUDE.md` frontmatter で明示的に宣言している場合、
それを使う:

```yaml
---
knowledge_root: docs/wiki/
knowledge_sources: raw-materials/   # 任意。省略時は <knowledge_root>/sources/
---
```

| キー | 規約 |
|---|---|
| `knowledge_root` | repo root からの相対パス。knowledge base の root を指す |
| `knowledge_sources` | 生ソース置き場の相対パス。**省略時は `<knowledge_root>/sources/`** |
| `knowledge_lint_targets` | §6.1 参照。code-drift lint の照合対象（任意） |

`knowledge_sources` の remap は、組織の慣習で生ソース置き場が wiki 本体と
分離しているプロジェクト（例: 納品物管理規約で生ソースの置き場所が固定されている
ケース)を吸収するためにある。デフォルトで足りるプロジェクトは宣言不要。

### 1.2 マーカー探索（宣言なし時）

`index.md` と `log.md` が**同居するディレクトリ**を knowledge root とみなす
（`.git` を探す git と同じ原理。ディレクトリ名は判定に使わない）:

```bash
# 探索例: 深さ 3 まで。VCS / 依存ディレクトリは除外
find . -maxdepth 3 -name index.md \
  -not -path '*/node_modules/*' -not -path '*/.git/*' \
  -execdir test -f log.md \; -print
```

- **候補が 1 つ** — それを root として採用する
- **候補が複数** — ユーザに提示して選ばせる
- **候補が 0** — §1.3 へ

### 1.3 ask-once-persist（未発見時）

ユーザに knowledge base をどこに置くか（または既存の場所）を確認し、

1. root 直下に `index.md`（カタログ）と `log.md`（メタログ）を scaffold する
2. repo root の `CLAUDE.md` frontmatter に `knowledge_root: <path>` を追記する
   （frontmatter ブロックが無ければファイル先頭に挿入する）

以降のセッションは §1.1 で即解決する。**毎回ユーザに聞いてはならない**
（ask-once）。

## 2. レイアウト（root 相対）

```
<knowledge_root>/
├── index.md       # カタログ。LLM が最初に読むファイル（必須・マーカー）
├── log.md         # append-only メタログ（必須・マーカー）
├── sources/       # 不変の生ソース（knowledge_sources で remap 可）
├── topics/        # ドメインルール・外部仕様の wiki page
├── decisions/     # 設計判断（ADR）
├── styles/        # 規約・スタイルガイド
└── feedback/      # 現場の声・観察（日付付き）
```

| 分類 | カテゴリ | 例 |
|---|---|---|
| ドメインルール / 外部仕様 | `topics/` | `topics/payment-reconciliation-flow.md` |
| 設計判断 | `decisions/` | `decisions/011-adopt-event-sourcing.md` |
| 規約 | `styles/` | `styles/error-message-tone.md` |
| 現場の声・観察 | `feedback/` | `feedback/onboarding-confusion-20260415.md` |

カテゴリディレクトリは**必要になった時点で作ればよい**（空ディレクトリの事前作成は
不要）。上記 4 カテゴリで足りない知識領域が出た場合は、新カテゴリの濫造より
`topics/` への収容を優先する。

### 2.1 参照専用 sources サブディレクトリ

`sources/` 配下には、wiki 化せず参照のみに使う素材（大量の PDF アーカイブ等）を
置くサブディレクトリを作ってよい。参照専用サブディレクトリは `index.md` に
**アノテーションで明示**する:

```markdown
## Sources

- `sources/archives/` — 参照専用（ingest 対象外）: 過去資料の原本アーカイブ
```

`index.md` でこの宣言を持つサブディレクトリは、未 ingest 検出（§6.4）の対象外。

## 3. index.md — カタログ

- knowledge base の全 wiki page を 1 行ずつ列挙する（パス + 一言サマリ）
- LLM が knowledge base に触れるとき**最初に読むファイル**
- wiki page の新規作成・改名・削除時は必ず同一変更内で index.md を更新する

## 4. log.md — append-only メタログ

ingest / wikify / lint の操作履歴。**過去エントリの編集・削除は禁止**（append-only）。
consumer skill は起動時に**直近 5 エントリを読み**、重複作業や pending TODO を確認する。

```markdown
## YYYY-MM-DD

- INGEST: sources/<file> → <更新した wiki page 群>
  - 波及: N 件の候補を確認、M ページ更新
- WIKIFY: <new-or-updated-page>
  - Synthesis source: <会話の要約 1 行>
  - Sources of synthesis: <裏付け source/wiki の一覧>
- LINT: clean | issues=N (詳細 ↓)
  - <orphan, broken-link, stale 等の具体>
- INGEST [pending]: <次回 ingest すべき source とその理由>
```

## 5. トレーサビリティ

wiki page は**出自を辿れる状態を保つ**。これが破れると、権威ある一次情報由来か
LLM 推論由来かを区別できなくなり、wiki 全体の信頼度が下がる。

### 5.1 ingest 由来のページ

冒頭に source トレーサビリティを記載する:

```markdown
> Source: [sources/ファイル名](../sources/ファイル名) — YYYY-MM-DD ingest
```

### 5.2 synthesis 由来のページ（wikify）

冒頭に synthesis 由来であることを明示し、末尾に `## Sources of synthesis`
セクションを**必須**で置く:

```markdown
> Synthesized: YYYY-MM-DD via /wikify
> 関連: [page1](path), [page2](path)

[本文]

## Sources of synthesis

この page の論拠となった source / wiki page:

- [sources/xxx](../sources/xxx) — どの主張の裏付けか
- [topics/yyy.md](yyy.md) — どの主張の裏付けか
```

### 5.3 クロスリファレンス

関連ページ間の `関連:` リンクは**双方向**に張る（A→B だけでなく B→A も）。

## 6. Lint — 整合性チェック

consumer skill（`/ingest` / `/wikify`）は書き込み操作の後に必ず lint を実行する。
本節がその共通仕様（各 SKILL.md は本節を参照し、手順を重複定義しない）。

### 6.1 wiki page ↔ コードベース乖離検出（宣言ベース）

repo root の `CLAUDE.md` frontmatter に `knowledge_lint_targets` が宣言されている
場合のみ実行する:

```yaml
---
knowledge_root: knowledge/
knowledge_lint_targets:        # canonical なコード artifact のパス / glob
  - db/schema/*.sql
  - proto/**/*.proto
---
```

各 wiki page の主要な主張（テーブル名・API エンドポイント・型名等）を、宣言された
artifact と照合し、乖離を報告する。

**未宣言の場合は本チェックをスキップ**し、lint レポートに
「code-drift lint: skipped（`knowledge_lint_targets` 未宣言）」と明記する。
スキップを暗黙に行ってはならない（カバレッジの誤認を防ぐ）。

### 6.2 wiki page 間の矛盾検出

異なる wiki page 間で矛盾する記述がないか確認する。

### 6.3 孤立・リンク切れ検出

- `index.md` に載っていない wiki page がないか（orphan）
- `index.md` のリンク先が実在するか
- wiki page 内のクロスリファレンスが有効か

### 6.4 source の未 ingest 検出

`sources/` に生ソースがあるのに対応する wiki page が無い・更新されていないケースを
検出する。§2.1 の参照専用サブディレクトリは対象外。

## 7. 永続化適性ゲート

以下のいずれかに該当する内容は **wiki に書き込んではならない**:

| 禁止対象 | 理由 | 代替 |
|---|---|---|
| コード由来 synthesis（「この関数はこう動く」等） | コード変更で即 stale 化する | コードを直接読む |
| 時事的状態（「いまの PR は」「現在のスケジュールは」等） | Issue / PR / git log が canonical | そちらを参照する |
| 裏付けの無い synthesis | 信頼度の汚染源になる | まず `/ingest` で裏付け source を取り込む |

書き込んでよいのは、不変のドメイン知識・業務ルール・外部仕様とその統合のみ。

## 8. 不変条件

- `sources/`（または `knowledge_sources` 宣言先）のファイルは**絶対に変更しない**
  （不変の生ソース）
- `log.md` は append-only。過去エントリの編集・削除禁止
- wiki page への書き込みは**ユーザの承認を得てから**行う（提案 → 同意 → 実行）
- 1 つの操作で `index.md`・クロスリファレンス・`log.md` を必ず同期させる
  （wiki page だけ書いて index を更新しない、を禁止）
