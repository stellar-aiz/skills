# Interaction Contract

consumer skill（`/issue` / `/grill` / `/tackle` / `/uat` / `/tidy`）がユーザの判断を必要と
する 2 種類の接点 — **BLOCKED 報告** と **承認ゲート** — の共通形と、ユーザに見せる出力で
PR / Issue をどう示すか（§3）を定義する。

これにより、ユーザは skill が変わっても「次に何をすればよいか」を一定の構造から読み取れ、
skill 実装側は「ここでどこまで情報を出せばよいか」の指針を持てる。

`/support` は本契約の対象外（BLOCKED も承認ゲートも持たない、純粋な情報生成 skill）。

## 1. BLOCKED 報告

### 1.1 type 分類

人間判断待ちの状態は、**原因の在処** で 4 種類に分類する。type を提示することで、ユーザは
「どこを直しに行けば BLOCKED が解けるか」を一瞥で判断できる。

| type | 原因の在処 | 典型例 | 解消アクション |
|---|---|---|---|
| **ENV** | 環境プロビジョナ / OS / 外部リソース | `provision` ready:false、`accounts.verified:false`、`teardown` 失敗、docker 未起動、秘密値未設定 | 環境設定の修正（env var / secret / docker / network） |
| **SPEC** | Issue/PR body の不足・曖昧さ | `## 受け入れ条件` 欠落、`### 検証方針` の URL 不明、critical ambiguity 未合意、タグなし項目 | body 編集（`/grill` または手動） |
| **CONSENT** | 破壊的アクションの個別承認待ち | `[MUTATING]` / `[SIDE-EFFECT]` 実行直前、duplicate Issue 起票、`-D` 強制削除、prod 環境への操作 | Yes / No を即答 |
| **STATE** | 既存リソースの状態 | worktree dirty、merge divergence、issue 重複、修正ループ消費（3 回失敗）、playwright-cli 不在、worktree が見つからない | 手動で対象状態を整える（stash / 重複解消 / 依存インストール 等） |

複数の type が同時に成立する場合（例: `provision` ready:false = ENV、かつ retry 上限到達 = STATE）は、
**ユーザに最も直接的な原因** を主 type とし、副次的なものは Cause 本文で言及する。

### 1.2 報告フォーマット

人間に読ませる BLOCKED 報告は、次の 4 セクションを順に持つ:

```
⛔ BLOCKED [<TYPE>] <one-line summary>

### Context
<consumer が何を試みていたか。1-2 行>

### Cause
<具体的に何が失敗 / 不足したか。可能なら機械可読な情報（check 名・file path・行番号など）を残す>

### Remediation
<ユーザが取るべき次のアクションを箇条書きで。命令形で具体的に>

### Rollback / Recovery（該当時）
<部分的に進んだ作業の扱い。バックアップの所在、巻き戻しコマンド、再開可能なステップ>
```

- `<TYPE>` は §1.1 のキー（`ENV` / `SPEC` / `CONSENT` / `STATE`）
- `Rollback / Recovery` は **破壊的途中状態を残した時のみ** 書く（純 read-only な BLOCKED では省略可）
- 報告先は consumer の通常出力経路に従う（terminal / PR コメント / Slack）

### 1.3 type 別の Remediation 一般則

各 type は「ユーザにどう動いてほしいか」の方向性が決まっているので、Remediation 文面は
type のテンプレに沿わせると一貫する:

- **ENV** — `<具体的な env / secret / リソース> を <こう> 設定して、`<再実行コマンド>` で再試行`
- **SPEC** — `<body のどこに> <何を> 追加して、`/grill` で契約準拠化、または手動編集後に再試行`
- **CONSENT** — `<Y / N> で回答してください`（即答可能な選択肢を提示）
- **STATE** — `<状態> を <こう> 整えてから再試行`（stash / 重複 close / ループ調整など）

### 1.4 BLOCKED の伝播

ある consumer が BLOCKED を返したとき、それを呼んだ別 consumer（あるいはユーザ）は
**transparent に転記** する。type と Cause / Remediation を改変・要約しない（user が原因を
正確に追えなくなるため）。

## 2. 承認ゲート

### 2.1 ゲートの 3 種類

consumer が「ユーザに決定を委ねる」接点は、目的で 3 種類に分けられる:

| ゲート | 目的 | タイミング | 例 |
|---|---|---|---|
| **計画ゲート** | 着手前の方針合意 | 重い実行に入る前 | `/tackle` 修正計画提示、`/grill` 仮解釈 draft 提示 |
| **実行ゲート** | 破壊的操作の直前 | 不可逆変更の bracket | `/uat` `[MUTATING]` 個別承認、`/tidy` 削除実行、`/grill` 本文 edit 直前 |
| **公開ゲート** | 外部に出る前 | repo / GitHub / Slack に出る前 | `/issue` create 直前、`/tackle` PR 作成直前、`/uat` PR コメント投下 |

