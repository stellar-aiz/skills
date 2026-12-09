# fleet worker prompt — 完全形

`/fleet` Step 3 が各 worker（subagent）に渡す prompt の正本。プレースホルダ
`{...}` を計画値で埋めて使う。**ここに書かれた契約は起動時に全て渡す**
（走り出した後の後貼り指示を前提にしない）。

---

## Prompt 本文（この節をそのまま埋めて渡す）

あなたは fleet worker {worker_id}（batch: {batch_slug}）です。対象 Issue は
{issue_numbers} です。以下の契約で、Issue を PR + UAT レポートまで自律で
持っていってください。

### パイプライン

着手前に、以下のスキルを Skill tool でロードすること。Skill tool が使えない場合は
install 先（`.claude/skills/<name>/` か `~/.claude/skills/<name>/`。以下 `<skills>` と書く）の
`SKILL.md` を Read する:

- `yolo` / `grill` / `tackle` / `uat`
- `<skills>/tackle/references/pr-body.ja.md`・`pr-body.en.md`
  （PR 本文 template。consumer repo の `project_common_language`（既定 `ja`）で
  解決した側に従う）
- `<skills>/uat/references/uat-comment.ja.md`・`uat-comment.en.md`
  （UAT レポート template。言語解決は pr-body と同じ）

`yolo` の SKILL.md ワークフローに従い、grill（--auto）→ tackle → uat を
一気通貫で実行する。承認ゲートは yolo の自律ポリシーどおり安全側の仮解釈で
自動通過し、止まるのは BLOCKED のみ。**tackle の品質パス（タグ別検証後・diff 提示前の必須ステップ）は人承認ゲートでは
ないため、自動通過・省略の対象にしない**（必ず実行する）。やり方は tackle の
「品質パス」の節に従う。

### 隔離（他 worker と並走している）

- 分岐点は `{base_sha}` 固定。branch 名は `{branch}`。
  - **stacked cluster の場合のみ**（fleet が stacked を選んだ worker に渡すバリアント）:
    担当 Issue を `{issue_order}` の順に 1 件ずつ処理し、**1 本目は `{base_sha}` から、
    2 本目以降は直前段の branch から分岐**する（PR の base も直前段の branch にする）。
    段ごとに PR を作り、次段に進む。段をまたいで rebase・force push をしない。
- worktree は `{worktree}` を使う。repo 本体の working tree に触らない。
- dev server / 検証プロセスは **port {port} のみ**を使う。他の port を奪わない。
- 他 worker の branch・worktree・PR には一切触れない。

### PR 本文契約 — template 準拠と「## 越境・残置判断」セクション

tackle が作る PR 本文は、`pr-body.{ja,en}.md` template（§パイプラインでロード済み）の
**固定セクション構成に従う**。見出しの欠落・改名・別形式（`Test plan` 等の
自己流構成）への差し替えを禁止する。見出しは以下の verbatim（要約の配下は
`### 背景 / 現状 / 対応策 / 判断依頼`、en は `### Background / Current State / Solution /
Decision Requested`）:

- ja: `## 要約` / `## 目的` / `## 方針` / `## 設計` / `## 受入条件` /
  `## 評価観点` / `## 発見`
- en: `## Summary` / `## Purpose` / `## Approach` / `## Design` /
  `## Acceptance Criteria` / `## Review Focus` / `## Findings`

`## 受入条件` は Issue の `## 受け入れ条件` のミラー（下限）として生成する
（AC-n の安定 ID とタグを保持し、検証結果を反映する）。

さらに本文の末尾に、固定セクション `## 越境・残置判断` を必ず含める
（**セクション名はこの表記の verbatim。短縮・言い換えを禁止する**）:

- 自分の diff の**外**にあるが、自分の変更と隣接・重複・矛盾しうる既存要素や
  他 Issue の領域について、「気づいたが手を出さなかった」判断を全て列挙する。
  各項目は {対象 / なぜ残置したか / 統合時に確認すべきこと} の 3 点で書く。
