# Rail — development family の整合契約（駅間 consistency layer）

development の 4 駅 `/issue` → `/grill` → `/tackle` → `/uat` は、それぞれ **出力の完全形**を自分の
`references/` に持つ（各 skill 単独で読めて、実装できる・自己完結）。

**本ファイルは runtime で読まれない。** 各 skill は自分の reference だけ読めば出力できる。
rail の役割は別で、独立した 4 出力が **互いに整合しているか**を保証する保守側の契約だ。
駅を跨ぐ語彙の正準名・駅から駅への lineage・全駅共通の不変条件をここで一元管理する。
rail を読むのは **保守者と `development-contract-check`（ドリフト検査）** だけ。

各 template は同じ概念を **自分の役割の視点で** 書いてよい（issue は「誰が困るか」を記録する、
uat は「受益が得られたか」を検証する）。rail はそれらが食い違っていないかを照合する基準になる。

## 1. 貫通語彙（正準名）

各 template はこれを自分の言葉で書く。rail は名前と駅間の対応を固定するだけ。

| 語彙 | 定義 | 撒く駅 | 回収する駅 |
|---|---|---|---|
| **影響主体 X** | この現象で「誰がどう困るか」 | A 現象 | C 要約・現状 |
| **受益主体 Y** | 期待動作で「誰がどんな利益を得るか」。X と別主体であり得る | A 期待動作 | D 受益検証 |
| **AC-n** | 受け入れ条件の安定 ID（駅を跨いで不変）。タグ文法は撒く駅の `issue-body.ja.md` を正とする | A/B 受け入れ条件 | C 受入条件, D 検証結果 |
| **確定方法** | `合意` / `仮採用`（人ゲート無しで安全側に自動採用、`/dispatch`・`/yolo` 用）/ `保留` | B 意思決定 | C 評価観点, `/dispatch`, `/yolo` |
| **batch / fleet manifest** | 並列 PR 化の 1 run と、その run-scoped 状態ファイル（`fleet-manifest-contract.md` が正） | G 選定 / H 実行 | H / I / `/tidy`（closed GC） |
| **越境・残置判断** | worker が自 diff 外の隣接要素に気づきつつ残置した判断。正本は PR 本文の固定セクション | H worker（PR 本文） | H report §1（昇格）, I 裁定 |
| **マージ手順（A / B / C）** | batch の着地計画。A=順序不問 / B=順序必須（理由・マージ操作の副作用つき）/ C=マージ後の自動フォロー（宣言のみ、実行は含まない） | H report §2 | I マージ計画（A/B のみ。C は宣言のため引き継がない） |
| **stacked PR** | cluster 内（= worker 内）で直列依存を branch 親子で表現する opt-in 構成。cluster 間は常に同一 base | H 計画（起動ゲートで採否）/ manifest 実行節 `stack` 列 | I マージ順（親 → 子）, `/tidy`（branch GC） |

## 2. lineage マップ

自己完結した各出力が、駅から駅へどう繋がるか。

| 駅 | 出力する節 | 由来（親） |
|---|---|---|
| A `/issue` | 要約 / 現象+X / 期待動作+Y / 原因調査 / 修正提案 / 受け入れ条件 | （起点） |
| B `/grill` | 意思決定(追加) / 修正提案(更新) / 受け入れ条件(更新) | A の曖昧点 |
| C `/tackle` | 要約 / 目的 / 方針 / 設計 / 受入条件 / 評価観点 / 発見 | A の各節 + B 意思決定 |
| D `/uat` | 総合判定 / 検証結果 / 証跡 / 受益検証 / BLOCKED / 発見 | C 受入条件 + A 受益主体 Y |
| E `/dispatch` | dispatch report（verdict / 仮解釈 / 設計判断 / model 割当 / UAT 結果 / drift） | B 意思決定（仮採用）+ C 受入条件 + D 検証結果 |
| F `/yolo` | 要約 / Critical Points of Review（verdict / 仮解釈 / 設計判断 / UAT 結果 / MUTATING / drift） | B 意思決定（仮採用）+ C 受入条件 + D 検証結果 |
| G `/triage` | manifest 選定節（採用 / 除外 / cluster / model 案） | （起点: open Issues + filter） |
| H `/fleet` | manifest 実行節 / fleet report（要判断 / **マージ手順** / worker 結果 / BLOCKED / 独断 / 残骸） | G 選定 + F yolo（worker engine）の各出力 + worker PR の越境セクション |
| I `/sweep` | manifest 着地節 / sweep report（統合検証 / 狭間と処置 / マージ実績 / tidy 結果） | H 実行 + worker PR の越境セクション + D 検証結果 + **H マージ手順** |

