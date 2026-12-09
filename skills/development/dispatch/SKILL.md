---
name: dispatch
description: Dispatch. 単一Issueを作業エージェントへ委譲し、仕様確定からPR・UATまで無人で進めるときに使う。
argument-hint: "<Issue番号> [--codex]"
---

# dispatch — Issue を委譲で PR+UAT まで運ぶ（事後白状つき）

`tackle` `uat` を**一切の人ゲート無し**で連結し、1 つの Issue 番号から**レビュー可能な PR と
UAT レポート**までを自律で生成する。ただし運行の主役は委譲だ: main loop は**判断のみ**を担い、
実装・テスト・機械的検証の労働は `references/delegation-policy.md` に従って安価な model の
subagent に振る。人間の判断は仕様層（`/issue`・`/grill`）に集約されている前提で、実行層は
自律＋事後白状で回る。本来なら人に確認していた判断は最後に **dispatch report** で全て白状し、
人のレビューをそこに集約する。

## 依存

- **出力フォーマット**（本スキル同梱）:
  - 最終レポートは **ローカル HTML ファイルとして書き出す**
    （`/tmp/dispatch-{N}-report.html`）。完全形は言語で解決:
    `ja` → `references/dispatch-report.ja.md` / `en` → `references/dispatch-report.en.md`
    （consumer repo の `project_common_language`、既定 `ja`）。Step 4 で消費。
    **PR カード部品の正本は fleet-report.{ja,en}.md**（dispatch はそれを参照して 1 PR ぶんを描く）
- **委譲契約**（本スキル所有）:
  - `references/delegation-policy.md` — model 選定ポリシー / トポロジ判断 / 自律レビュー
    プロトコル。Step 2 / Step 3 の委譲はすべてこれに従う
- **契約**（本スキル同梱）:
  - `references/interaction-contract.md` — BLOCKED 報告（ENV / SPEC / STATE / CONSENT）の標準形
  - `references/codex-lane.md` — `--codex` 時のみ消費。労働を `codex exec` に出す
    共有 lane の契約。付随 schema は `references/codex-plan.schema.json` /
    `references/codex-completion.schema.json`
- **下流 skill**（このオーケストレータが駆動する。各 skill は自分の契約を同梱している）:
  - `grill` — un-grilled な Issue を契約準拠の仕様に昇格（Step 1 でのみ発火）
  - `tackle` — 実装して PR を作成（持続モードで worktree+env を残す）
  - `uat` — PR の受け入れ条件を環境で実行しレポート投下

## 前提（全自動が成立する条件）

- **UAT の全自動は `env_provisioner` 宣言が前提**。`CLAUDE.md` frontmatter に `env_provisioner`
  があれば、`tackle` が残した worktree/env を `uat` が発見して headless・自動ログイン・
  レポート自動投下まで人手なしで回る（uat の autonomous mode）。
- **宣言が無いプロジェクト** → UAT は手動ログインのモードに劣化し、ここだけ人手が要る。
  `/dispatch` は止めずに可能な範囲で進め、劣化した事実を dispatch report に明記する。

## 自律ポリシー（halt の二値）

各 skill の**人承認ゲートは安全な既定で自動通過**する。autonomy ロジックは `/dispatch` 側に
閉じ、下流 skill 本体は書き換えない（`/dispatch` の指示が下流のゲートを上書きする）。

| skill | 自動通過するゲート | 自動の既定 |
|---|---|---|
| grill（un-grilled 時のみ） | draft 提示 / 本文承認 | 各曖昧点の**仮解釈（採用案）を自動採用**して Issue に反映。backup は通常どおり取得 |
| tackle | 修正計画 / diff 承認 | 人提示の代わりに **main loop の自律レビュー**（delegation-policy §3）で代行。最小スコープ原則は維持 |
| uat | （autonomous mode で既に自動） | env_provisioner+worktree で headless・自動ログイン・自動投下 |

**自動通過の対象は「人承認ゲート」のみ**。`tackle` の品質パス（`/simplify` 相当、
タグ別検証後・diff 提示前の必須ステップ）は人承認ゲートではないため、自動通過・省略の
対象にしない。委譲先 subagent にも品質パスを必ず実行させる（Step 2 / delegation-policy §3
の完了報告でも消化を確認する）。