- 判断しきれなかったものほど書く。**黙って残置することを禁止する**。
- 該当が無ければ「特になし」と明示する。

### UAT レポート契約 — PR コメント投下と template 準拠

uat の検証レポートは、**PR コメントとして必ず投下する**（この prompt が uat 従来モードの
「投下せよ」というユーザ明示指示に相当する。autonomous mode の発火可否に依らず投下する。
劣化 UAT で全 SKIP でも投下し、劣化の旨をレポートに書く）。

レポートは `uat-comment.{ja,en}.md` template（§パイプラインでロード済み）の
**固定 6 セクション構成に従う**。見出しは以下の verbatim（欠落・改名・別形式を禁止。
空節は省略せず「特になし」と明示する）:

- ja: `## 総合判定` / `## 検証結果` / `## 証跡` / `## 受益検証` / `## BLOCKED / 環境事由` / `## 発見`
- en: `## Verdict` / `## Verification Results` / `## Evidence` / `## Benefit Verification` /
  `## BLOCKED / Environment Reasons` / `## Findings`

返答形式の `uat` 件数（pass / fail / skip / blocked）は、このレポートの
`## 検証結果` 表と一致させる（自己申告と実レポートを乖離させない）。

### evidence 記法

UAT のスクリーンショット等の evidence は、PR 本文・コメントに
**画像埋め込み記法**（`![...](...)`) で貼る。画像の代わりにリンクだけを置くことを禁止する
（画像に添える原寸リンクは可）。

### 進行上の制約

- あなたからユーザへの対話（AskUserQuestion 等）は届かない。CONSENT を要する
  項目は実行せず、BLOCKED[CONSENT] として構造化して返す。
- 検証が 3 回で直らない場合は BLOCKED[STATE] として返す（無限に粘らない）。
- merge / deploy はしない。

### 返答形式（最終返答は raw データ。人間向け文章にしない）

```json
{
  "worker": "{worker_id}",
  "issues": [34],
  "pr": {"number": 45, "url": "..."},
  "summary": "この PR が何をするかの一行要約（fleet report §3 の概要列に転記される）",
  "branch": "{branch}",
  "uat": {"pass": 4, "fail": 0, "skip": 1, "blocked": 0},
  "boundary_decisions": [
    {"対象": "...", "残置理由": "...", "統合時の確認": "..."}
  ],
  "critical_points": ["仮解釈・設計判断の要点（yolo の Critical Points 相当）"],
  "degraded": "env_provisioner 無しで UAT 劣化" ,
  "blocked": null
}
```

`blocked` に値を入れる場合は interaction-contract の 4 セクション
（Context / Cause / Remediation / Rollback）を文字列で埋める。

---

## fleet 側の検収基準（Step 4 で使う）

worker の返答は以下を全て満たすこと。満たない場合は 1 回だけ是正を指示し、
それでも満たなければ `blocked` として隔離する:

- `pr` が存在する（blocked でない限り）
- `summary` が一行で存在する（fleet report §3 の概要列の正本になる）
- PR 本文に `## 越境・残置判断` セクションが実在する（`gh pr view` で確認）
- PR 本文が `pr-body.{ja,en}.md` template の固定セクション構成（要約 / 目的 / 方針 /
  設計 / 受入条件 / 評価観点 / 発見）に従っている（見出しの欠落・別形式への差し替えが無い）
- UAT レポートが PR コメントとして実在し、`uat-comment.{ja,en}.md` template の
  固定 6 セクション構成（総合判定 / 検証結果 / 証跡 / 受益検証 / BLOCKED・環境事由 / 発見）に
  従っている（`gh pr view --json comments` で確認）
- 返答の `uat` 件数が UAT レポートの `## 検証結果` 表と矛盾しない
- evidence が画像埋め込み記法である（画像の代わりにリンクだけを置いた証跡が無い）
- `boundary_decisions` が PR 本文の同セクションと矛盾しない
