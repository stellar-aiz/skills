---
name: triage
description: Triage. openなGitHub Issue群を棚卸しし、Fleetへ渡す優先順位付きmanifestを作るときに使う。
argument-hint: "[--filter=k:v,... | --label=X | --tag=X] [N,N,... | #N ... | --issues=N,N] [--auto]"
---

# triage — open Issue を棚卸しして fleet manifest の選定節を作る

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

open Issue 群から「並列 worker に丸ごと任せられる Issue」を選び、
batch の正本手前の状態ファイル（fleet manifest）に**選定節だけ**を書く工程。
実行は `/fleet`、着地は `/sweep` の駅であり、本スキルは選定を越えない。

## 依存

- **出力フォーマット**（本スキル所有）:
  - 棚卸しレポートは **ローカル HTML ファイルとして書き出す**（`.fleet/` 配下、可能なら
    chat にその場表示も添える）。完全形は言語で解決:
    `ja` → `references/triage-report.ja.md` / `en` → `references/triage-report.en.md`
    （consumer repo の `project_common_language`、既定 `ja`）。Step 6 で消費
- **契約**（いずれも本スキル同梱）:
  - `references/fleet-manifest-contract.md` — manifest の置き場所・git 保護・
    固定セクション・駅所有。Step 1 / Step 5 で消費
  - `references/interaction-contract.md` — 承認ゲート（計画: 候補テーブル提示）の標準形

## ワークフロー

### 0. 引数解析

`$ARGUMENTS` を解析する:

- `--filter=k:v,...` — カンマ区切りの `key:value` 群。`gh issue list` に対応付ける:
  `label:` → `--label`（複数指定可）、`author:` → `--author`、
  `assignee:` → `--assignee`、`milestone:` → `--milestone`、
  `search:` → `--search`（自由文）。未知 key は警告して無視する。
- `--label=X` / `--tag=X` — `--filter=label:X` の shorthand（両者は同義）。
- `--issues=N,N,...` または番号トークン（`#` 除去。区切りは空白・カンマのいずれも可）—
  **番号指定**。`/triage 123 456`・`/triage 123,456`・`--issues=123,456` はすべて等価。
- `--auto` — 自律モード。Step 4 の承認ゲートを飛ばし、採用案のまま manifest 化する
  （`/fleet` phase 0 から呼ばれる場合に使用）。

厳密な CLI パーサとして振る舞わない: 上記に一致しない記法でも意図が明らかなら、
最も近い正規形に読み替えて処理し、どう解釈したかを候補提示（Step 4）で一言添える。

候補集合は指定の組み合わせで決まる（Step 2 の入力）:

| 指定 | 候補集合 |
|---|---|
| なし | open 全件 |
| filter のみ | filter 結果 |
| 番号のみ | **その番号だけ**（open 全件の走査はしない） |
| filter + 番号 | filter 結果 ∪ 番号（番号は filter 不一致でも強制包含） |

### 1. `.fleet/` の準備と exclude 自己登録

契約 §1 のとおり:

```bash
mkdir -p .fleet
grep -qxF '.fleet/' .git/info/exclude 2>/dev/null || echo '.fleet/' >> .git/info/exclude
```

`.gitignore` は編集しない。

### 2. 候補取得

Step 0 の表に従って候補集合を作る:

- **番号のみ指定** — `gh issue list` を実行せず、各番号を
  `gh issue view {n} --json number,title,labels,author,milestone,url,state` で取得する。
- **それ以外** —

  ```bash
  gh issue list --state open --json number,title,labels,author,milestone,url --limit 100 [filter オプション]
  ```

  番号指定があれば `gh issue view` で取得して合流させる（強制包含）。

番号指定分が closed / 実在しない場合は候補から除外し、理由に明記する。
0 件なら「対象なし」を報告して終了する（manifest は作らない）。

### 3. 軽量評価（fleet-readiness）

