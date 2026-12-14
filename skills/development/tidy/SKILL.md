---
name: tidy
description: Tidy. 既定branchを更新し、merge済みbranch・worktree・隔離envを安全に片付けるときに使う。
argument-hint: "[--dry-run]"
---

# Tidy — origin/default を ff し、不要ローカルブランチと worktree を掃除

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

既定ブランチを同期し、直近の PR に限らずリポジトリ全体を調べる。
承認後、関連する開発サーバーと env を片付け、**worktree とローカルブランチを
両方削除する**。対象の親ディレクトリはメイン worktree 直下の
`.worktrees/` と `.claude/worktrees/`。後者はマージ済みのものに限る。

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
- env が管理するサーバーの停止は、その env の teardown に含めて明示する。
  それ以外のプロセスを直接止める場合は PID ごとに別途承認を取る
- worktree の無い env（Step 5g）も、項目ごとに承認を得たものだけ `teardown` する。worktree が
  無いことは不要の証拠にならない（PR 番号で立てた検証用の env など、使用中のものがある）
- 次は候補から先に除外し、消さない:
  - default ブランチ（`main` / `master` / その他）
  - 現在作業中の worktree
  - 未保存の作業がある worktree。削除直前に必ず clean を確認し、`--force` は使わない
  - 対象の親ディレクトリ外・ロック中・別セッションで使用中の worktree
  - `status: closed` 以外の fleet manifest（進行中 batch の状態ファイルのため）
- 5h で集めた「対象外で残っているもの」は、一覧にするだけで削除しない
- 現在の working tree が dirty なら通常実行時は承認を得て stash するか中断する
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

dirty なら `--dry-run` では stash・ff をせず調査だけ行う。通常は `AskUserQuestion` で：

- **A. stash して続行**（`git stash push -u -m "tidy autosave"`、終了時に `git stash pop`）
- **B. 中断**

detached HEAD の場合は警告し、続行可否を確認する。

#### 環境プロビジョナの検出

repo root の `CLAUDE.md` frontmatter から `env_provisioner` を読む
（契約: `references/env-contract.md`、本スキル同梱）:

- **宣言あり** — 値は repo root 相対のプロビジョナ実行可能ファイルパス。内部状態
  `provisioner: <path>` に保持し、Step 7 で worktree を削除する前に対応 env を teardown する
- **宣言なし** — `provisioner: null`。worktree を削除するだけ
- **path のファイルが存在しない** — 警告して `provisioner: null` 扱い。env は未確認と報告する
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

から `<default>` 自身を除いた一覧。

#### 5b. upstream gone なブランチ

```bash
git for-each-ref --format '%(refname:short) %(upstream:track)' refs/heads
```

の出力で `[gone]` を含む行のブランチ名を抽出。

#### 5c. 統合

`5a ∪ 5b` から default を除き、各ブランチについて：

- 5a に含まれるか（マージ済み）
- upstream gone か（マージ済みでなければ `-D` 強制削除が必要）
- 最終コミット（`git log -1 --format='%h %s (%cr)' <branch>`）
- linked worktree で checkout 中か

を集める。メイン worktree のブランチは、そこで実行中かつ default へ
切り替え可能な場合だけ、切り替えとセットで提示する。

#### 5d. worktree 削除候補

`git worktree list --porcelain -z` の全件からパス・HEAD・branch・ロックを読む。
先頭がメイン worktree。5c のブランチを checkout している linked worktree を
次の順に判定する。保留時は関連する env・プロセス・ブランチも一緒に残し、理由を示す。

1. 実パスをディレクトリ境界で照合する。対象の親ディレクトリ外、現在作業中、
   locked、detached、登録と実体が一致しないものは保留する。
   `.claude/worktrees/` では 5a に含まれないものも保留する。
2. `git -C "$path" status --porcelain --untracked-files=all` が成功し、
   出力が空なら削除候補。失敗・追跡済みファイルの変更・ステージ済みの変更は保留する。
