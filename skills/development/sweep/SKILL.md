---
name: sweep
description: Sweep. 複数PRを統合検証し、順序制御してmergeするときに使う。物理的な後片付けはTidyへ渡す。
argument-hint: "[<manifest-path> | PR番号...]"
disable-model-invocation: true
---

# sweep — batch を統合検証してゲート付きで着地させる

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

並列に作られた PR 群は、1 本ずつは正しくても**合成すると壊れる**（git conflict に
ならない意味的な衝突、どの PR のスコープからも漏れた狭間）。本スキルは全 PR を
合成した統合ワークスペースを**実測**で検証し、発見を裁定し、マージ順を提案して
CONSENT ゲート付きで着地させ、最後に tidy のワークフローで残骸を回収する工程。

## 依存

- **契約**（いずれも本スキル同梱）:
  - `references/fleet-manifest-contract.md` — 実行節の読み方・着地節の書き方・
    status 遷移。Step 0 / 1 / 6 で消費
  - `references/interaction-contract.md` — CONSENT（main への merge は破壊的
    アクション）と BLOCKED 報告の標準形。PR / Issue を挙げるときの URL 付記（§3）は
    Step 4 / 5 / 8 の提示すべてに効く
  - `references/env-contract.md` — env_provisioner 宣言時、統合ワークスペースの
    provision / teardown に使う
- **下流 skill**: `tidy` — Step 7 でワークフローを内包実行する（掃除の所有者）

## 所有境界

- **掃除 skill ではない**。物理削除（branch / worktree / env / manifest）は tidy の
  不変条件に委ね、sweep 自身は削除コマンドを打たない。
- **コードを修正しない**。狭間の処置は follow-up Issue 起票または該当 PR への
  差し戻しであり、sweep が統合ワークスペース上で直して push することはしない。
- **予測でなく実測**。統合ワークスペースで確認していないことを「大丈夫」と
  報告しない。

## ワークフロー

### 0. 入力解決

`$ARGUMENTS` を解析する:

- **manifest path** → 読み込み、frontmatter `status` を確認（`running` が正常。
  `landing` は再開として続行、`closed` は完了済みとして停止・報告）。
  `status: landing` に更新する。
- **PR 番号列挙** → **ad-hoc モード**。manifest なしで PR 集合を直接受ける
  （人手や別経路で溜まった並行 PR にも使う）。着地節の書き先が無いので
  記録は Step 8 のレポートのみになる。
- **引数なし** → `.fleet/` の `status: running` な最新 manifest を採る
  （無ければ候補一覧を提示して停止）。

`--auto` は**存在しない**（Step 5 のマージ承認は CONSENT であり自動化しない）。

### 1. 材料収集

- manifest 実行節（ad-hoc モードでは `gh pr view` 群）から PR 集合・branch・
  base SHA・UAT 結果を得る。
- 各 PR 本文の `## 越境・残置判断` セクションを収集する（欠落 PR はその旨記録）。
- batch **外**の open PR で同領域に触るものを `gh pr list` で列挙する
  （統合対象にはしないが、Step 3 の狭間チェックの視野に入れる）。

### 2. 統合ワークスペース構築

```bash
git worktree add .worktrees/sweep-{batch_slug} {base_sha}
# 全 PR branch を順に merge（textual conflict が出た組を記録し裁定対象へ）
```

env_provisioner 宣言時は provision して検証環境を立てる（env-contract 準拠）。
conflict した組は「着地順で解消可能か / どちらかの差し戻しが要るか」を Step 4 の
裁定対象に積む。

### 3. 統合検証（実測）

統合ワークスペースに対して:

1. **機械検証** — build / typecheck / test（プロジェクトの標準コマンド）。
2. **統合サーフェスの実測** — 変更が UI/挙動に及ぶ場合は起動し、各 PR の変更
   箇所と**その合流点**を実際に見る（スクリーンショット / DOM / API 応答）。
3. **狭間掃引** — チェックリスト:
   - 同一情報の**二重表示・二重実装**（複数 PR が同じ概念を別々に足していないか）
   - 一方の PR の新設要素と、他方の PR が前提にした既存構造の**矛盾**
   - どの PR のスコープからも漏れた**取り残し**（ラベル・リンク・文言・設定が
     片側だけ更新されている）
   - Step 1 で収集した**越境・残置判断の各項目を実測で裁定**する
     （残置は妥当だったか。「統合時の確認」欄をここで消化する）

