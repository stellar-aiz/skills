---
name: tidy
description: Tidy. 既定branchを更新し、merge済みbranch・worktree・隔離envを安全に片付けるときに使う。
argument-hint: "[--dry-run]"
---

# Tidy — origin/default を ff し、不要ローカルブランチと worktree を掃除

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

ローカルの git 状態を「`origin` の真実」に合わせて同期し、
マージ済み・upstream gone なローカルブランチと、それらに紐づく
`.worktrees/` 配下の clean な worktree を安全に削除する。

## 依存

- **契約**（いずれも本スキル同梱）:
  - `references/interaction-contract.md` — BLOCKED 報告（STATE: dirty / divergence、
    ENV: teardown 失敗、CONSENT: -D 強制削除）と承認ゲート（計画: 候補提示 /
    実行: 削除実行）の標準形
  - `references/env-contract.md` — env プロビジョナ契約。Step 7 で worktree 削除前に
    `teardown <id>` を呼ぶ手順は §9.2.3 を参照。Step 5g で `list` を呼ぶ（§2）
  - `references/fleet-manifest-contract.md` — fleet manifest（`.fleet/` 配下の
    run-scoped 状態ファイル）の status 定義。Step 5e で `closed` のものだけを
    削除候補にする

## 前提

本スキルは削除を伴う。次の規則は手順のどこでも守る。

- ユーザが承認したブランチ・worktree・fleet manifest だけを消す。`-D` 強制削除は項目ごとに
  承認を取る（一括承認しない）
- 残ったプロセス（Step 5f）は、項目ごとに承認を得たものだけ止める。branch / worktree の削除
  承認とは別に取り、`--dry-run` では止めない
- worktree の無い env（Step 5g）も、項目ごとに承認を得たものだけ `teardown` する。worktree が
  無いことは不要の証拠にならない（PR 番号で立てた検証用の env など、使用中のものがある）
- 次は候補から先に除外し、消さない:
  - default ブランチ（`main` / `master` / その他）
  - 現在作業中の worktree
  - dirty な worktree（`git worktree remove --force` を使わない。未保存の作業を失うため）。保留として報告する
  - `.worktrees/` 外の worktree（別用途の作業領域のため）
  - `status: closed` 以外の fleet manifest（進行中 batch の状態ファイルのため）
- 5h で集めた「対象外で残っているもの」は、一覧にするだけで削除しない
- working tree が dirty なら commit せず、ユーザの承認を得て stash するか中断する
- ff できない（divergence）default は更新せず（rebase / merge もしない）、その事実を報告して掃除フェーズへ進む
- 削除順は env teardown → worktree → ブランチ（checkout 中ブランチの削除エラーを避けるため）。
  teardown に失敗したら worktree とブランチも保留する（env-contract.md §9.2.3）
- 現在ブランチを削除するときは先に default に switch する（detached HEAD を作らない）
- ブランチ以外の git 状態とファイル（コード・Test Plan・仕様書類）は変えない。リモートブランチ
  （`origin/*`）は削除しない（ローカル ref の prune のみ）
- `--dry-run` 時は ff と prune 以外の副作用を起こさない。ユーザが見て判断できるよう、
  実行予定のコマンドを一覧で残す

## ワークフロー

### Step 0: 引数解析

`$ARGUMENTS` を解析する：

- `--dry-run` → 削除候補を提示するが実削除しない（ff と prune は実行する）
- それ以外のトークンは無視（将来拡張用）

内部状態 `dry_run: bool` を保持。

### Step 1: 前提チェック

**最初に**（stash を含む、状態を変える操作より前に）、bash ブロックを実行できるか確かめる
（Windows は Git Bash。`references/interaction-contract.md` §6）。使えなければ
`BLOCKED[ENV]` で止まり、何も変更しない。

次を並列で実行：