3. 未追跡ファイルだけがある場合、以下をすべて満たせば **env 片付け後に再判定**
   として提示する。それ以外は保留する。
   - 5g で env と worktree が一意に対応し、ブランチはマージ済み。
   - 宣言されたプロビジョナの実装から、未追跡ファイルの全件がその env 用に
     生成され、`teardown` がそれらを取り除き、worktree 自体を消さないと確認できる。
     名前だけで判断せず、ファイルの中身は表示しない。

管理ファイルを手で消す・無視設定に足す・stash することはしない。

#### 5e. fleet manifest 削除候補

`.fleet/*.md` が存在する場合、各ファイルの frontmatter `status` を読む
（契約: `references/fleet-manifest-contract.md`）:

- `status: closed` → 削除候補に加える
- それ以外（`selecting` / `running` / `landing`、または frontmatter 不正）→
  削除せず、5h の「対象外で残っているもの」に出す（進行中 batch の状態ファイルを守る）

#### 5f. 残ったプロセス

プロビジョナの有無によらず、両方の親ディレクトリ配下のプロセスを探す。
実行中のシェルとその親は除く。

```bash
lsof -a -d cwd -F pn   # p<PID> と n<作業ディレクトリ> の組
```

- 作業ディレクトリを 5d の各 worktree に境界付きで照合する。
  プロビジョナの管理情報もあれば、記録された PID を実際のコマンド・パスと照合する。
  PID だけで同じプロセスと決めない。
- 削除候補の配下では env 管理のものと、個別停止が必要なものを分ける。
  別セッションのシェルや帰属不明のプロセスがあれば worktree ごと保留する。
  残す worktree のプロセスは停止候補にしない。
- すでに消えた worktree に属すると確認できるプロセスは単独の候補にする。
- 各候補に PID・コマンド（`ps -o command= -p <PID>`、秘密値は伏せる）・
  作業ディレクトリを添える。調査できなければ Step 8 に「未確認」と書く。

#### 5g. env と worktree の照合

プロビジョナがあればメイン worktree から `--dry-run` でも `"$provisioner" list` を実行し、
`ids` を **対象外も含む全 worktree** の basename と照合する。

- 同じ basename が複数あれば、`list` の結果によらず対応が曖昧な候補をすべて保留する。
- 一意に対応する env は、対象のパス・ブランチ・プロセスと一緒に提示する。
  保留・対象外なら env も残ることを示す。
- 対応のない env は「使用中かもしれない」として単独の候補にする。
  プロビジョナが別名の worktree も管理する場合は実際の対象を確認し、
  保留した worktree まで消す操作は行わない。
- `list` の失敗・不正な応答・未実装は Step 8 に「未確認」と書き、続行する
  （env-contract.md §7）。この場合、5d の未追跡ファイルは保留する。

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
- **対象の親ディレクトリ外の worktree**: メインと現在作業中のものを除き、
  マージ済み・clean でも載せる
- **一覧に無いディレクトリ**: 両方の親ディレクトリ直下のうち、
  `git worktree list` に無いもの
- **upstream の無い未マージのローカルブランチ**: `git for-each-ref` で upstream が
  空で、5a に入らず、default でも現在ブランチでもないもの
- **進行中の fleet manifest**: 5e で `closed` 以外のもの。`gh` が使えるとき、
  Issue 列の番号がすべて closed なら「対象 Issue はすべて closed」と添える。
  `status` が正本なので、これは参考表示で、削除候補にはしない

サイズは `du -sk <path>` で測る（ブランチは worktree があるときだけ）。
測れないものはサイズを `-` とする。

### Step 6: 提示と承認

5a〜5h をすべて調べてから、worktree とブランチを一組の削除対象として提示する。
ブランチごとに最終コミット、worktree のパスと容量、
teardown する env の ID、停止するサーバー、失われるデータと復元可否をまとめて示す。
保留と削除候補を分ける。例：

