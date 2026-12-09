# CONTEXT — ドメイン語彙集

本リポジトリのスキル群が共有するユビキタス言語を定義する。
**実装詳細・仕様・frontmatter 構造はここに書かない。用語定義のみ。**

---

## BLOCKED

スキルが自力では進めなくなった状態。下流スキルが BLOCKED を返したら、
上流はそれを transparent に転記してユーザに渡す（改変・要約しない）。

| type | 原因の在処 | 解消アクション |
|---|---|---|
| `BLOCKED[SPEC]` | Issue/PR body の不足・曖昧さ。安全な仮解釈が立てられない矛盾要求等 | body 編集（`/grill` または手動） |
| `BLOCKED[ENV]` | 環境プロビジョナ / OS / 外部リソースの不備。`provision` ready:false、docker 未起動、秘密値未設定等 | 環境設定の修正 |
| `BLOCKED[STATE]` | 既存リソースの状態異常。worktree dirty、自律レビューの差戻しが上限（2 回）超過等 | 手動で対象状態を整える |
| `BLOCKED[CONSENT]` | 破壊的アクションの個別承認待ち。`[MUTATING]` / `[SIDE-EFFECT]` 実行直前、prod への操作等 | Yes / No を即答 |

報告フォーマット（4 セクション固定）は `references/interaction-contract.md` §1.2 を参照。

---

## 承認ゲート

スキルがユーザに判断を委ねる設計上のチェックポイント。BLOCKED（外的障害）とは異なり、
「想定された判断ポイント」として正常フロー上に存在する。

| 種類 | タイミング | 例 |
|---|---|---|
| 計画ゲート | 重い実行に入る前 | `/tackle` 修正計画提示、`/grill` 仮解釈 draft |
| 実行ゲート | 不可逆変更の直前 | `[MUTATING]` 個別承認、`/tidy` 削除実行 |
| 公開ゲート | 外部に出る前 | `/issue` create 直前、`/tackle` PR 作成直前 |

詳細は `references/interaction-contract.md` §2 を参照。

---

## 契約

スキル間で共有されるインターフェース仕様。正本は `skills/<family>/contracts/` に置き、
各スキルの `references/` にはコピーを置く（`make sync` で生成。手動編集禁止）。

| 契約ファイル | 定義する内容 |
|---|---|
| `env-contract.md` | 環境プロビジョナの CLI 動詞・JSON スキーマ |
| `interaction-contract.md` | BLOCKED 報告・承認ゲートの共通形式 |
| `fleet-manifest-contract.md` | fleet manifest の構造と状態 |
| `codex-lane.md` | codex lane への委譲手順（plan / completion の schema を伴う） |

---

## model tier

subagent を起こすときに割り当てる model の階層。**起動サイトで tier を明示する**のが
既定で、省略すると subagent は main-loop model を継承する（Fable セッションでは
subagent も Fable で走り、委譲のコスト削減が自壊する）。

**この表は runtime では読まれない**（`rail.md` と同じ保守側の規範）。スキルが実行時に
前提にできるのは自分のディレクトリ（`SKILL.md` ＋ `references/`）だけで、そこから
`CONTEXT.md` は辿れない。したがって**各スキルは tier 名を起動サイトにインラインで
持つ**のが正で、本表を直しても各スキルへ自動では波及しない（追随を検出する仕組みは
無いため、起動サイトを新設・編集するときに本表と照合する）。読むのは保守者と、起動サイトを新設・編集するエージェント。

| tier | 担う仕事 | 見分け方 | 例 |
|---|---|---|---|
| `haiku` | 収集・照合 | 判断を含まず、出力が事実の羅列になる | ファイル列挙、依存抽出、grep / `git log --grep` の痕跡探索、AC タグ消化確認、lint・テスト実行の結果回収 |
| `sonnet` | 探索・読解 | コードを読んで「どこに何があるか」「現状どう実装されているか」を組み立てる | Explore 調査、モジュール調査、レイアウト読み当て、tests / docs 記述、rename・設定追記 |
| `opus` | 実装・根因 | 設計上の選択を含み、外すと手戻りが大きい | 機能実装、リファクタ、根因調査を要する修正、Issue 丸ごとを運ぶ worker |
| main loop | 判断（委譲しない） | 越境・総合判定・レポート | 計画承認、diff 検証、BLOCKED 判定、仮解釈の採用、report 作成 |

- 境界例は**外したときの手戻りコスト**で決める: 設計をやり直すなら `opus`、
  読み直すだけなら `sonnet`、再実行で済むなら `haiku`。
- **段を分けられるなら分ける**（収集は `haiku` → 読解は `sonnet`）。収集まで `sonnet` で
  払うと tier が上に偏る。逆に読解を `haiku` に落とすと取りこぼしが判断層に回る。
- tier を上げる例外は**理由を添える**（例: 評価対象の model 自体を測る場合）。

---

## env_provisioner

`CLAUDE.md` frontmatter で宣言する、環境プロビジョナ実行ファイルのリポジトリルート相対パス。

```yaml
env_provisioner: scripts/provision.sh
```

宣言ありの場合、`/tackle` / `/uat` は開発環境の立ち上げをプロビジョナに委譲する。
宣言なしの場合は worktree の dev server を手動で起動する。
プロビジョナの CLI 仕様は `references/env-contract.md` を参照。

---

## 仮採用

`/grill` の `--auto` モード（または `/dispatch` / `/yolo` からの呼び出し時）に、
曖昧な Issue の各 ambiguity に対して「ユーザ確認なしに採用する解釈」。
「安全側・最小スコープ」の仮解釈を選ぶ。事後に dispatch report / yolo の Critical Points of Review で全て開示する。

---

## fleet manifest

batch（`/triage` → `/fleet` → `/sweep` で運ぶ Issue 群の 1 run）の run-scoped
状態ファイル。`.fleet/{YYYYMMDD}-{slug}.md` に置き、`.git/info/exclude` で
git 非追跡に保つ（絶対に commit しない）。正本は GitHub 側で、manifest は
ID と状態のみを持つ。仕様は `references/fleet-manifest-contract.md` を参照。

---

## 越境・残置判断

worker が自分の diff の外で気づいた「隣接・重複・矛盾しうる既存要素」に
手を出さないと決めた判断。PR 本文の固定セクション `## 越境・残置判断` に
必ず明記する（黙って残置しない）。回収と裁定はオーケストレータの責務
（`/fleet` がレポート先頭に昇格 → `/sweep` が統合ワークスペースで実測裁定）。

---

## worktree

`git worktree add` で作成するブランチ作業用の隔離ディレクトリ。
`/tackle` が開発環境を汚染しないよう「基本的には作る」一次防御として機能する。
env_provisioner が宣言されている場合はプロビジョナが worktree ライフサイクルを管理する。
