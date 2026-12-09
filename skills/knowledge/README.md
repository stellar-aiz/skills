# knowledge family

プロジェクトの knowledge base（Karpathy LLM Wiki パターン）を運用するスキル群。
不変の生ソースから wiki を育てる `/ingest` と、会話の synthesis を結晶化する
`/wikify` を、共通の契約（`contracts/knowledge-contract.md`）で繋ぐ。

## 含まれるスキル

| スキル | 役割 |
|---|---|
| `ingest` | `sources/` の生ソースから wiki page を作成・更新し、毎回 lint も行う |
| `wikify` | 会話で生成された synthesis（3 ソース以上の統合）を wiki page に永続化する |

## 想定フロー

```
生ソース（規則書・議事録・外部仕様 …）
    │
    └──/ingest──▶ wiki page（topics/ decisions/ styles/ feedback/）+ lint
                       │
        会話での横断 synthesis ──/wikify──▶ wiki page（裏付けリンク必須）+ lint
```

- `/ingest` は冪等（生ソースが trust source）。`/wikify` は LLM 推論を書き込むため、
  永続化適性ゲート（契約 §7）と `Sources of synthesis` 必須規則（契約 §5.2）で
  wiki の信頼度を守る
- どちらも書き込み後に lint（契約 §6）を実行し、orphan / broken-link / 矛盾 /
  コード乖離を検出する

## 契約（contracts/）

| 契約 | 内容 | consumer |
|---|---|---|
| `knowledge-contract.md` | knowledge root の発見規則・レイアウト・log.md 形式・トレーサビリティ・lint 仕様・永続化適性ゲート | ingest / wikify |

`contracts/` が**単一ソース**で、各スキルの `references/` には
`skills/knowledge/scripts/sync-contract.sh` が物理コピーを配布する
（スキル単体のディレクトリ内で参照を解決するため）。

### knowledge base の場所はプロジェクト類型に依存しない

knowledge root は「`index.md` と `log.md` が同居するディレクトリ」という
**マーカー探索**で発見する（契約 §1.2）。`knowledge/` でも `3_KnowledgeSource/` でも
ディレクトリ名は問わない。見つからない場合のみ初回にユーザへ確認し、repo root の
`CLAUDE.md` frontmatter に永続化する（契約 §1.3。`/bootstrap` の `env_provisioner`
宣言と同じ ask-once-persist パターン）:

```yaml
---
knowledge_root: 3_KnowledgeSource/
knowledge_sources: 3_KnowledgeSource/raw/   # 任意。省略時は <root>/sources/
knowledge_lint_targets:                     # 任意。宣言時のみ code-drift lint
  - db/schema/*.sql
---
```

## インストール

[root README](../../README.md#インストール更新削除) のplugin手順で
`knowledge@stellar-skills` を導入する。

## 契約を編集したら

```sh
make sync     # contracts/ → 各スキル references/ へ複製
make verify   # drift チェック（pre-commit と同等）
```