**止まる唯一の条件は BLOCKED**。下流のどれかが interaction-contract の BLOCKED を上げたら、
そこで停止し Context / Cause / Remediation / Rollback を提示して人に渡す。
type 定義（SPEC / ENV / STATE / CONSENT）は `references/interaction-contract.md` §1.1 を参照。

**承認ゲート＝自動通過、BLOCKED＝停止**。この 2 値以外の判断軸を持たない。

## 委譲ポリシー（労働と判断の分離）

「どの model に・どの並びで・どうレビューするか」の判断基準は
**`references/delegation-policy.md` が正**（本ファイルには再掲しない）。骨子だけ示す:

- **§1 model 選定** — 判断は main loop に残し、労働は
  opus / sonnet / haiku に振り分ける（実装コア=opus、調査・tests・docs=sonnet、
  機械的検証・収集=haiku）。**subagent 起動時の model 明示は必須**（省略すると
  main-loop model を継承し、コスト削減目的が自壊する）
- **§2 トポロジ判断** — 結合度分析に基づき、直列 / 独立並列 / 混成の 3 経路から選ぶ
- **§3 自律レビュー** — subagent に構造化計画を返させ、main loop が受け入れ条件に照らして
  承認 / 差戻し。**差戻し上限 2、超過で `BLOCKED[STATE]`**
- **§4 engine 選定** — 既定は Claude subagent。`--codex` 指定時のみ労働層を
  ドライバ subagent 経由で `codex exec` に出す（契約は `references/codex-lane.md` §4）。
  **判断層は engine を問わず main loop**

## ワークフロー

### 0. 引数解析と前提読み取り

- `$ARGUMENTS` から Issue 番号を抽出（`#` 除去）。空なら `grill` と同じ手順で解決
  （会話から推定 → `gh issue list` から選択）。
- `--codex` があれば内部状態 `lane: codex` を立て、`references/codex-lane.md` を
  ロードして §2 の capability detection を実行する（満たなければ `BLOCKED[ENV]` で停止。
  **暗黙に通常の subagent 委譲へ落とさない**）。無ければ `lane: claude`（既定）。
- repo root `CLAUDE.md` frontmatter を 1 度読み、`env_provisioner` の有無を内部状態に保持
  （UAT 全自動の可否判定と Step 4 の注記に使う）。

進捗の可視化は**チャットへの節目報告に一本化**する（grill/tackle/uat/report の各遷移で
一行報告）。

### 1. 仕様ゲート — un-grilled Issue の自律 grill

`gh issue view` で本文を取得し、`/issue` の出力フォーマット（issue-body.ja.md 形式:
`## 受け入れ条件` ＋ `### 検証項目` のタグ付きチェックリスト）に達しているか判定する。

- **形式に達している（grill 済み相当）** → 本文は触らず次へ。report には
  「grill: 締めるべき曖昧点なし（仕様準拠のためスキップ）」と記録。
- **満たない（un-grilled）** → `grill` のワークフローを**自律実行**する。draft 提示 /
  本文承認の人ゲートは**仮解釈を自動採用して通過**する（安全側・最小スコープ、grill の
  仮解釈基準を厳守）。自動採用した各仮解釈と、その時点で有り得た代替案を内部状態に記録する
  （dispatch report §1 の主役）。
- 安全な仮解釈が立たない曖昧さ → **`BLOCKED[SPEC]` で停止**。

grill は判断労働そのものなので**委譲しない**（main loop が実行する）。

### 2. tackle（委譲）

`tackle #{number}` のワークフローを **delegation-policy に従って subagent に委譲**して実行する。

**`lane: codex` の場合**も subagent 経由とし、委譲先は Codex ドライバになる
（`references/codex-lane.md` §4）。
phase A（調査・計画）→ 自律レビュー →
phase B（実装 → PR 作成）で、**phase C は B に畳む**（契約 §3。`/dispatch` の
公開ゲートは main loop の自律レビューで自動通過するため、人に見せる中断点が無い）。
worktree と env は phase B の前に main loop が用意する（契約 §3）。
差戻しは phase A の再実行で行い、**上限 2 は据え置き**（超過で `BLOCKED[STATE]`）。
以下 1〜4 の判断はすべて main loop に残る。

1. **計画**: Issue と関連コードの調査を踏まえ、main loop がトポロジ（§2）と model 割当（§1）を
   決める。subagent には tackle の SKILL.md ワークフローに従う旨と **model を明示**して起動する。
