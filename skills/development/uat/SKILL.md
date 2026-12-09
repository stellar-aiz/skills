---
name: uat
description: UAT. PRまたはIssueの受け入れ条件を実環境で検証し、項目別の証跡を報告するときに使う。
argument-hint: "<PR|Issue番号> [<env-label>] [--headless]"
---

# UAT — User Acceptance Testing（PR/Issue 受け入れ条件の環境実行）

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

`gh pr view` / `gh issue view` で取得した PR または Issue の受け入れ条件を、
指定環境（body の `### 検証方針` に記載された環境）に対して実行する。

## 依存

- **出力フォーマット**（本スキル同梱）:
  - `references/uat-comment.{ja,en}.md` — `/uat` が PR/Issue に投下する検証レポートの完全形（言語は Step 3 で解決）。
    Step 9 で消費。タグ記法（`[UI][BUILD][LOGIC][MANUAL]` / `[MUTATING][SIDE-EFFECT]`）の
    定義もここに従う
- **契約**（いずれも本スキル同梱）:
  - `references/env-contract.md` — 環境プロビジョナの **任意契約**。CLI 動詞・JSON スキーマを定義
  - `references/interaction-contract.md` — BLOCKED 報告（ENV / SPEC / CONSENT）と
    承認ゲート（実行: MUTATING 個別承認 / 公開: PR コメント投下）の標準形
- **playwright-cli スキル**: ブラウザ操作に使用
- 本スキルは**プロジェクト固有の config を持たない**。必要な URL・認証・前提は
  body の `### 検証方針` から読む。プロジェクトが `env-contract.md` に準拠した
  プロビジョナを `CLAUDE.md` frontmatter で宣言している場合のみ、環境解決をそれに委ねる

## 前提

- 本スキルはコードを変更しない。PR/Issue の本文も変更しない（例外は Step 4 の Test Plan 自動生成で、ユーザ承認を得た追記のみ）
- 破壊的操作（データ書き換え・外部通知）は **必ずユーザー承認** を取る
- 認証はデフォルトで **手動ログイン**（ブラウザを開いてユーザ自身にログインしてもらう）

## ワークフロー

### Step 0: 引数解析

正規形は `/uat <id> [<env>] [--headless]`。`$ARGUMENTS` を以下のルールで解析する:

- 数字のみのトークン → PR / Issue 番号（`<id>`）
- `--headless` フラグ → ブラウザを headless で起動。**未指定ならデフォルトで headed（UI 表示あり）**
- それ以外のトークン → 環境ラベル（例: `local`, `stg`, `dev`, `qa`）

番号のみなら `/uat <id>`（環境は後続ステップで決定）。
順序は問わない（数字トークンを `<id>`、`--headless` をフラグ、それ以外を env-label として解釈する）。
内部状態 `headless: bool`（デフォルト `false`）を保持し、Step 8 のブラウザ起動で参照する。

`prod` や本番相当のラベルが渡された場合は、body の `### 検証方針` に
`production: allowed` のような明示的許可が無い限り **拒否** する。

### Step 1: repo 自動検出

カレントディレクトリから repo を検出:

```bash
gh repo view --json nameWithOwner -q .nameWithOwner
```

失敗したら `git remote get-url origin` から推定。両方失敗したら AskUserQuestion。

### Step 2: PR / Issue 特定

```bash
gh pr view <num> --json number,title,body,url,headRefName,files
# 失敗した場合
gh issue view <num> --json number,title,body,url,labels
```

`type` を内部状態に保持（`pr` | `issue`）。

### Step 3: プロジェクト設定の読み取り

repo root の `CLAUDE.md` frontmatter を 1 度読み、出力言語と環境プロビジョナを解決する。

#### 出力言語の解決

frontmatter の `project_common_language`（`ja` | `en`）を読み、**未宣言なら `ja` を既定**と
する。解決した言語の検証レポートフォーマットに従う:

- `ja` → `references/uat-comment.ja.md`
- `en` → `references/uat-comment.en.md`

chat 言語（ユーザとの会話言語）は artifact 言語に影響しない。タグ記法・BLOCKED 見出し等の
言語中立トークンは英語固定（`references/interaction-contract.md`）。

#### 環境プロビジョナの検出

frontmatter から `env_provisioner` を読む（契約: `references/env-contract.md`）:

- **宣言あり** — 値は repo root 相対のプロビジョナ実行可能ファイルパス。内部状態
  `provisioner: <path>` に保持し、Step 5 / Step 7 で使う
- **宣言なし** — `provisioner: null`。以降は `### 検証方針` の静的 URL と手動ログインで進める
- **宣言ありだが path のファイルが存在しない / 実行可能でない** — 警告を出して
  `provisioner: null` 扱いにフォールバックする（プロジェクト設定ミスでも UAT 自体は
  劣化モードで継続できるようにするため）

スキルはプロビジョナのパスを **規約で推測しない**。`CLAUDE.md` frontmatter の明示宣言が
唯一の発見経路。frontmatter は言語判定で既に読むため、この検出に追加の I/O は発生しない。

### Step 4: 受け入れ条件セクションの抽出

verification の source-of-truth は **常に Issue の `## 受け入れ条件`**。
PR の `## 受入条件` は /tackle 時点のスナップショットにすぎず、/grill 等で Issue が
更新されていても /uat は常に最新の Issue を authoritative として読む。
Step 2 で保持した `type`（`pr` | `issue`）で分岐する:

#### 4a. PR 対象の場合 — Issue を resolve してから読む

PR 本文から `Closes #N` / `Fixes #N` / `Resolves #N` をすべて抽出する（大文字小文字区別なし、
ハッシュ前の空白許容）:

```bash
# キーワード直後の #N だけを取る（同一行に無関係な #999 があっても拾わない）。
# -E では \b が効くため、`#123abc` のような誤マッチも避ける。
gh pr view <num> --json body -q .body | \
  grep -iEo '(closes|fixes|resolves)\s*#[0-9]+\b' | \
  grep -oE '[0-9]+' | sort -u
```

- **Issue 番号が 1 個** — その Issue を `gh issue view` で取得し、4c へ進む
- **複数 linked Issue** — `AskUserQuestion` で「どの Issue を spec として使うか」を選ばせる
- **0 個（free-standing PR）** — Issue が無いので PR 本文の `## 受入条件`（無ければ
  `## Test Plan`）を spec として使う（fallback）。4c の優先順位で抽出する

#### 4b. Issue 対象の場合 — そのまま Issue を読む

`gh issue view <num>` で取得済みの body を 4c の優先順位で抽出する。

#### 4c. セクション抽出の優先順位

以下の順で探す（2 行目以降は見出しが 1 の形でない body 向け）:

1. `## 受け入れ条件` / `## 受入条件` / `## Acceptance Criteria`
2. `## Test Plan` / `## Test plan` / `## テスト計画`
3. `## 受け入れ基準`

抽出したセクション内の `### 検証方針` と `### 検証項目` をそれぞれ取り出す。

#### セクションが一切見つからない場合

Test Plan 自動生成モードに入る:

1. body と PR の差分（あれば `gh pr diff`）から検証項目を推定
2. ドラフトをユーザに提示し、`AskUserQuestion` で承認を得る
3. 承認後、**spec source 側の body** に追記（必ず `--body-file <path>` 経由でバックエンドを
   保護: `gh issue edit <n> --body-file <new>` / `gh pr edit <n> --body-file <new>`、
   `--body "..."` 文字列展開は使わない。Issue が resolve できた場合は Issue を、
   free-standing PR の場合は PR を編集）
4. 「追記しない」選択なら Step 9（レポート）に飛び「Test Plan 欠落により未実行」と報告