**本文の事実抽出は `haiku` の subagent に出す**。候補
（多ければ数件ずつ）に fan-out し、次を固定形式で返させる — 受け入れ条件セクションの
有無と項目数 / 本文が挙げる画面名・コンポーネント名・ファイルパスの列挙 / リンク済み
PR の有無。Issue 本文そのものを main loop の context に積まない。Step 2 は
`gh issue list` 1 回で本文も取らないため、委譲するのはこの段だけでよい。

返ってきた事実表を見て、**main loop が** 3 つのシグナルを判定する（判定と model 案は
subagent に出さない）:

1. **規模** — 1 worker が 1 PR で完結できる見込みか。epic 相当・複数リポジトリに
   跨るものは除外候補（理由: 規模過大）。
2. **独立性** — 同じ画面・同じコンポーネントに触りそうな Issue 同士は
   **除外せず cluster ヒント**を付ける（同一 worker にまとめる案。確定は `/fleet`）。
3. **仕様の締まり** — 受け入れ条件があるか、無くても grill の仮解釈で安全に
   締まる見込みか。矛盾要求を含むものは除外候補（理由: SPEC 未解消）。

あわせて model 案を付ける（機械的・小 diff → sonnet / 新設・根因調査 → opus）。
リンク済み PR やコメントから**解決済みの疑い**があるものは除外候補にする
（理由: 解決済み疑い。クローズ自体は `/reap` の領分で、本スキルは閉じない）。

**やらないこと（意図的に浅く保つ）**: Issue 間の衝突予測・難易度の精密見積もりに
投資しない。予測は実測に負ける前提で、統合の安全は着地駅が実測で担保する。
cluster / model はあくまで「案」であり、`/fleet` が計画時に上書きしてよい。

### 4. 提示と承認

候補テーブル（採用 / 除外 / cluster / model案 / 理由）を提示し、`AskUserQuestion` で:

- **A. 採用案のまま manifest 化**
- **B. 個別調整**（各 Issue の採用 / 除外 / cluster を選び直す）
- **C. 中止**（manifest を作らない）

`--auto` 時はテーブルを出力するだけで A 相当として進む。

### 5. manifest 書き出し

契約 §3 の形式で `.fleet/{YYYYMMDD}-{slug}.md` を新規作成する
（frontmatter `status: selecting`、`filters` に Step 0 の filter 文字列、選定節のみ。
実行節・着地節は見出しと「特になし」だけ置く）。slug は batch の内容から命名する。

### 6. レポート（ローカル HTML 書き出し）

言語で解決した完全形（`references/triage-report.ja.md` / `references/triage-report.en.md`）
に従って棚卸しレポートを組み、`.fleet/{YYYYMMDD}-{slug}.triage.html` として書き出す。固定
セクション（採用 / 除外 / 次の一手。空節は「特になし」）。候補テーブルを scan しやすい
dashboard として描く（採用は fleet-ready バッジ・model 案・cluster・理由、除外は理由）。

- 書き出し後、可能なら `SendUserFile`（`display: "render"`）でその場に表示する。
- **chat には要約一行（採用 a / 除外 e）＋ ファイルパス ＋ 次の一手 `/fleet .fleet/{...}.md`
  だけ**を出す。
- 候補 0 件・全除外のときは manifest も HTML も作らず「対象なし」だけを chat 報告する。

## 重要なルール

- **レポートは常にローカル HTML ファイル書き出しが正**（`.fleet/` 配下、Step 6）。書き出し
  は tool 可用性に依存しないため fallback 分岐は無い。
- **Issue 本文を書き換えない**（仕様を締めるのは grill の領分）。Issue の close もしない。
- **予測に投資しない**。衝突・難易度の精密予測をせず、選定・clustering ヒント・
  model 案の 3 出力に留める。
- **書き込み先は manifest と `.git/info/exclude` のみ**。それ以外の副作用を持たない。
- **manifest は ID と状態のみ**（契約 §2）。Issue 本文を複写しない。
- 候補 0 件・全除外のときは manifest を作らず、その旨だけ報告する。