- `git rev-parse --is-inside-work-tree` で git repo か確認
- `git status --porcelain` で working tree の clean / dirty を判定
- `git rev-parse --abbrev-ref HEAD` で現在ブランチを取得（detached HEAD なら `HEAD` が返る）
- `git rev-parse --show-toplevel` で現在作業中の worktree root を取得

dirty なら `AskUserQuestion` で：

- **A. stash して続行**（`git stash push -u -m "tidy autosave"`、終了時に `git stash pop`）
- **B. 中断**

detached HEAD の場合は警告し、続行可否を確認する。

#### 環境プロビジョナの検出

repo root の `CLAUDE.md` frontmatter から `env_provisioner` を読む
（契約: `references/env-contract.md`、本スキル同梱）:

- **宣言あり** — 値は repo root 相対のプロビジョナ実行可能ファイルパス。内部状態
  `provisioner: <path>` に保持し、Step 7 で worktree を削除する前に対応 env を teardown する
- **宣言なし** — `provisioner: null`。worktree を削除するだけ
- **path のファイルが存在しない** — 警告を出して `provisioner: null` 扱い（片付ける対象が無い）
- **path のファイルはあるが実行不可**（`[ -x <path> ]` が偽など） — `BLOCKED[ENV]` で止まり、
  worktree もブランチも削除しない。stash 済みなら終了時と同じく `git stash pop` で戻してから止まる。
  Remediation に直し方（実行権限の付与、Windows は Git Bash から呼ぶ）を添える

### Step 2: デフォルトブランチ検出

優先順位：

1. `git symbolic-ref --short refs/remotes/origin/HEAD`（例: `origin/main`）の suffix
2. ローカルに `main` があれば `main`
3. ローカルに `master` があれば `master`
4. それでも不明なら `AskUserQuestion` でユーザに指定させる

`origin/HEAD` が未設定な場合は `git remote set-head origin --auto` を一度試みる。

内部状態 `default_branch` を保持。

### Step 3: fetch --prune と worktree prune

```bash
git fetch --prune origin
git worktree prune
```

これにより削除済み remote ブランチに対応するトラッキング ref（`refs/remotes/origin/*`）が消える。
この後 `git for-each-ref` で `[gone]` 判定が正しく出るようになる。
`git worktree prune` は、実体ディレクトリが消えた linked worktree の管理情報だけを掃除する。
存在する worktree ディレクトリは、この時点では削除しない。

### Step 4: default を fast-forward

**現在 default 上にいる場合**:

```bash
git merge --ff-only origin/<default>
```

**default 以外のブランチにいる場合**（チェックアウトせず ff 更新）:

```bash
git fetch origin <default>:<default>
```

このコマンドは ff できる時だけ成功し、divergence 時は失敗する（safe）。

ff 失敗時は **default は触らず**、divergence を報告して Step 5 へ進む。

### Step 5: 削除候補の抽出

#### 5a. マージ済みローカルブランチ

```bash
git branch --merged <default> --format '%(refname:short)'
```

から `<default>` 自身と現在ブランチ（`HEAD`）を除いた一覧。

#### 5b. upstream gone なブランチ

```bash
git for-each-ref --format '%(refname:short) %(upstream:track)' refs/heads
```

の出力で `[gone]` を含む行のブランチ名を抽出。

#### 5c. 統合

`5a ∪ 5b` を最終候補とし、各ブランチについて：

- マージ済みか（`-d` で削除可能）
- upstream gone か（マージ済みでなければ `-D` 強制削除が必要）
- 最終コミット（`git log -1 --format='%h %s (%cr)' <branch>`）
- linked worktree で checkout 中か

を集めて表示用に整形する。

#### 5d. worktree 削除候補

```bash
git worktree list --porcelain
```

を解析し、各 worktree の `path` と `branch` を取得する。
最初に出る worktree の `path` を `main_worktree_root` として扱う。
`branch refs/heads/<name>` が最終ブランチ削除候補に含まれる worktree だけを対象にする。

