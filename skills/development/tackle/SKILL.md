---
name: tackle
description: Tackle. 受け入れ条件が確定した単一Issueを実装・検証し、PRを作るときに使う。
argument-hint: "<Issue番号> [--codex]"
---

# Tackle — GitHub Issue を実装・検証して PR を作る

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

Issue の受け入れ条件を満たす最小の変更を worktree で実装し、タグどおりに検証して、PR を出す。
人の承認ゲートは 2 つ（修正計画、PR 作成前の diff）。止まるのは BLOCKED のときだけ。

## 同梱の参照

- `references/pr-body.ja.md` / `references/pr-body.en.md` — PR 本文の完全形。節の構成と書き方は
  こちらが正
- `references/interaction-contract.md` — BLOCKED 報告（Context / Cause / Remediation / Rollback）と
  承認ゲートの形。計画の「設計判断の根拠」は §2.4「判断を説明する言葉」で書く（読み手は決裁者）
- `references/env-contract.md` — env プロビジョナの契約。宣言がある repo の手順は §9.2
- `references/codex-lane.md` と `references/codex-{plan,completion}.schema.json` — `--codex` のときだけ

## 起動と設定

- Issue は `gh issue view {number} --json title,body,labels,assignees` で取る
- repo root `CLAUDE.md` の frontmatter を 1 度読む
  - `project_common_language`（`ja` | `en`、未宣言は `ja`）で PR 本文の言語を決める。
    タグ記法と BLOCKED 見出しは言語によらず英語
  - `env_provisioner` があれば、その実行ファイルを provisioner として使う。宣言はあるのに
    ファイルが無い・実行できないときは、警告して provisioner なしとして進む
- `--codex` があれば `references/codex-lane.md` §2 の capability detection を行う。満たなければ
  `BLOCKED[ENV]` で止まり、通常モードに黙って落とさない。codex lane で替わるのは労働の
  実行先だけで、段取りとゲートは同じ。調査と計画は phase A、実装から品質パスまでは phase B、
  PR 作成は phase C に出す。各 phase はドライバ subagent 経由で起動する（codex-lane §4）

## 受け入れ条件を読む

`## 受け入れ条件`（en は `## Acceptance Criteria`）の `### 検証項目` にある `- [ ]` 行を集める。
古い Issue は `## Test Plan` / `## テスト計画` / `## 受け入れ基準` の直下にある。各項目には
検証方法タグが 1 つ（`[UI]` / `[BUILD]` / `[LOGIC]` / `[MANUAL]`）と、任意で安全性タグ
（`[MUTATING]` / `[SIDE-EFFECT]`）が付く。タグが無い項目は、UI 操作の動詞があれば `[UI]`、
データを書き換える動詞があれば `[MUTATING]` とみなす。受け入れ条件がどこにも無ければ、
Issue から推定した案をユーザに見せて確認する。

## 調査と修正計画（計画ゲート）

コードベースを調べ、`CLAUDE.md` と `knowledge/` の仕様・スタイルガイドに沿った方針を立てる。
subagent を使う場合は model を明示する。キーワード grep と関連ファイルの特定は `haiku`、
データフロー（操作 → API → DB）の追跡は `sonnet`。明示しないと main-loop model を継承する。
codex lane では、この調査と計画を phase A に出し、`codex-plan.schema.json` で受ける。

着手前に、変更するファイル、各ファイルの変更の概要、設計判断の根拠、タグ付きの受け入れ条件を
示し、承認を得る。このゲートは lane によらず人が通す。

## worktree と開発環境

作業は必ず worktree で行い、`git checkout` でブランチを切り替えない。

```bash
git fetch origin main
BRANCH="{prefix}/{number}-{summary}"            # prefix: feat / fix / chore / refactor
WORKTREE_DIR_BASENAME="tackle-{number}-{summary}"  # summary: タイトルの英語ケバブケース 3-5 語
WORKTREE_PATH=".worktrees/${WORKTREE_DIR_BASENAME}"
git worktree add "$WORKTREE_PATH" -b "$BRANCH" origin/main
```

`$WORKTREE_DIR_BASENAME` は env の `<id>` と evidence の置き場所に使う。

**provisioner あり**: コードを書き始める前に、env-contract §9.2 に従って env を立てる。依存の
インストールも provision に任せる。