### Step 5: 検証方針の解決

`### 検証方針` から検証の **論理的意図** を読み取る:

- **対象画面 / サービス**: 論理名（「管理画面 /settings」等）
- **認証・権限要件**: 必要な権限ロール
- **前提データ**: テストに必要な既存データ

**実 URL** の解決は、Step 3 の `provisioner` の有無で分岐する。

#### A. プロビジョナ宣言あり

`env_provisioner` 宣言時の環境解決手順は `references/env-contract.md` の
**§9.1「`/uat`（持続モード）」** に従う（**worktree 探索 → `<id>` 解決** → `provision` →
`endpoints` / `fixtures` / `accounts` の解釈、`ready:false` なら `BLOCKED[ENV]`、no-improvise
原則）。no-improvise は §9.3 が正: `provision` の
`endpoints` / `fixtures` が与えた URL にだけ遷移し、解決できなければ推測せず `BLOCKED[ENV]` とする。

特に **worktree 探索**（§9.1.1）が `/uat` の挙動の鍵:

- 対象 PR の `headRefName` を `gh pr view` で取得
- `git worktree list` で対応 worktree を探す
- **発見時** — その worktree dir basename を `<id>` として `provision`。`cd` も必ず行い、
  以降の `provision` / Playwright / evidence 保存先まで **すべて worktree 内で実行する**:

  ```bash
  ID=$(basename "$WORKTREE_PATH")
  cd "$WORKTREE_PATH"     # 以降の全コマンドはここから実行
  ```

  これは `/tackle` が立てた env をそのまま再利用するための仕掛け（同じコードチェックアウト・
  同じ env に対して検証する）。`cd` を忘れると別 branch のコードで Playwright が走る
- **不在時** — PR/Issue 番号を `<id>` として新規 `provision`（別 clone から /uat する場合 /
  Issue 対象で対応 worktree が無い場合等）

provisioner を持たないプロジェクトはこの参照を一切読まなくてよい。

env-label（Step 0）はプロビジョナ運用では使用しない（プロビジョナが環境を一意に与える）。

#### B. プロビジョナ宣言なし

`### 検証方針` から URL（環境別）を読み取る:

- Step 0 で env-label が指定されている → その URL を採用
- 指定されていない：
  - URL が 1 つだけなら採用
  - 複数あれば `AskUserQuestion` で選ばせる
- `### 検証方針` 自体が無い：
  - 検証項目がすべて `[BUILD]` / `[LOGIC]` / `[MANUAL]` なら URL 不要
  - `[UI]` があるのに URL 不明なら AskUserQuestion で直接 URL を入力してもらう

### Step 6: タグ解析と項目分類

`### 検証項目` の各 `- [ ]` 行からタグを解析する:

| タグ | 実行方針 |
|------|---------|
| `[UI]` | Playwright（ブラウザ）または実機 GUI で実行し、スクリーンショットを撮る |
| `[BUILD]` | 実行環境で観測できる事実（CI の結果・`wc -l` / `grep` 等の決定論の検査）があれば観測して PASS（CI 確認 / 機械確認）。無ければ SKIP + 手動手順を案内 |
| `[LOGIC]` | 実行環境で観測できる事実（成果物・ログ・ファイルの実在・生成物の該当節）があれば観測して PASS（実ラン観測）。無ければ SKIP + 手動手順を案内。**単体テストが在ることを理由に SKIP へ倒さない** |
| `[MANUAL]` | SKIP + レビュアーに委ねる旨を案内 |
| `[MUTATING]` | 実行前に個別ユーザ承認必須（`CONSENT` 承認ゲート、interaction-contract §2） |
| `[SIDE-EFFECT]` | 実行前に個別ユーザ承認必須（`CONSENT` 承認ゲート、interaction-contract §2） |

#### タグ欠落時の heuristic fallback

