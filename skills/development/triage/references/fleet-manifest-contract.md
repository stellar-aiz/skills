# Fleet Manifest 契約 — batch ライフサイクルの run-scoped 状態ファイル

`/triage`（選定）→ `/fleet`（実行）→ `/sweep`（着地）の 3 駅が、同一 batch を
セッションを跨いで参照するための状態ファイル仕様。**正本は GitHub**（Issue / PR /
コメント）であり、manifest はライフサイクル内でのみ参照される **ID と状態のポインタ集**。
tracker には持ち込まない orchestration の足場を、公開 repo に漏らさず置くのが存在理由。

## 1. 置き場所と git 保護

- path: `<repo root>/.fleet/{YYYYMMDD}-{slug}.md`。slug は batch の内容を表す
  英小文字ケバブ（例: `20260713-sns-batch`）。**日付のみのファイル名は禁止**
  （同日複数 run で衝突する）。
- 生成者（`/triage` または `/fleet` phase 0）は、書き込み前に `.git/info/exclude` に
  `.fleet/` 行が無ければ追記する（冪等）。`.gitignore` は編集しない
  （commit が必要になり、それ自体が公開 repo への漏洩経路になる）。
- manifest は**絶対に commit しない**。local state の公開 repo 混入は事故として扱う。

## 2. 正本境界（anti-shadow-copy）

manifest と GitHub の二重管理 drift を防ぐため、持てる情報を型で制限する:

- **持ってよい**: 番号（Issue# / PR#）、SHA、branch 名、path、port、env id、
  状態語、判定語（PASS/FAIL 等の件数）、フラグ、一行理由。
- **持ってはならない**: Issue / PR 本文の複写、意思決定の本文、レポート本文。
  それらの正本は GitHub 側 — grill の決定は Issue 本文、越境・残置判断は PR 本文、
  UAT レポートは PR コメント。
- 読者が本文を要するときは、manifest の番号を使って `gh` から取得する。

## 3. スキーマ（固定セクション）

frontmatter + 3 節。**各駅は自分の節だけを書き、他駅の節を書き換えない**。
空節は省略せず「特になし」と明示する。

```markdown
---
batch: 20260713-sns-batch
status: selecting        # selecting | running | landing | closed
base: <SHA>              # 全 worker の分岐点（/fleet が確定・記入）
created: 2026-07-13
filters: "label:bug,author:yyyy"      # /triage 起動時の filter（無ければ省略）
---

## 選定

| Issue | cluster | model案 | 判定 | 理由 |
|---|---|---|---|---|
| #34 | - | sonnet | 採用 | 1 行変更規模 |
| #38 | nav | sonnet | 採用 | セクション追加・仕様は締まっている |
| #39 | nav | opus | 採用 | 根因調査を要する |
| #52 | - | - | 除外 | 規模過大（epic 相当） |

## 実行

| worker | Issues | model | branch | PR | stack | port | worktree | UAT | 越境 | 状態 |
|---|---|---|---|---|---|---|---|---|---|---|
| w1 | #34 | sonnet | feat/34-x | #45 | - | 3011 | .worktrees/fleet-w1-x | PASS 4 | なし | done |
| w2 | #38 | opus | feat/38-y | #46 | base:main | 3012 | .worktrees/fleet-w2-y | PASS 5 | なし | done |
| w2 | #39 | opus | feat/39-z | #47 | base:feat/38-y | 3012 | .worktrees/fleet-w2-y | PASS 3 SKIP 1 | あり→PR#47 | done |

## 着地

- 統合検証: {verdict}（build / 統合検証 / 狭間掃引の要約を 1 行ずつ）
- 狭間: {発見 → 処置（follow-up Issue# / PR 差し戻し / 容認）}（無ければ「特になし」）
- マージ順: PR #45 → #46（各 merge SHA）
- 未着地: {PR# と理由}（無ければ「特になし」）
```

- worker の `状態` は `pending | running | done | blocked`。
- `stack` 列は PR の分岐元。flat（cluster 間の既定）なら `-`、stacked（cluster 内の
  opt-in）なら `base:<branch>` を書く。stacked の cluster は worker 1 つに
  対して行が段数ぶん並び、**着地順は行順**（親 → 子）になる。
- frontmatter の `status` 遷移: 選定済み `selecting` → `/fleet` 起動で `running` →
  `/sweep` 開始で `landing` → 全処置完了で `closed`。
- `port` / `worktree`（env_provisioner 宣言時は env id も）は**必ず**記録する。
  scoped な残骸 GC はこのフィールドが根拠になる。
- `越境` 列は PR 本文の「越境・残置判断」セクションの有無フラグ + PR 番号のみ
  （本文は §2 のとおり PR 側が正本）。

## 4. 駅ごとの所有と GC

| 節 | 書く駅 | 読む駅 |
|---|---|---|
| frontmatter | 生成者が作成。`base`/`status` は `/fleet`、`status` は `/sweep` も更新 | 全駅 |
| 選定 | `/triage`（または `/fleet` phase 0） | `/fleet` |
| 実行 | `/fleet` | `/sweep`、`/tidy`（残骸参照） |
| 着地 | `/sweep` | 人間、`/tidy`（closed 判定） |

- `status: closed` の manifest は `/tidy` の削除候補になる。
- 中断された run の manifest は残置され、人間の判断または `/tidy` の提示を経て処分される。