```bash
"$provisioner" provision "$WORKTREE_DIR_BASENAME"
```

返ってきた `endpoints` / `accounts` / `fixtures` を保持し、endpoints の URL と account を
ユーザに示す。コーディング中の確認も `[UI]` 検証もこの env で行い、後の `/uat` も同じ `<id>` で
使う。`ready:false`・非 0 exit・解析できない出力は `BLOCKED[ENV]` にし、`diagnostics` を
添える。静的 URL に切り替えたり、別 port を探したりしない
（隔離を前提にした repo で共有 env を叩くと誤検証になる）。

**provisioner なし**: lockfile / マニフェストからスタックを判断して依存を入れる（不要な repo では
省く）。`[UI]` 検証に実行中のアプリが要るときだけ、repo の起動方法で dev server をメインと
重ならない port で立てる。このとき DB などを兄弟 worktree と共有しうる。立てたら PID を控え、
立て直す前と、タグ別検証（品質パス後の再検証を含む）が終わったとき・`BLOCKED` で止まるときに
止める。続く `/uat` はこの dev server を使わないので、残さない。

codex lane では、worktree と env を用意してから phase B に出す。phase B には承認済みの計画 JSON
を丸ごと埋め、`gh pr create` の手前で止めさせ、返答は `codex-completion.schema.json` で受ける
（stdout はパースしない）。以下の実装・commit・検証・品質パスは phase B の prompt に先貼りする
契約として読む。

## 実装・commit・検証

実装は Issue を満たす最もシンプルなものにする。性能・スコープ・依存・テストで近道をした箇所には、
その場に 1 行 `// stellar:debt(<軸>) <現状の前提>。upgrade: <解消先>` を残す（軸は `perf` /
`scope` / `dep` / `test`）。security・validation・既存契約の充足では
近道をしない。

commit は `git add <file>...` と `git commit` を直接使い、メッセージは `git log --oneline -10` の
スタイルに合わせる。

受け入れ条件の各項目をタグどおりに検証する。

| タグ | 検証 |
|---|---|
| `[UI]` | env（provisioner なしなら dev server）で Playwright を使い、操作・DOM 検査・screenshot |
| `[BUILD]` | repo のビルド / コンパイルコマンドが通る |
| `[LOGIC]` | テストを実行するか API を呼び、期待値と比べる |
| `[MANUAL]` | Playwright で screenshot を撮り、判断はレビュアーに委ねる |

`[MUTATING]` は隔離 env で実行する。provisioner なしの dev server で実行するときは、DB を兄弟
worktree と共有しうることをユーザに伝える。共有 stg / prod では実行しない。`[SIDE-EFFECT]` は
自動で実行せず `[MANUAL]` として扱う。

evidence は `/uat` と同じ場所・名前にする。

```bash
EVIDENCE_DIR="/tmp/uat-${repo_slug}-${WORKTREE_DIR_BASENAME}-$(date +%Y%m%d-%H%M%S)/screenshots"
mkdir -p "$EVIDENCE_DIR"   # repo_slug は <owner>__<repo>
```

screenshot は `[UI]` / `[MANUAL]` の項目ごとに `<idx>-<status>-<slug>.png`、FAIL なら
`<idx>-FAIL-<slug>-error.png` も残す。PR 本文では `![<idx>-<status>-<slug>](<local-path>)` の
画像記法で参照する（PR 作成時の `--attach` が URL に置き換える）。

検証が落ちたら PR を作らず、原因を直して commit し直し、再検証する。3 回で直らなければ
`BLOCKED[STATE]` にする。

## 品質パス

タグ別検証が通ったら、diff を見せる前に必ず品質パスを通す。見直す観点は、重複の共通化、過剰な
抽象化や不要な複雑さ、効率の悪い実装、レイヤ違反や責務の混在の 4 つ。やり方は次のどちらかに限る。

- **自分で通読する**: diff を読み、4 観点で見直して直す
- **新しい agent に見てもらう**: 会話を引き継がない新しい subagent を起動し（今の会話を複製する
  fork は使わない）、渡すのは diff と 4 観点だけにする。返させるのはテキストの指摘だけで、
  指摘を適用するのは自分。fork は Issue を PR まで進めるという任務ごと引き継ぐので、レビューの
  つもりで起動しても commit・push・PR 作成まで進めうる