- UI 動詞（クリック、入力、保存、送信等）を含む → `[UI]` と仮定
- 書き換え動詞（保存、送信、削除、編集、作成等）を含む → `[MUTATING]` と仮定し承認必須
- それ以外 → SKIP 候補としてユーザに提示

**MUTATING / SIDE-EFFECT は項目ごとに Yes/No を取る**（一括承認しない）。

### Step 7: 認証

#### プロビジョナが `accounts` を返した場合

Step 5 の `provision` 出力に `accounts` があれば、その資格情報で **自動ログイン** する:

- `accounts.<role>.secret_ref` は秘密の **在処**（env 変数名等）。実行時に解決してログインに使う
- `accounts.<role>.verified` が `true` のエントリのみ自動ログインに使う。`verified:false`
  （または欠落）のエントリを要する `[UI]` 項目は実行せず **`BLOCKED[ENV]`** とし
  （interaction-contract.md §1.2 のフォーマットで Context / Cause / Remediation を埋める）、
  `provision` 出力の `diagnostics` の remediation を Cause / Remediation にそのまま転記する
- `### 検証方針` が要求するロールに対応する `accounts` エントリが無い場合は、下記の手動ログインにフォールバック

#### プロビジョナが無い / `accounts` が無い場合

`### 検証方針` の認証要件をユーザに提示し、以下から選ばせる（`AskUserQuestion`）:

- **A. 手動ログイン**（デフォルト・推奨）: ブラウザ起動 → ユーザが自分でログイン → 「完了」で続行
- **B. スキップ**: 未認証で到達できる項目のみ実行

**パスワード・解決した秘密は保存しない・ログに残さない・メモリに残さない・レポートやコメントに出さない。**

### Step 8: 実行（Playwright、または実機 GUI）

`### 検証方針` が **ブラウザ以外の GUI**（デスクトップアプリ・実機など）を指す場合は、
プロジェクトが用意している GUI 操作手段（例: リモート機の VNC 操作スキル）で同じことを行う。
スクリーンショットの命名・保存先・「1 項目 1 枚以上＋根拠箇所の拡大」の規則は下記と同一で、
ブラウザでないことを理由に証跡を省かない。

ブラウザはデフォルトで **headed**（UI 表示あり）で起動する。Step 0 の `headless: true`
（`--headless` フラグ指定時）の場合のみ、`--headed` を付けずに headless で起動する。

**autonomous mode（プロビジョナ宣言あり、かつ Step 5A の worktree 探索で worktree 発見済み）
では headless を既定**とする — `provision` の `accounts`（`verified:true`）で自動ログインでき、
人が画面を見る必要がないため。`--headless` 明示時も headless。worktree が発見できない
ケース（別 clone から /uat を打つ等）は autonomous 発火しないので、headed が既定。

```bash
# デフォルト：headed（UI 表示あり）
playwright-cli open --headed --persistent <URL>

# --headless 指定時：headless（UI 非表示）
playwright-cli open --persistent <URL>
```

`playwright-cli open` は `--headed` フラグ未指定時に headless で動作するため、
`--headless` のような専用フラグは渡さず、`--headed` の有無で切り替える点に注意。

#### スクリーンショット保存ディレクトリ

実行開始時に evidence ディレクトリを 1 つ作成し、内部状態 `evidence_dir` に保持する:

```bash
EVIDENCE_DIR="/tmp/uat-${repo_slug}-${id}-$(date +%Y%m%d-%H%M%S)/screenshots"
mkdir -p "$EVIDENCE_DIR"
```

`repo_slug` は `<owner>__<repo>` のように `/` を `__` に変換した文字列。

#### 各項目の検証とスクリーンショット

各 `[UI]` 項目ごとに:

- 期待される UI 要素の存在/非存在を `snapshot` で検証
- 色・スタイルが仕様要素の場合は `eval` で `getComputedStyle` を確認
- **PASS / FAIL を問わず evidence 用に 1 枚スクリーンショットを保存**
  （`<idx>-<status>-<slug>.png`、例: `03-PASS-login-button.png`）