worktree の自動削除候補にしてよいのは、以下をすべて満たすものだけ：

- path がメイン worktree 直下の `.worktrees/` 配下である
- path が現在作業中の worktree root ではない
- branch が default branch ではない
- branch が detached HEAD ではない
- `git -C <path> status --porcelain` が空で clean

dirty、detached、現在作業中、または branch が削除候補外の worktree は
削除せず、`Skipped / Kept` に理由付きで出す。`.worktrees/` 外の worktree は削除せず、
そのパスは 5h で出す（紐づくブランチは `Skipped / Kept` に「worktree が対象外」と出す）。

ブランチが linked worktree で checkout 中の場合、先に worktree を削除しないと
`git branch -d/-D` は失敗する。削除承認済みブランチに紐づく worktree が dirty 等で
保留になった場合、そのブランチ削除も保留する。

#### 5e. fleet manifest 削除候補

`.fleet/*.md` が存在する場合、各ファイルの frontmatter `status` を読む
（契約: `references/fleet-manifest-contract.md`）:

- `status: closed` → 削除候補に加える
- それ以外（`selecting` / `running` / `landing`、または frontmatter 不正）→
  削除せず、5h の「対象外で残っているもの」に出す（進行中 batch の状態ファイルを守る）

#### 5f. 残ったプロセス

dev server などが worktree を作業ディレクトリにしたまま残ると、worktree を消しても止まらない。
プロビジョナの有無によらず、作業ディレクトリが `<main_worktree_root>/.worktrees/` 配下に
あるプロセスを探す:

```bash
lsof -a -d cwd -F pn 2>/dev/null   # p<PID> と n<作業ディレクトリ> の組
```

- 5d の削除候補の worktree 配下にあるもの → その worktree に紐づけて示す
- 作業ディレクトリがもう存在しないもの（worktree が先に消えたもの）→ 単独の候補として示す
- それ以外（残す worktree 配下）→ 示さない
- `lsof` が無い・実行できない環境 → 探さなかったことを Step 8 のレポートに書く

各候補には PID・コマンド（`ps -o command= -p <PID>`）・作業ディレクトリを添える。

#### 5g. worktree の無い env

`provisioner` が null でなければ、残っている env の `<id>` をプロビジョナに聞く
（`references/env-contract.md` §2 の `list`。副作用は無いので `--dry-run` でも呼ぶ）:

```bash
"$provisioner" list     # {"ids":["57","tackle-42-login-fix"]}
```

- `ids` のうち、いまある worktree のディレクトリ名（`git worktree list` の各 path の basename）と
  一致しないもの → 候補として示す。「使用中かもしれない」と添える
- 一致するもの → 示さない（その worktree を消すときに Step 7 が teardown する）
- `list` が非 0 exit・JSON として読めない・未実装 → 止まらず、確認できなかったことを Step 8 の
  レポートに書く（env-contract.md §7）

#### 5h. 対象外で残っているものを集める

5a〜5e は「ブランチの状態」から出発するため、削除候補にならない作業跡は
視野に入らない。それらを読むだけで集める（**削除候補にも承認の対象にも加えない**）。
worktree の無い env は 5g が扱うので、ここには含めない。
種類ごとに次を探し、各項目に {種類 / パスまたはブランチ名 / 候補にならない理由 /
サイズ} を持たせる:

- **閉じた（未マージ）PR のブランチ**: `gh` が使えるときだけ、5c の候補に
  入らない各ローカルブランチ（default と現在ブランチを除く）について
  `gh pr list --head <branch> --state all --json number,state` で PR を引き、
  `CLOSED`（`MERGED` でない）のものに PR 番号を付ける。紐づく worktree があれば
  そのパスとサイズも添える。`gh` が使えない・失敗したときはこの印だけを省き、
  ほかの種類はそのまま集める