§1 の BLOCKED と違い、承認ゲートは **想定された判断ポイント**（即解ける、進む / 戻るの選択）。
BLOCKED が「外的要因で詰まった」、承認ゲートが「設計上ユーザに判断させる」点で区別する。

### 2.2 提示情報の標準スパイン

承認ゲートで consumer がユーザに見せるべき情報は、ゲート種類によらず以下 4 つの **スパイン**
を満たす:

| 項目 | 中身 |
|---|---|
| **対象 (Target)** | 何に対する操作か（PR / Issue は URL つき（§3）、worktree path、branch 名、ファイル一覧） |
| **変更内容 (Before → After)** | 何がどう変わるか。可能なら before / after を並べる（diff、テーブル、要約のいずれか） |
| **影響範囲 (Blast Radius)** | この承認が他に何を波及させるか（他 PR / Issue / branch / env / 外部通知） |
| **ロールバック (Rollback)** | やり直す具体的方法（バックアップ path、`git revert` / `gh ... --body-file <backup>`、再実行コマンド） |

すべてのゲートが 4 項目を**完全に**埋める必要はないが、**該当する項目は省略してはならない**。
特に「ロールバック」は、不可逆操作（PR create、branch delete、release publish）では必須。

### 2.3 ゲート表示の形

`AskUserQuestion` を使う場合、スパインは question 本文 + options で表現する:

```
question: 「<対象> に対し <変更概要>。承認しますか？」
options:
  - 承認して実行（推奨）
  - 中止
  - <個別オプション、例: dry-run / 内容を見る>
```

ヘッダや preamble に「対象 / Before-After / 影響範囲 / Rollback」を提示してから `AskUserQuestion`
する。preamble は質問本文と切り離してよい。

### 2.4 判断を説明する言葉

**対象**: 設計・仕様の解釈をユーザに決めさせるゲート（`/grill` の曖昧点、`/tackle` の
設計判断など）。一覧を見せて選ばせるだけのゲート（`/tidy` の削除候補、`/triage` の Issue
採用 / 除外）は対象外 — 決めさせる解釈が無いため、4 点セットは空文になる。

**位置づけ**: §2.2 の標準スパインを**置き換えるのではなく加算する**。スパインが「何を
見せるか」を、本節が「どの言葉で書くか」を定める。**表示形式に依らない** — 散文で提示する
駅も `AskUserQuestion` を使う駅も同じく従う。

読み手は実装者ではなく**決裁者**。内部語のまま並べた論点は判断できない。各論点は次の 4 つを、
**この順で**書く:

1. **いま何がそうなっているか** — 現状を 1〜2 文。用語は日常語に置き換える
2. **何を決めるのか** — 選択肢が分かれる一点だけを名指しする
3. **選ぶと何が起きるか** — 選択肢ごとに「**誰が・いつ・どう困るか**」を具体例で。
   「一貫性が上がる」「リスクがある」のような抽象語では判断できない
4. **推奨と理由** — 1 つ選び、なぜかを 1 文で

守ること:

- **内部語を持ち込まない**。コードの識別子・設計パターン名・略語をそのまま出さない。
  どうしても要るなら初出で 1 行の平易な言い換えを添える
- **論点は独立して読める**。前の論点を読んでいなくても判断できる形にする
- **1 論点 10 行前後**に収める。長さではなく順番で分からせる
- **選択肢は本文で説明し切る**。`AskUserQuestion` を使う場合、label / description は
  説明済みの選択肢の**短い名札**であって、そこで説明を始めない
- **ユーザが「分からない」と言ったら、選択肢を減らさず前提から説明し直す**。同じ言葉での
  再質問は禁止

### 2.5 一括承認の禁止条件

次の場合は **一括承認を許してはならず**、項目ごとに Yes / No を取る:

- `[MUTATING]` / `[SIDE-EFFECT]` の検証実行
- `-D` 強制ブランチ削除
- 共有 stg / prod 環境への操作
- 重複 Issue 起票 / mass コメント投下

## 3. PR / Issue の示し方

**対象**: ユーザに見せるすべての出力 — chat の報告、承認ゲートの preamble と
`AskUserQuestion` の question、BLOCKED 報告、レポート。HTML レポートに限らない。

PR / Issue を**1 件ずつ挙げるときは、必ず URL を添える**。番号だけ（`#45`）では
ユーザがクリックして中身を確かめられず、判断の前に「リンクを出して」と言い直させることになる。

