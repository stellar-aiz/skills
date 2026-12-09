# リポジトリガイドライン

## 公用語とセッション設定
- すべてのドキュメント、コミット、Issue、PR、エージェントとのやり取りは
  日本語で記述する。
- 英語のみで書かれた PR / Issue は受け付けず、日本語へ書き直す。

## リポジトリの目的
- ナレッジ運用・プロダクト開発のスキルを1 repoで管理する。
- 配布はClaude Code / Codex向けplugin marketplaceのみ。
  1 family = 1 plugin。familyは `knowledge` / `development` /
  `engineering` / `evaluation` / `design` / `doggies-dev` / `metrics` /
  `consulting` の8つ。
  `doggies-dev` は doggies の plugin を作る人向けで、doggies 固有のパスやコマンドを扱う。
- 読み手による責務の境界はfamily内で守る。開発向けfamilyの運用を
  ほかのfamilyへ一律適用しない。

## ディレクトリ構成
- `skills/<family>/<skill>/SKILL.md` — 配布スキル本体。
- `.claude-plugin/marketplace.json` — 両エージェント共通の配布定義。
  family追加・スキル追加時は同時更新し、実体との一致を検査する。
- `skills/<family>/contracts/` — knowledge / development / evaluationの契約の単一ソース。
  各familyの `scripts/sync-contract.sh` が各スキルへ複製する。複製先はそのscriptが決める。
- `skills/<family>/README.md` — 人間向けのfamilyの目的・連携フロー。
- `scripts/` — 共通検査、git hook、公開処理。
- `CONTEXT.md` — 開発familyの保守者向け語彙。
  runtimeは各スキルに同梱した契約を読む。
- `.claude/skills/development-contract-check/` — repo保守用スキル。
  この1つだけを追跡し、他の個別導入やローカル設定は無視する。

## ビルド・テスト・開発コマンド
- `make git-hooks` — 初回のみhookを設定する。
- `make sync` — knowledge / development / evaluationの契約を複製する。
- `make verify` — 契約・テンプレート・description・portability・配布定義と
  関連テストを検査する。pre-commitは契約・テンプレート・description・配布定義を検査する。
- `make publish-dry-run` — 全検査を実行する。公開やタグ作成はしない。
- `make publish TAG=vX.Y.Z` — 検査後、GitHub Releaseを作成する。
  変更のないmainで実行し、リモートmainとの一致を必須とする。
  release / tagは全family共通。更新元はREADMEの登録手順に従う。

## コーディングスタイルと命名規則
- スキルディレクトリ名はケバブケース（例: `plugin-review`）。
- Markdown は差分が読みやすいよう概ね 80 文字で改行する。
- YAML / JSON / TOML のインデントは 2 スペース。
- スキルのトリガーやパラメータ名はスネークケースを優先する。

## SKILL 定義のベストプラクティス
公式ガイド [The Complete Guide to Building Skills for Claude](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf)
に準拠する。

**掟（最上位原則）: 1 スキル 1 責務。関心事をいたずらに増やさず、集中（focused）・
高凝集（cohesive）・簡潔（concise）に保つ。** スキルは「自分の責務をどう果たすか」
だけを語り、それ以外（兄弟の紹介・比較・宣伝・周辺解説）を抱え込まない。context は
希少な共有資源であり、書くべきか迷ったら**足さない**側に倒す。ガイドの "Start with
**2-3 concrete use cases**" / "Iterate on a **single task** before expanding" /
progressive disclosure はすべてこの一条の言い換え。以下はその**系（corollary）**:

- **Progressive disclosure の三層を分離する**（ガイド "Progressive Disclosure"）。
  - frontmatter `description` = **発見層**。「何を / いつ使うか」を全文ロード前に
    判断させる。スキル間の使い分け・トリガー・positioning はここに一行で書く。
    **先頭語**: description の先頭は pretrained concept（スキル名等の汎用概念語）で始める。
    モデルがその語を読んだ瞬間にドメイン知識が活性化し、後続テキストは誤起動防止の
    スコープ絞り込みとして機能する（例: "Tackle. Issue を…" / "UAT. 受け入れ条件を…"）。
    descriptionの運用上限はdevelopment / engineering / evaluationのみ160 UTF-8 bytes。
    他familyへ160 bytes制限を広げない。
  - SKILL.md 本文 = **実行層**（the actual instructions: どうやるか）。runtime で
    その駅を実行するときだけ読まれる。発見層の情報を本文に持ち込まない。
  - `references/` = **詳細層**。オンデマンドでロードする補助ドキュメント。
- **兄弟スキルの説明・比較を本文に書かない**（DRY / Composability）。
  - ガイドの "work well alongside others, not assume it's the only capability" は
    「自分だけと思うな」であって「兄弟を解説せよ」ではない。
  - スキル間の比較表は **family README（人間向け発見層）に一本化**し、本文へ再掲
    しない（再掲＝二重ソースでドリフトの種）。
  - 本文に許される他スキル言及は「**自スキルのアイデンティティ定義**」のみ
    （例: 「この契約を所有しない」「この処理は委譲しない」）。相手の宣伝ではなく自分の境界。
- **相互参照は一方向**。必要なら既定 → 上位への一行ポインタを description に置く。
  逆向き（上位 → 既定）は冗長なので書かない。
- **本文は lean に保つ**（ガイド "Instructions too verbose" / "Large context issues"）。
  簡潔・箇条書き・番号付き。重要事項は冒頭か `## 重要` に寄せ、詳細は `references/` へ
  退避する。SKILL.md は 5,000 語未満を目安にする。
- **編集前に必ず問う: 「このファイルは誰が・いつ読むか」**。読者が runtime 実行者なら、
  その判断に効かない情報（発見・比較・宣伝）は削る。目標は「網羅」ではなく「正しい高度」。
- **スキルフォルダ直下に `README.md` を置かない**（ガイド "No README.md"）。説明は
  SKILL.md か `references/` に置く。family ルートの README（人間向け）は別物で可。

## 契約の運用ルール
- 契約は `skills/<family>/contracts/` 配下のみを編集対象とする
  （knowledge: `knowledge-contract.md`、development: 各契約・schema、
  evaluation: 評価仕様の検証器）。
- 各familyの `scripts/sync-contract.sh` がスキル側へ書き出す契約コピーは、
  `make sync` で再生成する手動編集禁止領域。
- `make verify` が drift を検知した場合は `make sync` を実行してから
  コミットする。

## コミットおよび PR ガイドライン
- コミットは**日本語の Conventional Commits**で記述する
  （例: `feat: /tidy スキルを追加`、`fix: /uat の引数順を修正`）。
- 1 PR = 1 論点。マージコミットで取り込み、スカッシュはしない。
  コミットは、それぞれ単独で意味が通る単位で積む。
- 契約を変更した PR は、影響を受けるスキル一覧を本文に記載する。

## セキュリティと配布の注意事項
- 公開repoである。APIキー・内部URL・個人名・クライアント名・案件の情報など、
  公開できないものをファイル・Issue・PR・コミットメッセージに含めない。
- 開発familyでは、配布先で解決できない他repoの内部パス・Issue番号・環境固有識別子も
  避ける。実例を残す場合は特定repoの事例であることと読み替える前提を明記する。
- portability検査はdevelopment / engineering / evaluationだけに適用する。既知の誤検知があるため
  拒否せず警告し、レビューで判断する。インラインコード・fence内の番号は走査せず、
  URLはコード内も検査する。
- `.gitignore` がローカル設定と導入済みスキルを保護していることをpush前に確認する。
- 公開前に `make publish-dry-run` を通す。
- `.claude/skills` の保守スキルは追跡対象であり、`.gitignore` で無視しない。
  ライセンスは意図して付けない（All rights reserved）。
