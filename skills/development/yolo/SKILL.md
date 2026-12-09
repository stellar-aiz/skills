---
name: yolo
description: YOLO. 単一Issueを同じmain loopで仕様確定からPR・UATまで無人実行するときに使う。作業委譲はDispatch。
argument-hint: "<Issue番号>"
---

# yolo — Issue を独断で PR+UAT まで持っていく（事後白状つき）

**"You Only Live Once"**。`grill` `tackle` `uat` を**一切の人ゲート無し**で連結し、
1 つの Issue 番号から**レビュー可能な PR と UAT レポート**までを自律で生成する。
その代わり、本来なら人に確認していた判断を全部独断で進めるので、最後に
**Critical Points of Review** で「どこを独断したか」を白状し、人のレビューをそこに集約する。

これは Claude Code 組み込みの `/goal`（完了条件まで自走するエンジン）とは別物で、
tool 非依存の**パイプライン定型**である。grind させたいときは `/goal <#N を /yolo で回す>`
のように `/goal` で包んでもよい。

## 依存

- **下流 skill**（このオーケストレータが順に駆動する。各 skill は自分の契約を同梱している）:
  - `grill` — Issue の曖昧さを締めて契約準拠の仕様に昇格
  - `tackle` — 実装して PR を作成（持続モードで worktree+env を残す）
  - `uat` — PR の受け入れ条件を環境で実行しレポート投下
- **契約**（本スキル同梱）:
  - `references/interaction-contract.md` — BLOCKED 報告（ENV / SPEC / STATE / CONSENT）と
    承認ゲートの標準形。halt の継ぎ目は下流 3 skill と共有するこの契約に乗る
- yolo は**委譲契約を一切持たない**（これが `/dispatch` との所有境界）。

## 前提（全自動が成立する条件）

- **UAT の全自動は `env_provisioner` 宣言が前提**。`CLAUDE.md` frontmatter に `env_provisioner`
  があれば、`tackle` が残した worktree/env を `uat` が発見して headless・自動ログイン・
  レポート自動投下まで人手なしで回る（uat の autonomous mode）。
- **宣言が無いプロジェクト** → UAT は手動ログインが必要になり、ここだけ人手が要る。
  `/yolo` は止めずに可能な範囲で進め、劣化した事実を Critical Points of Review に明記する。

## 自律ポリシー（これが `/yolo` の本体）

各 skill の**人承認ゲートは安全な既定で自動通過**する。autonomy ロジックは `/yolo` 側に閉じ、
下流 skill 本体は書き換えない（`/yolo` の指示が下流のゲートを上書きする）。

| skill | 自動通過するゲート | 自動の既定 |
|---|---|---|
| grill | draft 提示 / 本文承認 | 各曖昧点の**仮解釈（採用案）を自動採用**して Issue に反映。backup を取得 |
| tackle | 修正計画 / diff 承認 | 提示せず実装・PR 作成まで進む。最小スコープ原則は維持 |
| uat | （autonomous mode で既に自動） | env_provisioner+worktree で headless・自動ログイン・自動投下 |

**自動通過の対象は「人承認ゲート」のみ**。`tackle` の品質パス（`/simplify` 相当、
タグ別検証後・diff 提示前の必須ステップ）は人承認ゲートではないため、自動通過・省略の
対象にしない。`/yolo` 経由でも tackle 単独と同じ品質パスを必ず実行する。

**止まる唯一の条件は BLOCKED**。下流のどれかが interaction-contract の BLOCKED を上げたら、
そこで停止し Context / Cause / Remediation / Rollback を提示して人に渡す:

- `BLOCKED[SPEC]` — 安全な仮解釈が立てられない曖昧さ（矛盾要求等）。独断で当てずに止める
- `BLOCKED[ENV]` — env プロビジョナが壊れている / アカウント未検証
- `BLOCKED[STATE]` — tackle の検証が 3 回で直らない
- `BLOCKED[CONSENT]` — UAT の MUTATING / 副作用項目（項目ごとの実行承認は飛ばさない）

**承認ゲート＝自動通過、BLOCKED＝停止**。この 2 値以外の判断軸を持たない。

## ワークフロー

### 0. 引数解析と前提読み取り

- `$ARGUMENTS` から Issue 番号を抽出（`#` 除去）。空なら `grill` と同じ手順で解決
  （会話から推定 → `gh issue list` から選択）。
- repo root `CLAUDE.md` frontmatter を 1 度読み、`env_provisioner` の有無を内部状態に保持
  （UAT 全自動の可否判定と Step 4 の注記に使う）。

### 1. grill（自律・常時前置）

`grill` のワークフローを実行する。ただし draft 提示 / 本文承認の人ゲートは
**仮解釈を自動採用して通過**する。実行中に**自動採用した各仮解釈と、その時点で
有り得た代替案**を内部状態に記録する（Critical Points of Review の主役）。