### 4. 裁定

発見（狭間・conflict・残置不当）を 1 件ずつ `AskUserQuestion` で裁定する:

- **A. このまま着地し follow-up Issue を起票**（`/issue` の出力フォーマット水準の
  本文で起票する。起票は公開アクションなので内容を提示してから）
- **B. 該当 PR に差し戻す**（当該 PR は今回の着地から外す）
- **C. 容認**（理由を記録。着地節に残す）

発見 0 件ならこのステップはスキップし「特になし」を記録する。

### 5. マージ計画と着地（CONSENT）

- マージ順を **A / B にグルーピングして**提案する（全 PR をどちらかに必ず入れる）:
  - **A. 順序不問** — 他 PR と依存が無く、統合検証で問題が出なかった PR。順不同で落とせる。
  - **B. 順序必須** — 依存する PR がある / Step 2 で conflict を観測した組 / 先に落とすと
    他 PR の前提を壊す PR。**この順で 1 本ずつ**とし、各段に理由（依存元・依存先）と
    **マージ操作の副作用**（stacked の retarget 挙動、conflict の解消順など観測事実）を添える。
- A / B の各 PR は URL つきで挙げる（interaction-contract §3）。ユーザはここで PR を
  開いて確かめてから承認する。
- `AskUserQuestion` で: **A. 提案順に全件着地** / **B. 1 件ずつ確認** / **C. 中止**。
  B を選ばれたら、1 本ごとの question に対象 PR の URL を書く。
  A でも実行は 1 件ずつ `gh pr merge` し、失敗した時点で停止して報告する。
- 各 merge の SHA を記録する。全件着地後、default branch で最終 smoke
  （build 相当）を 1 回流す。

### 6. manifest close

着地節を契約 §3 の形式で書く（統合検証 / 狭間と処置 / マージ順と SHA / 未着地）。
全 PR が着地・処置済みなら frontmatter `status: closed`。未着地が残るなら
`landing` のまま「未着地」に明記する。ad-hoc モードではこのステップをスキップ。

### 7. tidy 内包

`tidy` の SKILL.md ワークフローを**そのまま実行する**（承認ゲートを含めて省略
しない）。tidy 自身の不変条件（マージ済みブランチのみ・dirty worktree 保留・
default 不可侵・現用 worktree 不可侵）が、batch 外の並行作業を守る。
Step 2 の統合ワークスペース（と env）は tidy 実行前に自分で除去してよい
（自分が作った一時物の後始末は例外として sweep が行う）。

### 8. sweep report

固定セクションで出力する（空節は「特になし」）:

```
# sweep report — batch {batch_slug}

verdict: {m} PR 中 {x} 着地 ／ 狭間 {y} 件（処置済 {z}）／ 未着地 {w}

## 統合検証
- build/test: {結果} ／ 実測: {確認したサーフェスの要約}

## 狭間と処置
- {発見} → {A 起票 [#N]({issue_url}) / B 差し戻し [PR#M]({pr_url}) / C 容認（理由）}

## マージ実績
- A（順序不問）: [PR #45]({pr_url}) → {SHA}
- B（順序必須）: [PR #46]({pr_url}) → {SHA} → [PR #47]({pr_url}) → {SHA}（提案順どおり / 変更あり）

## 未着地
- {[PR#]({pr_url}) と理由}

## tidy 結果
- {tidy レポートの要約 1-3 行}

## manifest
- {path}（status: {closed|landing}）
```

## 重要なルール

- **越境・残置判断は全件消化する**。収集した項目に裁定漏れがある状態で
  着地に進まない。
- batch 外の open PR を勝手に統合対象へ加えない（視野に入れて狭間を見るだけ）。
- manifest の選定節・実行節を書き換えない（自駅の節は着地節のみ）。
- ad-hoc モードでも検証水準を落とさない（manifest の有無は記録先の違いだけ）。
- BLOCKED 停止時の報告は interaction-contract §1.2 に従う。