- **`.worktrees/` 外の worktree**: `git worktree list --porcelain` の全件から、
  メイン worktree と現在作業中の worktree を除き、`.worktrees/` 配下でないもの。
  マージ済み・clean でも載せる（別ツールの管理下かもしれないため、候補に上げない）
- **一覧に無い `.worktrees/` 直下のディレクトリ**: `.worktrees/` 直下のうち、
  `git worktree list` に無いもの（親リポジトリが消えた・壊れたもの）
- **upstream の無い未マージのローカルブランチ**: `git for-each-ref` で upstream が
  空で、5a に入らず、default でも現在ブランチでもないもの
- **進行中の fleet manifest**: 5e で `closed` 以外のもの。`gh` が使えるとき、
  Issue 列の番号がすべて closed なら「対象 Issue はすべて closed」と添える。
  `status` が正本なので、これは参考表示で、削除候補にはしない

サイズは `du -sk <path>` で測る（ブランチは worktree があるときだけ）。
測れないものはサイズを `-` とする。

### Step 6: 提示と承認

候補を一覧で見せる。例：

```
Default branch: main (ff-updated)

Deletion candidates:
  ✓ feat/foo            merged into main           a1b2c3d feat: foo (3 days ago)
      worktree: .worktrees/tackle-123-foo (clean, removable)
  ✓ fix/bar             merged into main           e4f5g6h fix: bar (yesterday)
  ⚠ wip/baz             upstream gone, NOT merged  i7j8k9l wip: baz (5 days ago)  ← needs -D
      worktree: .worktrees/tackle-124-baz (dirty, kept)
```

`AskUserQuestion` で：

- **A. すべて削除**（clean な紐づき worktree を先に削除し、`-d` で済むものは `-d`、`-D` 必要なものは個別に再確認）
- **B. マージ済みのみ削除**（`-D` が必要なものは保留）
- **C. 個別に選ぶ**（各ブランチごとに Yes/No）
- **D. 何もしない**

5f のプロセス候補があれば、続けて項目ごとに「止めるか」を `AskUserQuestion` で取る
（`CONSENT`。一括承認しない）。

5g の env 候補があれば、同じく項目ごとに「片付けるか」を `AskUserQuestion` で取る
（`CONSENT`。一括承認しない）。選択肢には「使用中かもしれない」ことを書く。

`dry_run: true` の場合は承認を取らずスキップし、Step 8 のレポートへ。

### Step 7: 削除実行

承認されたプロセス（5f）を先に止める（`kill <PID>`。終了しなければ報告し、`kill -9` は
しない）。紐づく worktree の削除はその後に行う。

承認された候補を **一括 for ループで** 順に処理する（個別 bash invocation に分けない —
`continue` がループ外になる）:

```bash
for cand in "${approved_candidates[@]}"; do
  worktree_path="${cand_worktree[$cand]}"   # 候補の worktree path
  branch_name="${cand_branch[$cand]}"

  # 削除対象ブランチに紐づく clean な worktree
  # provisioner 宣言時は worktree 削除の前に対応 env を teardown する
  # （持続モードの GC 責任、env-contract.md §9.2.3）
  if [ -n "$provisioner" ] && [ -n "$worktree_path" ]; then
    WORKTREE_BASENAME=$(basename "$worktree_path")
    if ! "$provisioner" teardown "$WORKTREE_BASENAME"; then
      # interaction-contract.md §1.2 形式の BLOCKED[ENV] を記録、Step 8 のレポートで surface
      blocked+=("⛔ BLOCKED[ENV] teardown failed for ${WORKTREE_BASENAME}
  Context: tidying merged worktree ${worktree_path}
  Cause:   \"$provisioner\" teardown \"${WORKTREE_BASENAME}\" exited non-zero
  Remediation: provisioner の状態を確認し、手動で teardown を完了させてから本スキルを再実行
  Rollback: なし（worktree / branch とも未削除のまま保留される）")
      # この候補は SKIP 扱い、対応する branch 削除も保留して次の候補へ
      continue
    fi
  fi

  [ -n "$worktree_path" ] && git worktree remove "$worktree_path"

  # マージ済み
  git branch -d "$branch_name"

  # upstream gone かつ未マージ → 個別に再確認してから
  git branch -D "$branch_name"
done
```

