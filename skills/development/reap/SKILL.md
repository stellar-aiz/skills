---
name: reap
description: Issue reap. 実装済みなのにopenのGitHub Issueをcommit・PRと照合し、根拠付きでcloseするときに使う。
argument-hint: "[<issue番号...>] [--label X] [--assignee Y] [--milestone Z]"
---

# reap — 解決済み open Issue の棚卸しクローズ

「実った（＝現実では解決済みの）Issue を刈り取る」。トラッカーと現実の差分を取り、
現実が先に解決してしまった open Issue を、commit / PR を添えて閉じる。

`missu` の姉妹ツール。`missu` が「今のセッションに残タスクは無いか」を read-only で
点検するのに対し、`reap` は「トラッカーに閉じ忘れた Issue は無いか」を点検し、裏取りの
取れたものだけを閉じる。両者は同じ二段構え（広域検知 → ファクト裏取り）を共有する。
`/issue` が現実 → トラッカーへ種を蒔くのに対し、`/reap` は熟したものを刈る逆向きの動作。

## 設計原則：検知は広く、確認はファクトで（誤クローズは絶対 NG）

`missu` と同じ二段構え。ただし close は**外部に出る不可逆アクション**なので、最終段の
判断は `missu` より厳しく倒す。

- **検知（detection）は幅広に**。「直っているかも」レベルの弱いシグナルでも候補に拾う。
  この段では篩い落とさない（偽陽性 OK）。
- **確認（verification）はファクトで**。候補は印象で閉じず、**merged PR / commit /
  コード上の実体**など観測可能な事実で裏取りする。裏取りできなければ閉じない。
- **runtime 検証が要るものは閉じない**。reap は静的事実だけで判断する。動かして
  確かめないと分からないものは `uncertain` とし、`/uat` に委ねる（reap は env を建てない）。

## ワークフロー

### 1. 対象集合の確定と件数ガード

`$ARGUMENTS` を解析して対象 open Issue 集合を決める:

- 無指定 — 全 open
- 番号列（`12 34 56`）— その Issue のみ
- `--label` / `--assignee` / `--milestone` — gh フィルタで絞り込み

```bash
gh issue list --state open --limit 200 \
  --json number,title,body,labels,assignees,createdAt,updatedAt
```

deep verification（ステップ 3）は候補ごとに codebase 調査が走り高コスト。対象が
多すぎる（目安 40 件超）ときは、いきなり全件走らず確認ゲートを出す：「N 件あります。
このまま全件深掘りするか、`--label` 等で絞るか」。ハッピーパスは「続行」一択、深掘り
不要なら絞り込みを提案する（staircase）。

### 2. 広域検知（全件・安価）— 候補抽出

各 open Issue について、解決の弱いシグナルを広く拾う。ここでは篩い落とさない。

**この段は丸ごと `haiku` の subagent に出す**。Issue 単位
（件数が多ければ数件ずつ）に fan-out し、下の 3 signal を集めて**固定形式の 1 行**
`#N | link: {PR#|hash|なし} | code: {path:line|なし} | 意味照合: {あり|なし}` で返させる。
判断を含まない事実収集であり、`gh` / `git log` の生出力を main loop の context に
積まない効果もある。**候補 / 非候補の線引きは main loop が行う**。

この段の取りこぼしは「候補から外れる＝閉じない」に落ちるため安全側。誤クローズを
止めるのは Step 3 / 4 であって、この段ではない。

- **リンク signal（最強）** — その Issue を閉じる / 参照する PR・commit:
  - default branch を確認: `gh repo view --json defaultBranchRef -q .defaultBranchRef.name`
  - PR: `gh pr list --state all --search "<N> in:body"
    --json number,state,mergedAt,title,body,closingIssuesReferences` で、
    `closingIssuesReferences` に当該 Issue を含む、または本文に `Closes/Fixes/Resolves #<N>`
    を持つものを拾う
  - commit: `git log --all --oneline -E --grep="#<N>([^0-9]|$)"`
    （`#12` が `#123` に部分一致しないよう **regex 側で閉じる**。目視確認に頼らない —
    この段は subagent が実行するため、正しさを実行者の注意深さに依存させない）
- **キーワード / コード signal** — title / body から機能名・エラーメッセージ・ファイル名を
  抽出し、`git log --grep` や code grep で痕跡を探す
- **意味照合 signal** — 本文が「X を追加」「Y を直す」と読めるとき、X / Y が現コードに
  既に在るかの当たりを付ける

シグナルが何も無い Issue は候補から外す（＝触らない）。

### 3. ファクト裏取り（候補のみ・高コスト）— 三値＋confidence

候補を観測可能な事実で裏取りし、分類する。各分類に **evidence**（PR#、commit hash、
`path:line`）を必ず添える。