- **判定の根拠になる箇所は拡大（部分矩形）をもう 1 枚保存**（`<idx>-<status>-<slug>-zoom.png`）。
  全画面 1 枚では文言が読めず、レビュアーが「何を見て PASS にしたか」を追えない
- **FAIL の場合は追加で error 状態のスクリーンショットを保存**
  （`<idx>-FAIL-<slug>-error.png`）
- 撮ったスクリーンショットは **すべて Step 10 で添付する**（載せる枚数を絞らない。絞るなら
  撮る前に絞る）

`[MANUAL]` はスクリーンショットを取らない。`[BUILD]` / `[LOGIC]` は画面ではなく
**テキスト証跡**を集める: 成果物の一覧（`ls -la`）、ログの該当行、生成物の該当節、CI の結果を
コマンド出力のまま `$EVIDENCE_DIR/../text/<idx>-<status>-<slug>.txt` に保存する
（Step 9 の §証跡「テキスト証跡（T 番号）」の材料）。観測できるものが無ければ SKIP。

各項目ごとに、Step 9 で参照できるよう以下を内部状態に積む:
- `index`, `status`, `tag`, `description`, `ground`（UI 実測 / 実ラン観測 / CI 確認 / 機械確認）,
  `screenshots: [<path>...]`, `texts: [<path>...]`, `error?`

#### MUTATING / SIDE-EFFECT の最終確認

`[MUTATING]` / `[SIDE-EFFECT]` 項目は、**実行直前にもう一度** 「実行しますか？」と確認
（dry-run から wet-run への最終ゲート）。

### Step 9: レポート出力

構成と各節の書き方は **`references/uat-comment.{ja,en}.md` の固定 6 セクション**が正（本ファイルには
再掲しない）。冒頭に `# UAT Report — [PR|Issue] #<N> <title>` と URL / Executed / Environment /
Account / Contract の 5 行を置く。

画像は §証跡 に 1 枚 1 ブロックで置き、検証結果の表からは E 番号で参照する（表のセルに画像を
入れると幅に潰れて読めない）。各画像は **`![<idx>-<status>-<slug>](<local-path>)` の Markdown
画像記法**で書く（`<idx>-<status>-<slug>` は screenshot ファイル名から拡張子を除いたもの）。
Step 10 の `gh --attach` がこの参照をアップロード先 URL に自動で書き換えるため、置換作業は
不要。テキスト証跡はファイル添付にせず、コードブロックで本文に直接貼る。

レポートは標準出力に出す。コメント投下（Step 10）の発火は実行モードで分岐する:

- **手動投下モード（autonomous 条件を満たさない場合）** — PR/Issue コメントへの投下はユーザの
  明示指示が必要（`/uat` が勝手に投下しない）
- **autonomous mode（次の 2 条件をすべて満たす場合）** — Step 10 を自動実行し、レポートを
  PR/Issue コメントに投下する:
  - (1) `CLAUDE.md` frontmatter に `env_provisioner` が宣言されている
  - (2) Step 5A の worktree 探索で対応 worktree が発見済み（つまり `/tackle` の env を
    再利用するケース。worktree 不在で PR/Issue 番号を `<id>` として新規 provision したケースは
    autonomous に含めない — 別 clone からの /uat 等で「えっ自動で env 立てたの」というサプライズを
    避けるため）

autonomous mode は専用フラグではなく上記 2 条件の AND で暗黙発火する。

### Step 10: コメント投下

手動投下モードでは **ユーザが「コメントに投下して」と指示した場合のみ**、autonomous mode
（§Step 9 の 2 条件を満たす場合）では **自動で** 実行する。`gh issue|pr comment
--attach` で画像を直接添付する（`gh` v2.99.0 以降）。

#### gh バージョンゲート