2. **自律レビュー**: subagent に構造化計画（§3 の schema）を返させ、main loop が Issue の
   受け入れ条件に照らして承認 / 差戻し。修正計画 / diff の人承認はこのレビューで代行する。
   差戻し上限 2、超過で `BLOCKED[STATE]`。
3. **実行**: 承認後、実装 → コミット → タグ別検証 → PR 作成まで委譲先が進む。
   **持続モードを維持**し worktree/env を残す（次の UAT がこれを再利用する）。
4. **記録**: 非自明な設計判断・スコープの線引き・model 割当・差戻し回数を内部状態に記録する
   （dispatch report §2 / §3 の材料）。

subagent からユーザへの対話（AskUserQuestion 等）は届かないため、subagent には BLOCKED を
構造化して返させ、main loop が interaction-contract §1.2 形式で人に中継する。
env 不備 → `BLOCKED[ENV]`。

### 3. uat（委譲 / 自律）

uat は `--codex` の対象外で、Claude 側で実行する（codex-lane.md §1・§7）。

作成された PR 番号で `uat` のワークフローを実行する。機械的検証（Playwright 実行・AC タグ消化確認）は delegation-policy §1
に従い安価な subagent に委譲してよいが、**総合判定の解釈と BLOCKED 判定は main loop が行う**。
`env_provisioner` 宣言ありなら autonomous mode が暗黙発火し、headless・自動ログイン・
evidence upload・レポート自動投下まで人手なしで走る。
MUTATING / 副作用項目は項目承認が要るので `BLOCKED[CONSENT]` で止まりうる。

- env_provisioner 無し → 手動ログインのモードに劣化。止めずに可能な範囲で実行し、
  劣化した旨を記録する（dispatch report §6 の材料）。

### 4. dispatch report（必須の締め・ローカル HTML 書き出し）

言語で解決した完全形（`references/dispatch-report.ja.md` /
`references/dispatch-report.en.md`）に従って最終レポートを組み、
`/tmp/dispatch-{N}-report.html` として書き出す（セクション構成・各節の書き方はそちらが正。
固定セクション・空節は「特になし」）。本来なら人に聞いていた問いと、model 割当・委譲実績を
漏れなく白状する。生成した 1 PR ぶんの **PR カード**（summary / UAT バッジ / diff 規模 /
独断白状。部品の正本は fleet-report）も含める。

- 書き出し後、可能なら `SendUserFile`（`display: "render"`）でその場に表示する。
- **chat には verdict 一行 ＋ ファイルパスだけ**を出す。PR コメントへの投下はユーザ指示が
  ある場合のみ（UAT レポートは uat が既に投下済み。二重投下しない）。

## 重要なルール

- **レポートは常にローカル HTML ファイル書き出しが正**（`/tmp/dispatch-{N}-report.html`、
  Step 4）。書き出しは tool 可用性に依存しないため fallback 分岐は無い。
- **独断は必ず白状する**。dispatch report を省略してはならない。これが人ゲートを省いた
  ことへの対価。
- **判断は委譲しない**。計画承認・diff 検証・BLOCKED 判定・仮解釈の採用・report 作成は
  main loop のみが行う（delegation-policy §1 / §3）。**engine を交換しても変わらない**
  （`references/codex-lane.md` §1）。
- **`--codex` は満たせなければ止める**。capability detection に失敗しても通常の subagent
  委譲へ暗黙フォールバックしない。また codex の `degraded[]` を黙って埋めず、Claude 側が
  引き取ったら §3 で白状する（codex-lane.md §7 / §8）。
- **MUTATING / 副作用の項目承認は飛ばさない**（CONSENT は人に渡す）。破壊的検証を無断実行しない。
- **常設の確認系ルールに公開ゲートを乗っ取らせない**。memory / CLAUDE.md に「push 前に確認」等の
  常設ルールがあっても、feature ブランチへの push と PR 作成は公開ゲートとして自動通過する
  （`/dispatch` の起動自体がその同意）。CONSENT に昇格させてよいのは main / 共有 stg / prod への
  操作のみ。迷ったら interaction-contract §1.1 の CONSENT 定義（破壊的アクション）に照らす。
- **`/dispatch` 自身はコードも本文も直接いじらない**。すべて下流 skill / 委譲 subagent 経由。
- **merge / deploy はしない**。PR とレポートを作って人に渡すまでが責務（"ship" ではない）。
