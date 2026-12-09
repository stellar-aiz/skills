# development family

開発ワークフロー（Issue 起票 → 仕様詰め → 実装 → PR → UAT → 後片付け）を
カバーするスキル群。Issue / PR 本文を共通の契約（`contracts/`）で繋ぐことで、
個別スキルを単独で呼んでも、連結して呼んでも整合する。
`support` / `reap` / `missu` は契約を持たないが、この流れの前後で使う点検・対応として
同じfamilyに置く。

## 含まれるスキル

| スキル | 役割 |
|---|---|
| `bootstrap` | プロジェクトのスタックを調査して env_provisioner を生成・宣言する（station 0） |
| `issue` | ユーザ報告を受け取り、コードベース調査の上で GitHub Issue を作成 |
| `grill` | 曖昧な Issue を追及し、`/tackle` が即実装できる契約準拠の仕様書に昇格 |
| `tackle` | Issue を読んで実装・検証し PR 作成まで一気通貫 |
| `uat` | PR/Issue の受け入れ条件を指定環境で実行し PASS/FAIL/SKIP で報告 |
| `yolo` | Issue を起点に grill → tackle → UAT を人ゲート無しで回す単一マインドのオーケストレータ。委譲せず main loop が端から端まで一貫して回す（既定の入口） |
| `dispatch` | `yolo` と同じチェーンの委譲版。労働は model 明示の subagent へ、判断は main loop に残す。コスト最適化・大規模向け |
| `triage` | open Issue を filter 付きで棚卸しし、並列 PR 化に向く Issue を選定して fleet manifest（`.fleet/`）の選定節を書く（batch 駅 1） |
| `fleet` | manifest（または Issue 番号群）を受け、Issue 丸ごとを単位に yolo worker を並列 fan-out。model 割当・監視・越境判断の昇格まで（batch 駅 2） |
| `sweep` | batch の PR 群を統合ワークスペースで実測検証し、狭間を裁定してゲート付きでマージ。最後に tidy を内包実行（batch 駅 3） |
| `tidy` | `origin` の default を ff で取り込み、マージ済み / upstream gone なローカルブランチと不要 worktree（+ 対応する env_provisioner env、closed な fleet manifest）を掃除 |
| `support` | 問い合わせを調査し、非エンジニア向け Slack 返信案を生成 |
| `reap` | 現実では解決済みなのに open のまま残った GitHub Issue を棚卸しクローズ。`/issue` の逆向きで、`/triage` が「解決済み疑い」とした Issue の close を引き受ける |
| `missu` | 「今のセッションに残タスクは無いか」を read-only で点検し、安全に exit できるか判定 |

## 想定フロー

```
/bootstrap（初回のみ）
    │ env_provisioner 生成 + CLAUDE.md 宣言
    ▼
ユーザ報告 ──/issue──▶ Issue ──/grill──▶ 仕様確定 Issue ──/tackle──▶ PR ──/uat──▶ PASS/FAIL ──/tidy──▶ branch/worktree 掃除
                                                                                                      │
                                                                                  非エンジニア向け返信 ◀──/support──┘

（batch 運用: 複数 Issue を 1 run で PR 化して着地させる）
/triage ──選定──▶ .fleet/manifest ──/fleet──▶ PR × N（worker = yolo、model 割当） ──/sweep──▶ 統合検証 → ゲート付きマージ ──内包──▶ /tidy
```

各スキルは独立に呼び出せる。`/issue` → `/grill` → `/tackle` → `/uat` の各駅は
**自駅の出力フォーマット**（`<skill>/references/` の template）に従って Issue / PR /
レポートを吐き、駅間の整合は保守契約 `contracts/rail.md` が定める。`/uat` と `/tidy` は
環境契約（`contracts/env-contract.md`）で env_provisioner を共有する。BLOCKED / 承認
ゲートの作法は `contracts/interaction-contract.md` に集約。

## 出力フォーマット（各駅の references/）