`$EVIDENCE_DIR` に screenshot が **1 枚以上あるときだけ** `--attach` の可用性を
確認する（screenshot が無ければ `--attach` 自体を使わないため、旧 gh でも投下できる）:

```bash
shopt -s nullglob
PNGS=("$EVIDENCE_DIR"/*.png)
shopt -u nullglob

if [ ${#PNGS[@]} -gt 0 ]; then
  GH_VER=$(gh --version | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
  if ! printf '%s\n%s\n' "2.99.0" "$GH_VER" | sort -V -C; then
    : # BLOCKED[ENV] として停止（interaction-contract.md §1.2 形式）
    # Context: screenshot ${#PNGS[@]} 枚を PR/Issue コメントに添付しようとした
    # Cause: gh ${GH_VER} は --attach（v2.99.0 以降が必要）に未対応
    # Remediation: `brew upgrade gh` 等でアップグレードして再実行
  fi
fi
```

#### 添付の事前確認

- **autonomous mode（§Step 9 の 2 条件を満たす場合）** — この事前確認をスキップし、A
  （添付して投下）を既定として自動実行する
- **手動投下モード** — 次を AskUserQuestion で 1 回だけ取る:

```
スクリーンショット <N> 枚を PR/Issue コメントに添付します。よろしいですか？
- A: 添付して投下（推奨）
- B: 画像はローカルのまま、コメントは text-only で投下
- C: コメント投下を中止
```

A が選ばれた場合（または autonomous mode、または screenshot が 0 枚）:

```bash
ATTACH=()
for f in "${PNGS[@]}"; do
  alt="$(basename "$f" .png)"
  ATTACH+=(--attach "$f#$alt")
done

gh pr comment <num> --body-file <report> "${ATTACH[@]}"
# or gh issue comment <num> --body-file <report> "${ATTACH[@]}"
```

`![<idx>-<status>-<slug>](<local-path>)` 参照はこのコマンドが自動でアップロード先
URL に書き換える。参照されていない添付（無いはず）は本文末尾に追記される。

**投下失敗時の扱い**（`ATTACH` が空でない場合のみ起こり得る）:

- **非 0 exit でも stdout に投稿 URL が出ていれば投稿済みとみなす**。stderr（一部
  ファイルの添付失敗理由）をユーザに提示するだけに留め、再投稿はしない
- **投稿自体が失敗**（stdout に URL が無い。GHES 非対応・ネットワーク断等、reactive に
  検知）した場合のみ、`--attach` を外した text-only 版に切り替えて再試行する:
  ```bash
  gh pr comment <num> --body-file <report>
  # or gh issue comment <num> --body-file <report>
  ```
  レポート末尾に「画像はローカルに保存: `$EVIDENCE_DIR`」と注記し、失敗理由
  （`gh` の stderr）をユーザに提示する

**画像の上限**:

- `--attach` は 1 コマンドあたり最大 50 ファイル（gh CLI の制約）。50 枚を超えるときは
  §証跡 を分割し、2 本目以降を「証跡（続き）」として同じ PR に追加コメントする（載せない
  という選択はしない）
- GitHub のコメント本文サイズ上限（65536 文字）を超えそうな場合は、先にキャプションと
  テキスト証跡を削り、それでも超えるなら §証跡 を上と同じく別コメントへ分ける

## 重要なルール

- PR/Issue に書かれていない操作は勝手にテストしない（スコープクリープ禁止）
- FAIL を観測してもコードを修正しない（事実のみ報告、修正は作者判断）
- 環境要因（サーバエラー、ネットワーク断）でも詳細を残して FAIL とし、
  ユーザが判断できる情報を提供
- `playwright-cli` 不在時は、各項目ごとに手動手順（URL・操作・期待値）を出力する
  フォールバックモードに切り替える
- 画像は `gh --attach` でコメントに添付するだけにし、PR の作業ブランチ・デフォルトブランチ・
  既存タグには commit / push しない