削除直前に「現在ブランチが削除対象に含まれる」場合は先に default に switch する：

```bash
git switch <default>
```

順序は **env teardown → worktree 削除 → ブランチ削除**（env-contract.md §9.2.3）。
削除対象ブランチが worktree で checkout 中かつ、その worktree を削除できなかった場合は、
そのブランチ削除も失敗扱いではなく保留扱いにする。

承認された env（5g）は、ループの後に `"$provisioner" teardown <id>` で片付ける。終わったら
`"$provisioner" list` を呼び直し、片付けたはずの `<id>` がまだ `ids` にあれば、片付けに失敗した
ものとして Step 8 のレポートに書く（`teardown` が終了コード 0 でも、残っていれば失敗として扱う）。

承認済みの fleet manifest（Step 5e）は `rm` で削除する。`.fleet/` が空になっても
ディレクトリ自体は残してよい。

各削除の成否（env teardown の成否を含む）を記録する。

### Step 8: レポート

```
# tidy Report
Default: <default> (ff: <updated|already up-to-date|diverged-skipped>)
Pruned remote refs: <N>
Pruned worktree metadata: <yes|no>
env_provisioner: <path or none>

## Deleted
- process 12345 (npm run dev, cwd: .worktrees/tackle-123-foo)
- env: tackle-123-foo (teardown)
- env: 57 (worktree なし、teardown)
- .worktrees/tackle-123-foo (worktree for feat/foo)
- feat/foo (merged)
- fix/bar (merged)
- .fleet/20260713-sns-batch.md (manifest, closed)

## Skipped / Kept
- wip/baz (upstream gone, force delete declined)
- process 23456 (cwd: .worktrees/tackle-120-old — 消えた worktree、停止を見送り)
- .worktrees/tackle-124-baz (dirty)
- env: tackle-125-zap (teardown failed — worktree / branch も保留)
- env: 58 (worktree なし、片付けを見送り)
- env: 59 (worktree なし、teardown したが list に残っている)

## 対象外で残っているもの（tidy は何も消していない）
| 種類 | 対象 | 候補にならない理由 | サイズ |
|---|---|---|---|
| 閉じた（未マージ）PR | .worktrees/tackle-90-x (feat/x, PR #90) | リモートブランチが残り、マージ済みでも upstream gone でもない | 2.1GB |
| `.worktrees/` 外の worktree | ../scratch-y (merged, clean) | `.worktrees/` 外は消さない決まり | 1.4GB |
| 一覧に無いディレクトリ | .worktrees/old-z | worktree 一覧に無い | 300MB |
| upstream の無いブランチ | backup/foo | upstream が無く、マージ済みでもない | - |
| 進行中の manifest | .fleet/20260901-a.md (landing、対象 Issue はすべて closed) | `closed` 以外は消さない | 4KB |

## Notes
- Process scan: <done|skipped (lsof なし)>
- Env list: <done|not checked (list が失敗 / 未実装)|n/a (env_provisioner なし)>
- Restored stash: <yes|no>
- Switched back to: <original branch | default>
```

「対象外で残っているもの」は 5h で 1 件以上集まったときだけ出す。無ければ節ごと出さない。
dry-run でも出す。この節の項目は、承認なしにも承認ありにも消さない
（消すかどうかは利用者が別途決める）。

dry-run 時はヘッダに `[DRY RUN]` を付け、「Deleted」を「Would delete」に置き換える。

### Step 9: クリーンアップ

- Step 1 で stash した場合は `git stash pop` を試みる（コンフリクトしたらユーザに知らせて中断）
- 元のブランチが残存していれば `git switch <original>` で戻す（削除済みなら default のまま）
