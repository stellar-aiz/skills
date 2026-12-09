---
name: wikify
description: |
  会話で生成された synthesis（複数 source/wiki page を統合した知識）を wiki page に
  永続化する。Karpathy LLM Wiki パターンの「query → file-back」操作。揮発する会話を
  結晶化させて、次回以降は同じ統合を繰り返さなくて済むようにする。
  knowledge base の場所は契約（references/knowledge-contract.md §1）の発見規則で
  解決するため、プロジェクト固有の設定は不要。
  発火責任は LLM 側。3 ファイル以上を横断した synthesis を返した turn の末尾で
  「`/wikify` しますか?」とユーザに提案する。ユーザ同意があれば実行する。
argument-hint: ""
---

# Wikify — 会話の synthesis を wiki page に結晶化する

会話で 3 つ以上の source / wiki page を統合した synthesis は、放っておくと
**会話キャッシュとともに揮発する**。次回同じ質問が来たら、また同じファイルを横断して
synthesize し直すことになる。`/wikify` はこの揮発を防ぎ、synthesis を永続的な
wiki page として結晶化する。

## 依存

- **契約**（本スキル同梱）: `references/knowledge-contract.md`
  - §1 knowledge root の発見 / §2 レイアウト / §4 log.md 形式 /
    §5 トレーサビリティ / §6 Lint / §7 永続化適性ゲート / §8 不変条件

## `/ingest` との違い

| | `/ingest` | `/wikify` |
|---|---|---|
| 入力源 | `<sources>` の生ソース | 直前の会話の synthesis |
| trust source | 不変の権威ある一次情報 | LLM 推論（**裏付け sources へのリンク必須**） |
| 冪等性 | あり | なし |
| 失敗時の影響 | 解釈ミスは source 突き合わせで修正可 | 裏付け無し synthesis 混入 → wiki 全体の信頼度低下 |

## 発火条件（LLM 側のチェックリスト）

以下のいずれかを満たした turn の末尾で、ユーザに `/wikify` を提案する:

- 3 つ以上の source / wiki page を横断して回答を組み立てた
- ユーザが「整理して」「まとめて」と明示的に依頼した
- 同じ質問が会話内で 2 回以上来た（同じ統合を繰り返している兆候）

提案がユーザに**否定された場合は wikify しない**。

## ワークフロー

### Step 0: knowledge root の解決とメタログ確認

1. 契約 §1 の発見規則で knowledge root を解決する
   （frontmatter 宣言 → マーカー探索 → ask-once-persist）。
   以降、`<root>` は解決済みパスを指す
2. `<root>/log.md` の直近 5 エントリを読む。過去の wikify で似た page を
   作っていないか確認し、重複作成を避ける

### Step 1: Synthesis の抽出

直前の会話から永続化対象の synthesis を抽出する。

### Step 2: 永続化適性の判定（critical）

契約 §7 の永続化適性ゲートを適用する。synthesis が以下のいずれかに該当する場合、
**wikify を中止**してユーザに理由を説明する:

- **コード由来 synthesis**: 「この関数はこう動く」「この認可フローは...」など、
  コードを読んで導いた結論
  - → コード変更で即 stale 化する。コードを直接読む方が良い
- **時事的状態**: 「いまの PR は」「現在のスケジュールは」「直近のデプロイで」など
  - → GitHub Issue / PR / git log が canonical source
- **裏付け不足**: synthesis の論拠が `<sources>` または既存 wiki page で示せない
  - → まず `/ingest` で裏付け source を取り込むべき

該当しない場合（不変のドメイン知識・業務ルール・外部仕様の統合）のみ Step 3 に進む。

### Step 3: 配置先の判定

synthesis が既存 wiki page に**加筆**できるか、**新規ページ**を作るべきか判断する。

#### 既存ページに加筆する場合

該当ページのどこに加筆するかをユーザに提示し、承認を得る。

#### 新規ページを作る場合

契約 §2 の分類表に従い、カテゴリと filename をユーザに提示し、承認を得る:

| 種類 | カテゴリ | 例 |
|---|---|---|
| ドメインルール / 外部仕様 | `topics/` | `topics/payment-reconciliation-flow.md` |
| 設計判断 | `decisions/` | `decisions/011-adopt-event-sourcing.md` |
| コーディング規約 | `styles/` | `styles/error-message-tone.md` |
| 現場の声・観察 | `feedback/` | `feedback/onboarding-confusion-YYYYMMDD.md` |

### Step 4: ページ書き込み

承認された配置先に書き込む。**必須セクション**（契約 §5.2）:

```markdown
# タイトル

> Synthesized: YYYY-MM-DD via /wikify
> 関連: [page1](path), [page2](path)

[本文]

## Sources of synthesis

この page の論拠となった source / wiki page:

- [sources/xxx](../sources/xxx) — どの主張の裏付けか
- [topics/yyy.md](yyy.md) — どの主張の裏付けか
```

`Sources of synthesis` セクションは**必須**。これがないと wiki 全体の信頼度が下がる
（synthesis なのか権威ある一次情報なのか区別できなくなる）。

### Step 5: index.md とクロスリファレンス更新

- `<root>/index.md` に新規ページのエントリを追加
- 関連既存ページに `関連: [新規ページ](...)` を**双方向**で張る（契約 §5.3）

### Step 6: log.md への追記

`<root>/log.md` 末尾に **append-only** で、契約 §4 の形式で追記する:

```markdown
## YYYY-MM-DD

- WIKIFY: <new-or-updated-page>
  - Synthesis source: <会話の要約 1 行>
  - Sources of synthesis: <裏付け source/wiki の一覧>
- LINT [post-wikify]: clean | issues=N
```

### Step 7: Lint

契約 §6 の lint を実行する（broken-link / orphan / source 参照死活）。
§6.1 の code-drift lint は `knowledge_lint_targets` 宣言がある場合のみ
（未宣言ならスキップを明記）。

## 重要なルール

- **必ずユーザの明示的同意を得てから書き込む**。提案 → 同意 → 実行のフロー必須
- **裏付け sources を `## Sources of synthesis` セクションに必ず明記**する
- **コード由来 synthesis は wikify しない**（stale 化のため。契約 §7）
- **log.md は append-only**。過去エントリの編集・削除禁止
- 配置先の判定が難しい場合は、新規ページではなく既存ページへの加筆を優先する
  （新規ページの濫造は wiki の見通しを悪化させる）