品質パスで diff が変わったら、タグ別検証をやり直す。

省略してよいのは、変更が docs のみ（実行コードを含まない）か、生成ファイルのみ（sync などが
機械的に複製したもの）のときだけ。省略したら理由を PR 本文の `## 方針` に書く。

## diff の確認（公開ゲート）

PR を作る前に `git diff main...HEAD` と検証結果を示し、承認を得る。codex lane では completion
JSON も併せて示すが、自己申告を鵜呑みにしない。`files_changed` が `$WORKTREE_PATH` 配下にあるか、
`quality_pass.executed` が false なら `skip_reason` が上の 2 条件に当たるかを確かめる。
`degraded[]` の労働は自分で引き取ってからゲートに掛ける。

## PR 作成

PR を作る直前には、毎回、同じ branch の open な PR が無いかを確かめる（1 Issue = 1 PR）。通常の
作成、`--attach` が失敗したあとの作り直し、codex lane で PR を作る phase、Codex の失敗を自分が
引き取って作る場合のどれでも同じ。

```bash
EXISTING_PR=$(gh pr list --head "$BRANCH" --state open --json url -q '.[0].url')
```

`$EXISTING_PR` があれば新しく作らない。branch を push してその PR を更新し、その URL を以降の
報告に使う。closed / merged の PR は条件にしない。codex lane では、この確認を PR を作る phase の
prompt に載せ（codex-lane §5）、既存の PR を使ったときは completion JSON の `pr` を
`created: false` とし、`number` / `url` に既存の PR を、`sections` に既存 PR の本文の見出しを
入れて返させる。

本文は解決した言語の `references/pr-body.{lang}.md` に従い、冒頭に `Closes #{number}` を置く。
要約から始め、template の各項目を順に書く（要約は Issue の転記ではなく、この PR の変更を書く）。
`## 受入条件` は Issue の `### 検証項目` の全項目を写す（下限）。検証済みは `- [x]` にして evidence
の画像を添え、未検証は `- [ ]` のまま残す。実装中に気づいた確認項目は PR 側にだけ足す（Issue は
変えない）。codex lane では PR 作成を phase C に出し、prompt に completion JSON と pr-body の
固定見出しをそのまま埋める。返ってきたら `gh pr view --json body` で見出しを照合する。

screenshot が 1 枚以上あるときだけ、`--attach` が使える gh かを確かめる。

```bash
shopt -s nullglob; PNGS=("$EVIDENCE_DIR"/*.png); shopt -u nullglob
if [ ${#PNGS[@]} -gt 0 ]; then
  GH_VER=$(gh --version | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
  printf '%s\n%s\n' "2.99.0" "$GH_VER" | sort -V -C || : # BLOCKED[ENV]（gh を 2.99.0 以上に）
fi
```

```bash
cd "$WORKTREE_PATH" && git push -u origin HEAD
ATTACH=(); for f in "${PNGS[@]}"; do ATTACH+=(--attach "$f#$(basename "$f" .png)"); done
gh pr create --title "{type}({scope}): {説明}" --body-file /tmp/pr-{number}-body.md "${ATTACH[@]}"
```

`--attach` は 1 コマンド 50 ファイルまで。非 0 exit でも stdout に PR の URL があれば作成済みと
みなし、stderr を示すだけにする（作り直さない）。URL が無いときだけ、上の確認をやり直してから
`--attach` を外して作り直し、
`## 受入条件` の末尾に「画像はローカルに保存: `$EVIDENCE_DIR`」と書いて、失敗理由を示す。

## 完了

PR の URL を返す。worktree と provisioner の env は消さない（持続モード、env-contract §5.1）。
続く `/uat` が同じ worktree と env で検証し、merge 後の片付けは `/tidy` が行う。worktree のパスと env の id も添える。
codex lane では、codex-lane §8 の白状（phase ごとの engine / 実行 model、
ドライバの model、差戻し回数、自分が引き取った
労働）を完了報告に付ける。

provisioner のある repo で `[UI]` 検証に特定のデータが要るなら、fixture をコードとして足す。その
PR で seed の仕組みに名前付き fixture を追加し、`### 検証方針` に `fixture: <name>` と書く（env-contract
の `fixtures`）。手でデータを作らない。