裏取りも段で tier を分ける: **リンクの機械的確定
（merged PR / commit の存在確認）は `haiku`**、**「要求された実装がコード上にあるか」の
読み解きは `sonnet`**。下表の三値分類・confidence の付与・evidence の採否は
**main loop が行う**（誤クローズを止める段なので委譲しない）。

| 分類 | 条件 | 推奨アクション |
|---|---|---|
| **resolved (HIGH)** | 当該 Issue を閉じる / 参照する **merged PR** が default branch にあり、または #N を参照する **commit** が default branch に存在。リンクが機械的に確定 | `close` |
| **resolved (LOW)** | リンクは無いが、要求された実装 / 修正が **コード上に静的に存在**するのを確認（Explore でパス特定）。判断ベース | `skip`（要・個別承認） |
| **uncertain** | シグナルはあるが静的事実で完了を確定できない（runtime 検証要、部分実装、受け入れ条件の一部のみ 等） | 閉じない。`/uat` を案内 |
| **not resolved** | 裏取り失敗 | 触らない |

Issue 本文が `## 受け入れ条件` / `## Acceptance Criteria` を持つ場合は、その各項目を done の
定義として裏取りに使う。`[UI]` / `[MANUAL]` のように動かさないと確かめられない項目が残るなら
uncertain に倒す（reap は静的事実だけで判断するため）。

### 4. 提示と承認（公開ゲート）

候補を 1 テーブルにまとめて提示する。close は外部に出るので、テーブルの前に次の 4 点を置く:

- **Target** — 閉じる候補 Issue 群（番号・タイトル）
- **Before → After** — open → closed（＋コメント投下）
- **Blast Radius** — Issue 購読者へ通知が飛ぶ。関連 PR / milestone への波及
- **Rollback** — 誤りは `gh issue reopen <N>` で戻せる

テーブル列: `idx / #issue / title / 分類 / evidence / 推奨`。

ユーザ操作（`/freeup` と同じ語彙）:

- `ok` — **推奨どおり実行**。ただし `ok` で閉じるのは推奨 = `close` の行（＝resolved HIGH）のみ
- `3 close` / `5 skip` — 個別上書き
- `? 4` — その候補の evidence を詳しく出す

**一括 close の禁止域**: resolved (LOW) のような**判断ベース**の候補は `ok` の一括対象に
含めない。閉じたければユーザが行ごとに `<idx> close` と明示する（＝per-item Yes / No）。
リンクが機械的に確定した HIGH のみ一括承認の対象。誤クローズは外部に出る不可逆ミスなので、
ここは安全側に倒す。

### 5. クローズ実行（承認された行のみ）

承認された各 Issue を、evidence を添えたコメント付きで閉じる:

```bash
gh issue close <N> --comment "$(cat <<'EOF'
解決済みのためクローズします（`/reap` による棚卸し）。

- 実装: #<PR>（<PRタイトル>, merged <YYYY-MM-DD>）   ← PR があれば
- commit: <hash>                                       ← commit があれば
- 確認: <裏取り内容（コードパス / 受け入れ条件の充足 等）>

誤りであれば `gh issue reopen <N>` で戻せます。
EOF
)"
```

- **commit hash がある場合は必ず添える**（短縮 hash 可）。これが本スキルの主目的
- コメント本文の言語はリポジトリの慣行（`CLAUDE.md` / 既存 Issue の言語）に合わせる
- 該当しない行（`- 実装` か `- commit` のどちらかが無い等）はその行を落とす

### 6. 報告

実行結果を集計して報告する:

```
✅ 3 件をクローズしました:
  #142 ← #150 (merged) / a1b2c3d
  #138 ← commit e4f5g6h
  #91  ← コードに実装済み (src/foo.ts:42)

⏭  skip: 2 件（resolved LOW を未承認）
❓ uncertain: 1 件 — #77 は runtime 検証が要る。`/uat #77` を推奨
```

uncertain は握り潰さず、次アクション（多くは `/uat`）を添えて残す。

## ルール

- **read-mostly**。唯一の mutating は承認済み行の `gh issue close --comment`。
  worktree / branch を作らず、env も建てない（reap は静的事実だけで判断する）。
- **検知は広く、確認はファクトで**。印象で close しない。最終段で偽陽性を許さない
  （誤クローズは外部に出る不可逆ミス）。
- **runtime 検証が要るものは閉じない**。`uncertain` として `/uat` に委ねる。
- **判断ベース（resolved LOW）の一括 close は禁止**。HIGH（リンク確定）のみ `ok` 一括対象。
- close 前に必ずテーブル提示＋承認ゲートを通す。Rollback（`gh issue reopen`）を明示する。
- スコープは指定された対象集合のみ。他 repo には踏み込まない。
- `gh issue close` に失敗した Issue はその理由を添えて単体で報告し、残りの行は続行する。