```
マージ済み  feat/foo  a1b2c3d
  env tackle-123-foo のサーバーを停止し、専用 DB を削除
  管理ファイルのみのため、env 片付け後に clean を再確認
  .claude/worktrees/tackle-123-foo（1.2 GiB）とローカルブランチ feat/foo を削除
  ブランチは git branch feat/foo a1b2c3d で復元可能。DB は復元不可
```

`--dry-run` は実行予定のコマンドと再判定条件を示し、承認を取らず Step 8 へ進む。
通常は `AskUserQuestion` で次を確認する。

- 削除候補と明示した付随操作について「すべて」「マージ済みのみ」「個別」「何もしない」。
  `-D` は必ずブランチごとに追加承認を取る。
- 5f で直接停止するプロセスと、5g の単独の env はそれぞれ個別に承認を取る。
  停止を見送ったプロセスに関係する worktree と env は保留する。

### Step 7: 削除実行

承認された候補ごとに次を順に実行する。途中で保留したらその候補の後続操作を
行わず、ほかの候補を続ける。各操作の成否を記録する。

1. 5a〜5g を再確認し、承認時から対象・HEAD・変更内容・使用状況が変わっていたら
   保留する。現在ブランチを削除する場合は先に `git switch <default>` し、
   失敗したら保留する。メイン worktree 自体は削除しない。
2. 直接停止を承認されたプロセスは PID・コマンド・作業ディレクトリを再照合し、
   `kill <PID>` で停止を確認する。終了しなければ保留し、`kill -9` はしない。
3. プロビジョナと削除対象の linked worktree があれば、その basename を ID にして、
   メイン worktree から `"$provisioner" teardown "$id"` を実行する。
   単独承認の env も承認した ID で同様に処理する。管理下のサーバーは
   プロビジョナに停止させる。終了後に `"$provisioner" list` を再実行し、
   teardown 失敗または ID 残存なら `BLOCKED[ENV]` として保留する。
   `list` 自体の失敗は 5g と同じ扱い。
4. 5f を再実行し、対象プロセスの残存・再起動があれば保留する。
   linked worktree の登録・HEAD・ロックと 5d の status を再確認し、
   **成功かつ出力が空**の場合だけ `git worktree remove "$path"` を実行する。
   管理ファイルが残っている場合や remove 失敗時はブランチも保留する。
5. ブランチの先端が承認時と同じで、どこでも checkout されていないことを確認する。
   マージ済みなら `git branch -d -- "$branch_name"`、未マージかつ upstream gone で
   個別承認済みなら `git branch -D -- "$branch_name"` を使う。
   `-d` が失敗しても自動で `-D` に切り替えない。

承認済みの fleet manifest（Step 5e）は `closed` を再確認して `rm` で削除する。`.fleet/` が空になっても
ディレクトリ自体は残してよい。

最後に 5f・5g を再実行し、承認した各組について次の両方を確認する。

- worktree の実体が消え、`git worktree list --porcelain -z` に登録がない
- `git show-ref --verify --quiet "refs/heads/$branch_name"` が終了コード 1（参照なし）を返す

片方でも残っていれば「一部完了」とし、残存・未確認の項目と理由を報告する。
作業ディレクトリが clean というだけで削除完了としない。

### Step 8: レポート

```
# tidy Report
Default: <default> (ff: <updated|already up-to-date|diverged-skipped>)
Pruned remote refs: <N>
Pruned worktree metadata: <yes|no>
env_provisioner: <path or none>

## Deleted
- process 12345 (npm run dev, cwd: .claude/worktrees/tackle-123-foo)
- env: tackle-123-foo (teardown)
- env: 57 (worktree なし、teardown)
- .claude/worktrees/tackle-123-foo (worktree for feat/foo)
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
| 対象外の worktree | ../scratch-y (merged, clean) | 対象の親ディレクトリ外 | 1.4GB |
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

- Step 7 で切り替え、元のブランチが残存していれば `git switch <original>` で戻す
  （削除済みなら default のまま）
- Step 1 で stash した場合は `git stash pop` を試みる（コンフリクトしたらユーザに知らせて中断）
