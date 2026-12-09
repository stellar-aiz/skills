# Stellar AIz Agent Skills

ナレッジ運用・開発のスキルを、1つのrepoからfamily単位のpluginとして配布する。
対応エージェントは **Claude Code / Codex**。必要なfamilyだけを選んで導入する。

## 含まれるスキル

| family | 内容 |
|---|---|
| [knowledge](skills/knowledge/README.md) | LLM Wikiの取り込み・構造化 |
| [development](skills/development/README.md) | Issueから実装・PR・UATまでの開発ワークフロー |
| [engineering](skills/engineering/README.md) | 設計レビュー・影響分析・再設計・図解の横断ツール |
| [evaluation](skills/evaluation/README.md) | LLM アプリの候補を同じ試験で比べる（評価指標と試験づくり・実施・比較表） |
| [design](skills/design/README.md) | 画面を考える順序を揃え、聞き取りから試せるHTMLのmockを作る |
| [doggies-dev](skills/doggies-dev/README.md) | doggies の plugin を作る人の道具（plugin と doggies の決まりの照合） |
| [metrics](skills/metrics/README.md) | skill の呼び出し回数を各自の手元で集計し、共有フォルダへ集める |
| [consulting](skills/consulting/README.md) | ストーリーライン先行で、戦略コンサル品質の PowerPoint 資料を作る |

## インストール・更新・削除

配布経路はplugin marketplaceのみ。
[配布定義](.claude-plugin/marketplace.json)のmarketplace名は `stellar-skills`。
以下の `development` を必要なfamily名に替える。個別スキルの導入経路はサポートしない。

### Claude Code

```sh
# 初回登録（mainを追跡）
claude plugin marketplace add stellar-aiz/skills
# 必要なfamilyだけを導入
claude plugin install development@stellar-skills --scope user
# 更新：配布元を取得してから、選んだfamilyへ反映
claude plugin marketplace update stellar-skills
claude plugin update development@stellar-skills --scope user
# 削除：他familyは残る
claude plugin uninstall development@stellar-skills --scope user
```

導入・更新後は新しいセッションを開始する。
一時的に外す場合は `claude plugin disable development@stellar-skills`。
完全な呼び出し名は `/development:grill` のようにfamily名を含む。
短い名前とスキル間連鎖の追加検証は後続作業とする。

### Codex

```sh
# 初回登録（mainを明示）
codex plugin marketplace add stellar-aiz/skills --ref main
# 必要なfamilyだけを導入
codex plugin add development@stellar-skills
# 更新：このmarketplaceの導入済みpluginを更新
codex plugin marketplace upgrade stellar-skills
# 削除：他familyは残る
codex plugin remove development@stellar-skills
```

導入・更新後は新しいセッションを開始する。
`upgrade` の指定単位はmarketplaceであり、同じmarketplaceの導入済みfamilyも
更新対象になる。未導入familyをまとめて入れる操作ではない。

### 配布版と更新元

release / tagはrepo全体の `vX.Y.Z` に一本化する。上の登録手順はmainを追跡し、
更新コマンドはmainの内容を取得する。GitHub Releaseの作成だけでは端末を更新しない。
タグ固定で登録した環境は、その参照先を変更するまで新しい版へ進まない。
バージョン文字列をfamilyごとに二重管理せず、配布元commitで版を識別する。

CLIの対応コマンドは `--help` で確認できる。
仕様参考: [Codexのmarketplace](https://developers.openai.com/plugins/build/plugins)、
[Claude Codeのmarketplace](https://code.claude.com/docs/en/plugin-marketplaces)。

## ライセンス

ライセンスは付けていない（All rights reserved）。導入して使うことは妨げないが、
複製・改変・再配布の許諾は与えていない。

## コントリビュート

運用規則は [AGENTS.md](AGENTS.md)。公開前は `make publish-dry-run` を実行する。
公開は変更のないmain上で `make publish TAG=vX.Y.Z`。
