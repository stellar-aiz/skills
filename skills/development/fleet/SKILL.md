---
name: fleet
description: Fleet. 複数Issueを並列にPR化するときに使う。統合検証とmergeはSweepへ渡す。
argument-hint: "[<manifest-path> | Issue番号...] [--auto]"
---

# fleet — Issue 群を並列 worker で一斉に PR 化する

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

batch（fleet manifest が定義する Issue 群）を worker に分解し、**Issue 丸ごと**を
単位として並列に委譲する portfolio オーケストレータ。各 worker は `yolo` の
パイプライン（grill --auto → tackle → uat）を自分の worktree で一気通貫に走らせ、
fleet 本体は分解・model 割当・監視・回収・**越境判断の昇格**だけを担う。

## 依存

- **委譲契約**（本スキル所有）:
  - `references/fleet-worker-prompt.md` — worker prompt の完全形（yolo 準拠指示・
    越境セクション義務・evidence 記法・構造化返答）。Step 3 で消費
- **出力フォーマット**（本スキル所有）:
  - 集約レポートは **ローカル HTML ファイルとして書き出す**（`.fleet/` 配下）。完全形は
    言語で解決: `ja` → `references/fleet-report.ja.md` /
    `en` → `references/fleet-report.en.md`（consumer repo の `project_common_language`、
    既定 `ja`）。Step 5 で消費。
    **PR カード（変更グループカード）部品の正本**もここが持ち、`/dispatch` が参照する
- **契約**（いずれも本スキル同梱）:
  - `references/fleet-manifest-contract.md` — manifest の固定セクション・駅所有・
    正本境界。Step 0 / 1 / 4 で消費
  - `references/interaction-contract.md` — BLOCKED 報告の標準形（worker からの
    transparent 転記に使う）と、chat で PR / Issue を挙げるときの URL 付記（§3）
- **下流 skill**: `yolo` — worker engine（worker はこの SKILL.md ワークフローに従う）

## 所有境界

- **委譲の単位は「Issue 丸ごと」**（portfolio 軸）。Issue 内のフェーズ単位委譲は
  `/dispatch` の軸であり、fleet はやらない。
- **worker engine は yolo 固定**。worker は既に subagent（委譲深度 1）であり、
  さらに委譲を要する engine はネスト委譲になるため採らない。コスト最適化は
  engine の交換ではなく **worker への model 割当**で行う。
- **merge しない・統合検証しない**。PR 群と越境判断を揃えて渡すまでが責務。

## 前提（全自動が成立する条件）

`yolo` と同一。`env_provisioner` 宣言があれば worker の UAT まで人手なしで回り、
無ければ UAT は劣化する（worker がその旨を返し、fleet report に集約する）。

## 自律ポリシー

- worker 内部は yolo の自律ポリシー（承認ゲート自動通過 / BLOCKED のみ停止）が
  そのまま適用される。
- fleet 自身のゲートは **Step 2 の起動ゲート 1 つ**（`--auto` で省略可）。
- **worker の BLOCKED は batch を止めない**。当該 worker のみ隔離（blocked 記録）し、
  他 worker は続行する。interaction-contract §1.2 形式で transparent に報告へ載せる。

## ワークフロー

### 0. 入力解決と manifest 確保

`$ARGUMENTS` を解析する:

- **manifest path**（`.fleet/` 配下の `.md`）→ 読み込み、`status: selecting` を確認
  （`running` 以降なら二重起動として停止し報告）。
- **Issue 番号列挙** → `triage` のワークフローを `--auto`・番号指定で実行し、
  manifest を自前生成する（triage-lite。候補は当該番号のみで、open 全件は走査しない）。
- **引数なし** → 同じく triage-lite を open 全件で実行する。
- `--auto` → Step 2 の起動ゲートを省略。

いずれの経路でも `.git/info/exclude` の自己登録（契約 §1）を確認する。

### 1. 計画

manifest 選定節の各 Issue について本文を読み、以下を確定する:

1. **cluster 確定** — 選定節の cluster ヒントを検証し、同じ画面・同じコンポーネント
   に触る Issue は**同一 worker にまとめる**（並列衝突の一次予防はここ。予測での
   除外はしない — 統合の実測は着地駅に任せる）。
2. **model 割当** — 機械的・小 diff → sonnet / 新設・根因調査・判断が重い → opus。
   迷ったら sonnet。割当理由を選定節の理由列に追記する。worker は Issue を丸ごと
   運ぶので `haiku` は割り当てない（worker 内部の収集段を haiku に落とすのは
   下流駅の責務）。
3. **base 確定** — `git fetch` 後の `origin/<default>` の SHA を frontmatter `base` に
   記録する。**cluster 間は同一 base から分岐する**（cluster 内は次項の stacked を
   選んだ場合のみ例外）。
4. **stacked 判定（opt-in）** — cluster 内の Issue に直列依存（後段が前段の成果の上に
   積まれる）があるなら、その cluster を **stacked 候補**とする。stacked では同一 worker が
   1 段ずつ PR を作り、**2 本目以降は直前段の branch を base に分岐**する。
   - **単位は cluster 内 = worker 内**。worker をまたぐ stack は組まない（隔離と
     fan-out が壊れるため）。
   - 採否は Step 2 の起動ゲートで確定する。**`--auto` 時は flat が既定**。
   - stacked にした cluster は、各 PR の base branch を manifest 実行節の `stack` 欄に
     記録する（契約 §3）。
5. **port / worktree 割当** — worker ごとに連番 port（使用中を回避）と
   `.worktrees/fleet-{batch-slug}-w{n}` を割り当てる。