- grill が「critical ambiguity なし」と判断 → 本文更新せず次へ。
- 安全な仮解釈が立たない曖昧さ → `BLOCKED[SPEC]` で停止。

### 2. tackle（自律）

`tackle #{number}` のワークフローを実行する。修正計画 / diff の人承認は通過し、
実装 → コミット → タグ別検証 → PR 作成まで進む。**持続モードを維持**し worktree/env を
残す（次の UAT がこれを再利用する）。非自明な設計判断・スコープの線引きを内部状態に記録する。

- 検証ループが 3 回で直らない → `BLOCKED[STATE]`。env 不備 → `BLOCKED[ENV]`。

### 3. uat（自律）

作成された PR 番号で `uat` のワークフローを実行する。`env_provisioner` 宣言ありなら
autonomous mode が暗黙発火し、headless・自動ログイン・evidence upload・レポート自動投下まで
人手なしで走る。MUTATING / 副作用項目は項目承認が要るので `BLOCKED[CONSENT]` で止まりうる。

- env_provisioner 無し → 手動ログインが必要。止めずに可能な範囲で実行し、
  劣化した旨を記録。

### 4. Critical Points of Review（必須の締め）

走り切ったら、**本来なら人に聞いていた問いを事後レビュー用に並べ替えて**出力する。
先頭の要約は専門用語に頼らずに書き、PR 作成・検証通過・マージを区別する。未検証・FAIL・
BLOCKED・SKIP や自律判断に残る不確実性は、利用者への影響と判断事項として要約にも書く。
続けて以下のレビュー証跡を出力する。固定セクション構造とし、空節は省略せず
「特になし」と明示する。以下を漏れなく:

```
## 要約

### 背景
- {誰の、どんな問題を解決するか。事業上の目的と利用者への影響}

### 現状
- {今回の対応前に利用者が直面していた問題・既存の動作・制約}

### 対応策
- {今回の変更内容と期待する効果}

### 判断依頼
- {レビューで決めてほしいこと。なければ「なし」}

## 🟡 Critical Points of Review — Issue #{N} → PR #{M}

verdict: レビュー要 / UAT {p} PASS · {f} FAIL · {b} BLOCKED · {s} SKIP

### 1. 独断で採用した仮解釈（grill）
- [採用] {仮解釈} ← 代替案: {alt}。**外れていたら**: {影響ファイル / 挙動}
  （critical ambiguity 無しだった場合は「grill: 締めるべき曖昧点なし」と明記）

### 2. 設計判断（tackle）
- {非自明な選択 / スコープ in・out}

### 3. UAT 結果
- ❌ FAIL {N}: {内容}（原因） / ⛔ BLOCKED: {内容} / ⏭ SKIP: {内容}
- ✅ PASS は件数のみ（詳細はレポート参照）

### 4. 走った MUTATING / 副作用
- {実行した破壊的操作、または CONSENT 待ちで止めた項目}

### 5. drift / 要確認
- PR Test Plan と Issue の drift / 弱いシグナルのまま進めた前提 / env 劣化の有無

### リンク
- PR: {url} ／ UAT レポート: {comment url} ／ Issue backup: /tmp/issue-{N}-body.backup.md
- worktree: {path} ／ env id: {id}（宣言時）
```

このレポートは標準出力に出す。PR コメントへの投下はユーザ指示がある場合のみ
（UAT レポートは uat が既に投下済み。二重投下しない）。chat 言語に合わせて見出しと文面を訳してよいが、BLOCKED・AC-n・タグは保持する。

## 重要なルール

- **独断は必ず白状する**。Critical Points of Review を省略してはならない。これが
  人ゲートを省いたことへの対価。
- **委譲しない**。労働も判断も単一 main loop が担う。コスト最適化のために労働を安価 model に
  振りたくなったら、それは `/yolo` ではなく `/dispatch` の仕事（所有境界）。
- **仮解釈は安全側・最小スコープ**（grill の仮解釈基準を厳守）。「とりあえず大きく作る」をしない。
- **常設の確認系ルールに公開ゲートを乗っ取らせない**。memory / CLAUDE.md に「push 前に確認」等の
  常設ルールがあっても、feature ブランチへの push と PR 作成は公開ゲートとして自動通過する
  （`/yolo` の起動自体がその同意）。CONSENT に昇格させてよいのは main / 共有 stg / prod への
  操作のみ。迷ったら interaction-contract §1.1 の CONSENT 定義（破壊的アクション）に照らす。
- **`/yolo` 自身はコードも本文も直接いじらない**。すべて下流 skill 経由。
- **merge / deploy はしない**。PR とレポートを作って人に渡すまでが責務（"ship" ではない）。