オーケストレータ E `/dispatch` と F `/yolo` は同じチェーンを別姿勢で運ぶ（委譲版 / 単一マインド版）。
末尾レポートは E が model 割当を含み、F は委譲が無いのでそれを持たない。

G → H → I は **batch 軸**（Issue 群を 1 run で運ぶ）の駅で、Issue 単位の A〜D と直交する。
委譲の単位は H が「Issue 丸ごと」（worker = F の単一マインド実行）、E が「Issue 内のフェーズ」。
3 駅は fleet manifest（`fleet-manifest-contract.md`）で繋がり、各駅は自分の節だけを書く。

## 3. 横断不変条件

- **要約（A / C / F）**: Issue・PR・yolo 完了報告は、背景・現状・対応策・判断依頼の要約から
  始め、要約と他節の事実を一致させる（B による更新後も）。書き方は各駅 template が正。

- **固定セクション＋空節明示**: 各駅の出力は固定セクション構造とし、分岐で構成を変えない。
  空節は省略せず「特になし」と明示する。
- **各 template は自己完結**: rail を runtime 参照しない。整合は `development-contract-check` が照合する。
- **BLOCKED 語彙**: `ENV / STATE / SPEC / CONSENT` の protocol は `interaction-contract.md` が正。
- **オーケストレータは下流 SKILL.md のロードを保証する**: `/dispatch`（subagent 委譲）・
  `/fleet`（worker 起動）は、委譲先が下流 skill（`yolo` / `grill` / `tackle` / `uat`）の
  SKILL.md 本文を確実にロードする手順（Skill tool 起動 → 不可なら該当パスの Read）を
  委譲プロンプトに明記する。「従え」という指示語だけで代替しない。
- **委譲契約の対称性**: オーケストレータの検収基準・完了報告が要求する成果物条件
  （pr-body 固定見出し等）は、委譲プロンプト本文にも先貼りされていなければならない。
  「検収でだけ要求し、prompt では渡さない」項目を作らない。検収側は prose の指示に
  留めず、機械的照合（`gh pr view --json body` への見出しチェック等）を伴う。
- **subagent は model tier を明示する**: subagent / worker を起こす駅は、起動サイトで
  `CONTEXT.md` §model tier の tier（`haiku` / `sonnet` / `opus`）を明示する。省略は
  main-loop model の継承であり、委譲のコスト前提そのものが壊れる。収集と読解を段に
  分けられる駅は分けて、収集を `haiku` に落とす。tier を上げる例外は理由を添える。
- **engine 交換は労働層に閉じる**: `--codex`（`codex-lane.md`）で実行系を替えても、
  判断層（計画承認 / diff 検証 / BLOCKED 判定 / 仮解釈の採用 / report 作成）は
  呼び出し側に残る。lane の phase 境界は**駅の既存ゲートに一致**させ、
  委譲先が替わったことを理由にゲートを緩めない。engine を替えた run は、engine 名と
  「呼び出し側が引き取った労働」を報告に必ず出す。`/grill` が判断の前に別 engine から
  取る**反証も労働**であり、採否の決定は駅に残る。取れたか否かは同じく
  報告に出す。
- **PR は品質パス通過済み**: `/tackle` が作る PR は、diff 提示前に品質パス
  （本人の通読か、会話を引き継がない新しい agent によるレビュー。手順と skip 条件は
  tackle 自身が明文化）を通過している。`/yolo` / `/dispatch` / `/fleet` worker 経由でも、
  この品質パスは人承認ゲートの自動通過対象に含めず必ず実行する。