6. worker prompt を `references/fleet-worker-prompt.md` の完全形から組む
   （stacked cluster には §隔離の stacked バリアントを使う）。

### 2. 起動ゲート

worker 表（worker / Issues / model / port / branch 案 / stacked 有無）を提示し、
`AskUserQuestion` で:

- **A. 起動**
- **B. 調整**（cluster / model / 対象 / stacked 採否を選び直して再提示）
- **C. 中止**

stacked 候補がある場合は、表に加えて**中段手戻りコスト**を明示する:
「stacked は中段の PR を直すと**子孫全ての rebase** が要る。依存が実在する cluster
にだけ使う」。この警告を出さずに stacked へ進まない。

`--auto` 時は表を出力するだけで A 相当として進む（**stacked は選ばず flat**）。

### 3. fan-out

全 worker を**単一メッセージで並列起動**する（subagent、model 明示必須）。
起動と同時に manifest の実行節へ全 worker を `running` で記入し、
frontmatter `status: running` に更新する。

### 4. 監視と回収

worker の完了通知ごとに、構造化返答（fleet-worker-prompt.md §返答形式）を検証し
manifest 実行節を更新する（PR# / UAT 件数 / 越境フラグ / `done` or `blocked`）。

- **PR 本文照合は機械的に行う**（構造化返答の検証だけで `done` にしない）。worker ごとに
  `gh pr view` の本文を pr-body template の固定見出しと `## 越境・残置判断`（verbatim）に
  照合する。例（ja。en repo は en 見出しで同様）:

  ```bash
  gh pr view {PR#} --json body -q .body | grep -c -E \
    '^## (要約|目的|方針|設計|受入条件|評価観点|発見|越境・残置判断)$'   # 8 で PASS
  ```

- **UAT レポート照合も機械的に行う**。UAT レポートが PR コメントとして実在し、
  uat-comment template の固定 6 見出しに従うことを照合する。例（ja。en repo は
  en 見出しで同様）:

  ```bash
  gh pr view {PR#} --json comments -q '.comments[].body' | grep -c -E \
    '^## (総合判定|検証結果|証跡|受益検証|BLOCKED / 環境事由|発見)$'   # 6 で PASS
  ```

  あわせて、返答の `uat` 件数（pass / fail / skip / blocked）がレポートの
  `## 検証結果` 表と矛盾しないことを確認する。
- 返答が契約に満たない（PR 未作成・本文照合の不一致・越境セクション欠落・
  UAT レポート欠落等）場合は
  当該 worker に 1 回だけ是正を指示し、それでも満たなければ `blocked` として隔離する。
- BLOCKED worker の内容は改変せず記録する（transparent 転記）。

### 5. 集約（fleet report をローカル HTML に書き出す）

全 worker の終了後、言語で解決した完全形（`references/fleet-report.ja.md` /
`references/fleet-report.en.md`）に従ってレポートを組み、
`.fleet/{YYYYMMDD}-{slug}.fleet.html` として書き出す。中核は**越境・残置判断の昇格**: 各
worker が PR 本文に残した越境判断を全 worker 分 pairwise で突き合わせ、表の備考ではなく
**レポート先頭の「要判断」に昇格**させる。加えて、各 PR を **PR カード（変更グループカード）**
として描く: worker 返答の `summary` / `critical_points`・UAT バッジ・diff 規模（`gh pr view
--json additions,deletions,changedFiles`）・`boundary_decisions`・evidence への導線（画像は
ホットリンクせず PR へのリンクで代替）。cluster → worker の対応は worker 表の cluster 列で示す。

- 書き出し後、可能なら `SendUserFile`（`display: "render"`）でその場に表示する。
- **chat には verdict 一行 ＋ ファイルパス ＋ 次の一手 `/sweep {manifest path}` だけ**を出す。
  worker の途中報告や要判断で個別の PR / Issue を挙げるときは URL を添える
  （interaction-contract §3）。

manifest は `status: running` のまま残す（`landing` に進めるのは着地駅）。

## 重要なルール

- **レポートは常にローカル HTML ファイル書き出しが正**（`.fleet/` 配下、Step 5）。書き出し
  は tool 可用性に依存しないため fallback 分岐は無い。
- **merge / deploy はしない**。統合検証もしない（越境判断の**収集と昇格**まで。
  実測の裁定は着地駅）。
- **worker 起動時の model 明示は必須**。省略すると main-loop model を継承し、
  割当の意味が自壊する。
- **stacked は cluster 内 = worker 内に閉じる opt-in**。worker をまたいで
  stack を組まない。`--auto` は flat 既定で、stacked へ進む前に必ず中段手戻りコストを
  提示する。
- **worker prompt に契約を先貼りする**。pr-body 固定見出し・uat-comment 固定見出し・
  evidence 記法・越境セクション・返答形式を起動時に全て渡す。検収基準でだけ要求し
  prompt で渡さない項目を作らない。走り出した後の後貼り指示（完了済み PR の遡及修正）を
  前提にしない。
- **Step 4 の PR 本文・UAT レポート照合を省略しない**。構造化返答（`boundary_decisions`・
  `uat` 件数・CI 結果）の検証は照合の代替にならない。照合は `gh pr view --json body` /
  `--json comments` への機械的チェックで行い、LLM の注意力に依存させない。
- **1 worker の BLOCKED で batch を止めない**（隔離して続行、報告で surface）。
- **manifest は ID と状態のみ**（契約 §2）。worker の判断本文は PR 側が正本。
- **fleet 自身はコードも Issue/PR 本文も直接いじらない**。すべて worker 経由。
- 独断（clustering・model 割当・仮解釈の集約）は fleet report で必ず白状する。
