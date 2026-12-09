---
name: ingest
description: |
  knowledge base の生ソース（sources/）から wiki page を作成・更新し、
  整合性チェック（lint）も毎回行う。Karpathy LLM Wiki パターンの ingest + lint 操作。
  1 ソースが複数 wiki page に波及することを前提とする。
  knowledge base の場所は契約（references/knowledge-contract.md §1）の発見規則で
  解決するため、プロジェクト固有の設定は不要。
  `/ingest <file>` で特定ファイルの取り込み、`/ingest` で未取り込みチェック + lint。
argument-hint: "[sources/filename]"
---

# Ingest — 生ソースから知識を抽出 + 整合性チェック

knowledge base の生ソースを wiki page に抽出し、毎回 lint（整合性チェック）も行う。

## 依存

- **契約**（本スキル同梱）: `references/knowledge-contract.md`
  - §1 knowledge root の発見 / §2 レイアウト / §4 log.md 形式 /
    §5 トレーサビリティ / §6 Lint / §8 不変条件

## 重要な前提: 1 ソース → 多ページ波及

1 つの source の ingest は、関連する複数の wiki page (5–15 ページ) に波及することを
期待する。「source を読んで 1 ページだけ更新して終わり」は不十分。

## ワークフロー

### Step 0: knowledge root の解決とメタログ確認

1. 契約 §1 の発見規則で knowledge root と sources ディレクトリを解決する
   （frontmatter 宣言 → マーカー探索 → ask-once-persist）。
   以降、`<root>` / `<sources>` は解決済みパスを指す
2. `<root>/log.md` の直近 5 エントリを読む。pending TODO や直近の lint 指摘があれば
   今回の ingest で消化できないか検討する

### Step 1: Ingest（知識の抽出）

#### `/ingest <file>` — 特定ファイルの取り込み

1. `$ARGUMENTS` で指定されたファイルを `<sources>` から読む
2. 既存の wiki page（`<root>/index.md` → 各ページ）を読み、**関連候補を 5–10 件挙げる**
3. 以下を実行する:
   - **波及範囲の探索**: 候補ページを横串で確認し、source の情報がどこに影響するかを
     判定する
   - **既存ページの更新**: 関連ページそれぞれに必要な補強・修正を加える
   - **新規ページの作成**: 既存ページではカバーできない新しい知識領域があれば
     `topics/` に新規作成する
   - **意思決定の記録**: 設計判断に関わる内容があれば `decisions/` に ADR を作成する
   - **双方向クロスリファレンス**: 関連ページ同士に `関連:` リンクを双方向に張る
     （A→B だけでなく B→A も。契約 §5.3）
4. `<root>/index.md` を更新する（新規ページの追加、既存エントリのサマリ修正）
5. **→ Step 2（Lint）に進む**

#### `/ingest` — 引数なし

1. `<sources>` 内の全ファイルを一覧する
2. `<root>/index.md` を読み、各 source が wiki page に取り込まれているかを照合する
3. 未 ingest のファイルがあればユーザーに提示し、どれを ingest するか確認する
4. ingest を実行した場合も、しなかった場合も **→ Step 2（Lint）に進む**

### Step 2: Lint（整合性チェック）

**毎回必ず実行する。** ingest の後でも、引数なしでも、常にこのステップを行う。
手順は契約 §6 に従う:

- **§6.1 wiki ↔ コードベース乖離検出** — `knowledge_lint_targets` 宣言がある場合のみ。
  未宣言ならスキップし、レポートに「code-drift lint: skipped（`knowledge_lint_targets`
  未宣言）」と明記する（暗黙スキップ禁止）
- **§6.2 wiki page 間の矛盾検出**
- **§6.3 孤立・リンク切れ検出**（orphan / broken-link / クロスリファレンス死活）
- **§6.4 source の未 ingest 検出** — 参照専用サブディレクトリ（契約 §2.1）は対象外

### Step 3: log.md への追記

**append-only**。今回の ingest / lint の結果を `<root>/log.md` 末尾に、
契約 §4 の形式で追記する。過去エントリは絶対に編集・削除しない。

### Step 4: レポート

結果を以下の**固定セクション構造**でユーザーに報告する（該当なしの節は
「特になし」と明示する）:

```
# Knowledge Report — YYYY-MM-DD

## Ingest
- [取り込んだファイルと更新した wiki page、または「取り込みなし」]
- 波及範囲: N ページに反映

## Lint

### Code drift（コードと乖離）
- topics/xxx.md: [具体的な乖離内容]（または skipped / 特になし）

### Contradictions（矛盾）
- topics/a.md vs decisions/b.md: [矛盾の内容]

### Orphans（孤立）
- topics/yyy.md: index.md に未掲載

### Undigested sources
- sources/zzz.xlsx: 対応する wiki page なし

## Summary
- Pages checked: N
- Issues found: N
- Recommended actions: [箇条書き]
```

## wiki page の書き方ルール

### 新規作成時

- ファイル冒頭に `# タイトル` を書く
- 冒頭に source トレーサビリティを記載する（契約 §5.1）:
  ```
  > Source: [sources/ファイル名](../sources/ファイル名) — YYYY-MM-DD ingest
  ```
- 関連する既存 wiki page へのクロスリファレンスを含める:
  ```
  関連: [ページ名](../topics/xxx.md), [決定記録](../decisions/yyy.md)
  ```

### 更新時

- 既存の構造・文体を維持する
- 追記部分に source トレーサビリティを付ける
- 変更内容が大きい場合は AskUserQuestion で確認を取ってから書き込む

## 重要なルール

- `<sources>` のファイルは**絶対に変更しない**（不変の生ソース。契約 §8）
- wiki page の更新はユーザーに差分を見せてから実行する（大きな変更の場合）
- `log.md` は **append-only**。過去エントリの編集・削除禁止
- コード由来の synthesis を wiki に書き込まない（永続化適性ゲート。契約 §7）。
  会話で得た synthesis を wiki 化したい場合は `/wikify` を使う