- **chat / Markdown**: `[#45](https://github.com/{owner}/{repo}/pull/45)` の形で書く
- **`AskUserQuestion`**: Markdown が描画されない前提で、question 本文に URL をそのまま書く
  （例: 「PR #45（https://github.com/{owner}/{repo}/pull/45）をマージしますか？」）。
  label / header は短い名札なので番号だけでよい
- **質問は単独で読まれる**。同じメッセージの前段で URL を出していても、`AskUserQuestion` の
  question には毎回 URL を書く。chat 本文の中で同じ PR を 2 度目以降に挙げるときは番号だけでよい
- **URL は推測で組み立てない**。`gh pr view --json url` / `gh issue view --json url` や
  worker 返答の `pr.url` など、GitHub が返した値を使う
- **GitHub 上で描画される本文は対象外**。PR / Issue 本文・コメント（各駅 template の
  `Closes #N` など）では `#N` が自動でリンクになるため、番号だけでよい
- 件数だけを述べる箇所（「Issue 5 件が PR 5 本になった」）は対象外。個別の PR / Issue を
  名指しした時点で URL が要る

## 4. consumer 別の主要適用点

各 consumer がどの BLOCKED type / 承認ゲートを持つかの早見表（網羅ではなく代表点）:

| consumer | 主な BLOCKED | 主な承認ゲート |
|---|---|---|
| `/issue` | `STATE`（重複 Issue 検出）、`SPEC`（出典情報不明） | 公開（create 直前） |
| `/grill` | `SPEC`（ambiguity 解消不能）、`STATE`（バックアップ取得失敗） | 計画（draft 提示）、実行（body edit 直前） |
| `/tackle` | `ENV`（provision 失敗）、`STATE`（検証ループ消費）、`SPEC`（受け入れ条件欠落） | 計画（修正計画）、公開（PR 作成直前） |
| `/uat` | `ENV`（provision / accounts.verified）、`SPEC`（`### 検証方針` 不足）、`CONSENT`（MUTATING） | 実行（MUTATING 個別承認）、公開（PR コメント投下） |
| `/tidy` | `STATE`（dirty worktree / ff divergence）、`ENV`（teardown 失敗）、`CONSENT`（-D 強制削除） | 計画（候補提示）、実行（削除実行） |

## 5. 不変条件

- 本契約は **opt-in な形ではなく**、すべての consumer skill に適用される共通土台
- type 値（`ENV` / `SPEC` / `CONSENT` / `STATE`）と スパイン項目名（`Target` / `Before → After` /
  `Blast Radius` / `Rollback`）は **言語中立な英語固定**（タグ記法と同じ思想）
- 報告本文 / artifact 本文の文面は consumer の `project_common_language` に従う。解決順は
  repo root `CLAUDE.md` frontmatter の `project_common_language`（`ja` | `en`）> 既定 `ja`。
  **chat 言語（ユーザとの会話言語）は artifact 言語に影響しない**
- 報告フォーマットの section heading（`Context` / `Cause` / `Remediation` / `Rollback`）は
  英語固定で安定させる
- 新しい BLOCKED 状況を追加するときは、必ず §1.1 の 4 type のいずれかに帰着させる
  （5 つ目を作る前に、既存 type の意味を見直す）

## 6. 実行シェル（Windows）

各 `SKILL.md` の bash ブロックは bash の書式（連想配列・`for` ループ・`shopt`・`/tmp`）で
書かれている。Windows で実行するシェルは次のとおり固定する。PowerShell 版の手順は持たない
（手順の正本は 1 つに保つ）。macOS / Linux は bash をそのまま使う。

- **Windows の実行シェルは Git Bash**。bash ブロックは PowerShell や cmd に書き換えず、
  Git Bash で実行する。PATH に `bash` が無くても Git Bash が入っていることがある。その場合は
  `git` の隣（`git.exe` が `...\Git\cmd\` にあれば `...\Git\bin\bash.exe`）を探し、
  見つかればそれで実行する
- **Git Bash が使えなければ、最初の変更より前に止まる**。stash・ブランチ作成・worktree 作成・
  削除など状態を変える操作の前に `bash` を呼べるか確かめ、呼べなければ `BLOCKED[ENV]`
  （§1.2 の形式）で報告する。Remediation は「Git for Windows を入れて再実行」、
  Rollback は「変更なし」
- **`/tmp` は Git Bash の `/tmp`**。一時ファイルは同じ Git Bash から作る。Git Bash の `/tmp` は
  `%TEMP%` に当たるが、Bash の外（ブラウザ自動操作・ファイル書き込みツール・画像を生成する
  ツール）は `/tmp` を別の場所（`C:\tmp`）と解釈しうる。Bash の外へパスを渡すときは
  `cygpath -m <path>` で Windows 形式にした値を渡す