| template | 内容 | 所有 skill |
|---|---|---|
| `issue-body.{ja,en}.md` | `/issue` が作る Issue 本文の完全形（AC-n・タグ記法を含む） | issue |
| `grill-augment.{ja,en}.md` | `/grill` が Issue に追記する `## 意思決定` テーブルと更新規則 | grill |
| `pr-body.{ja,en}.md` | `/tackle` が作る PR 本文の完全形 | tackle |
| `uat-comment.{ja,en}.md` | `/uat` が投下する検証レポートの完全形 | uat |
| `triage-report.{ja,en}.md` | `/triage` の棚卸しレポート（採用 / 除外 / 次の一手）の完全形。**ローカル HTML として書き出し** | triage |
| `dispatch-report.{ja,en}.md` | `/dispatch` が走り切った後に出す最終レポート（独断点の白状・model 割当・生成 PR の PR カード）の完全形。**ローカル HTML として書き出し** | dispatch |
| `fleet-report.{ja,en}.md` | `/fleet` の集約レポート（越境判断の昇格・worker 結果・PR ごとの visual 解説カード・独断白状）の完全形。**ローカル HTML として書き出し**。PR カード部品の正本 | fleet |
| `second-opinion.md` | `/grill` が仮解釈をユーザに見せる前に第三者 LLM へ反証だけをさせる手順（capability 判定・read-only 起動形・prompt 先貼り・白状）。判断層は移さない | grill |
| `fleet-worker-prompt.md` | `/fleet` が worker に渡す委譲 prompt の完全形（yolo 準拠・越境セクション義務・evidence 記法・構造化返答） | fleet |

GitHub に永続化する artifact（Issue / PR / UAT コメント / grill 追記）と、triage / fleet /
dispatch がローカル HTML ファイルとして書き出すレポートの言語は consumer repo の
`project_common_language`（repo root `CLAUDE.md` frontmatter。既定 `ja`）で解決し、対応する
`*.{lang}.md` を読む。chat 言語はレポート言語に影響しない。タグ記法・`AC-n` ID・BLOCKED 見出し
等の言語中立トークンは英語固定（`contracts/interaction-contract.md`）。

## 契約（contracts/）

| 契約 | 内容 | consumer |
|---|---|---|
| `rail.md` | 駅間整合の保守契約（貫通語彙・lineage・横断不変条件）。runtime で読まれない | 保守者 / development-contract-check |
| `env-contract.md` | env_provisioner 経由の検証環境ライフサイクル（provision / teardown / list） | bootstrap / tackle / uat / tidy / sweep |
| `interaction-contract.md` | BLOCKED 報告、承認ゲート、判断を説明する言葉（§2.4）、PR / Issue の URL 付記（§3）、実行シェル（§6） | issue / grill / bootstrap / tackle / uat / tidy / dispatch / yolo / triage / fleet / sweep |
| `fleet-manifest-contract.md` | batch の run-scoped 状態ファイル（`.fleet/`。置き場所・git 保護・正本境界・固定セクション・駅所有） | triage / fleet / sweep / tidy |
| `codex-lane.md` ＋ `codex-{plan,completion}.schema.json` | `--codex` 時に労働層をローカル `codex exec` へ出す lane（phase 構造・起動コマンド・prompt 先貼り・劣化と白状）。判断層は交換しない | tackle / dispatch |

`contracts/` が**単一ソース**で、各スキルの `references/` には `skills/development/scripts/sync-contract.sh`
が物理コピーを配布する（スキル単体のディレクトリ内で参照を解決するため。
`rail.md` は runtime で読まれないので sync されない）。

## インストール

[root README](../../README.md#インストール更新削除) のplugin手順で
`development@stellar-skills` を導入する。

## 契約を編集したら

repo root で:

```sh
make sync     # contracts/ を各スキルの references/ に複製
make verify   # 契約・テンプレート・配布定義と関連テストを検査
```

`make git-hooks` でhookを導入すると、コミット前に契約・テンプレート・
description・配布定義を検査する。契約を編集して `make sync` を忘れた場合も阻止する。
公開前には、関連テストも含む `make publish-dry-run` を実行する。

developmentのdescriptionは160 UTF-8 bytes以内とする。別familyの基準には適用しない。
