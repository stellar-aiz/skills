# codex lane 契約 — 労働層を `codex exec` に出す共有 interface

`--codex` フラグを持つ駅（`/tackle`・`/dispatch`）が共有する委譲 lane の契約。
**労働だけを Codex CLI に出し、判断は呼び出し側に残す。**

lane の形は両駅で同一で、**違うのは承認者だけ**:

| 駅 | phase 境界の承認者 |
|---|---|
| `/tackle --codex` | **人**（既存の計画ゲート / 公開ゲートがそのまま phase 境界になる） |
| `/dispatch --codex` | **main loop の自律レビュー**（tackle の計画承認・diff 承認を main loop が受け入れ条件に照らして代行する） |

## 1. 不変条件 — 交換してよい層・してはならない層

| 層 | 交換 |
|---|---|
| **判断**（計画承認 / diff 検証 / BLOCKED 判定 / 仮解釈の採用 / report 作成） | **禁止**。常に呼び出し側 |
| 調査・実装・検証・PR 作成 | 可。`--codex` で `codex exec` に出す |

判断層を交換しない理由は思想ではなく責任の所在にある。人ゲートを省いた対価は
report での白状であり、**report を書く主体を交換すると白状の主体が消える**。

対象は **tackle 相当の労働（調査・実装・検証・PR 作成）のみ**。uat は対象外とする。
§7 の `ui-verification` 劣化ではブラウザ操作を Claude 側が引き取るため、
UI 検証を中心とする uat は Claude 側に残す。

## 2. capability detection — 満たさなければ fail-fast

`--codex` は**ユーザの明示指定**なので、劣化させず停止して理由を返す
（暗黙フォールバックは「codex に出したつもりが出ていない」を生み、quota 分散の
目的が静かに自壊するため）:

```bash
codex --version >/dev/null 2>&1 || exit 1                    # CLI 不在
codex exec --help 2>&1 | grep -q -- '--output-schema' || exit 1   # 版が古い
```

いずれか失敗 → `BLOCKED[ENV]`（`interaction-contract.md` §1.2 の 4 セクション）。
認証切れは phase A の失敗として surface するので事前検査しない。

## 3. phase 構造 — resume は使わない

```
phase A  codex exec -s read-only        調査 → 構造化計画
         ── 計画ゲート（呼び出し側。人 or main loop）──
phase B  codex exec -s workspace-write  実装 → commit → 検証 → 品質パス
         ── 公開ゲート（呼び出し側。人 or main loop）──
phase C  codex exec -s workspace-write  evidence upload → PR 作成
         ── 検収（呼び出し側）──
```

**phase B / C の境界は駅の公開ゲートに一致させる。** `/tackle` の公開ゲート（PR 作成前の diff 承認）を lane が飛び越えては
ならないため、phase B は `gh pr create` の手前で止める。

**公開ゲートが自動通過する駅（`/dispatch`）では C を B に畳んでよい。**
`/dispatch` の自律ポリシーは tackle の diff 承認を main loop の自律レビューで
代行すると宣言済みなので、人に見せる中断点が存在しない。畳んだ場合も
completion schema の内容は変わらない（`pr.created` が true になるだけ）。

**`codex exec resume` は使わない。** `resume` は `-C/--cd` も
`-s/--sandbox` も受け付けず、(1) phase A は repo root・phase B は worktree で
cwd が異なる (2) read-only → workspace-write のサンドボックス昇格ができない、
の 2 点で構造的に噛み合わない。phase B は**新規セッション**として起こし、
承認済み計画 JSON を prompt に埋めて文脈を渡す。

再調査のコストは codex 側の pool で払われるので、quota 分散の観点では損にならない。
将来 `resume` が `--cd` / `--sandbox` を受けるようになっても、cwd が変わる以上
この設計を戻す理由にはならない。

### worktree と env は呼び出し側が作る

phase B は `-C <worktree>` を要するため、**worktree 作成と `env_provisioner provision`（`/tackle` §worktree と開発環境）は phase B の前に呼び出し側が済ませる**。
これは scope の縮小ではなく `-C` に渡す path が先に要るという機械的必然。
provision の `endpoints` / `accounts` / `fixtures` は phase B の prompt に埋める。

## 4. 起動コマンド契約

### ドライバ subagent

呼び出し側は **各 phase・差戻し後の再実行ごと**に Agent tool で
**`model: haiku` を明示したドライバ subagent** を 1 つ起動する。
`/tackle` は A / B / C ごと、C を B に畳む `/dispatch` は A / B+C ごとに起動する。

- ドライバの責務は、渡された prompt の配置、下記 `codex exec` の実行、
  `-o` の JSON とログの受け渡しのみ。書けるのは指定された `$RUN_DIR` の
  実行用 prompt・出力・ログだけで、**repo / worktree の作業ファイル編集、
  直接の git 操作・gh 操作は禁止**する。
- Codex 自身による phase B / C の編集・git・gh は、既存の権限内で行う。
  ドライバが失敗時に作業を代行してはならない。
- ドライバは `codex exec` を Bash tool の **`run_in_background: true`** で起動し、
  完了通知を待ってから終了コードを読む。**foreground で実行しない** — Bash tool は
  既定 2 分・最大 10 分で打ち切るが、phase B は小さな変更でも数分かかる。
  subagent にも完了通知は届く。
  通知を受け損ねた場合は、Bash（`timeout: 600000`）の until ループで
  `$RUN_DIR/phase-{a,b,c}.exit` の出現を待つ。
- ドライバは成功・失敗とも、終了コード、`-o` のパス、JSONL / stderr のパスと
  ログ末尾を返す。呼び出し側が §6 で検収し、判断する。

### 呼び出し側の事前準備

呼び出し側が `$RUN_DIR`（`.codex-lane/{issue番号}/`）を作り、
共通 git ディレクトリの `info/exclude` に `.codex-lane/` を登録する。
`.gitignore` は編集しない。phase B / C の前に呼び出し側が次を実行する:

```bash
GIT_DIR=$(git -C "$WORKTREE" rev-parse --path-format=absolute --git-common-dir)
```

呼び出し側は必要な絶対パス・`MODEL`・`GIT_DIR` と §5 の prompt をドライバへ渡す。
各起動前（再実行を含む）に、その phase の既存 `-o` ファイル・ログ・`.exit` を退避または
除去し、古い成功結果を検収しないようにする（除去は `"${RUN_DIR:?}"/…` の形で書く。
未定義変数が `/` に展開されうる `rm` は Claude Code の安全検査に拒否される）。
以下はドライバが該当 phase だけを実行する例。
stdout は phase 別 JSONL、stderr は別ログに保存し、終了コードは `.exit` ファイルに残す。

```bash
# ---- phase A: 調査と計画（read-only。副作用ゼロで差戻しを往復できる）----
codex exec -C "$REPO_ROOT" -s read-only \
  -m "$MODEL" --json \
  --output-schema "$SKILL_REF/codex-plan.schema.json" \
  -o "$RUN_DIR/plan.json" - < "$RUN_DIR/prompt-a.md" \
  > "$RUN_DIR/phase-a.jsonl" 2> "$RUN_DIR/phase-a.stderr.log"
echo $? > "$RUN_DIR/phase-a.exit"

# ---- phase B: 実装から品質パスまで（worktree 内。gh のため network 解禁）----
#      GIT_DIR は呼び出し側から受け取る（下の「git が書けない罠」を参照）
codex exec -C "$WORKTREE" -s workspace-write \
  -c sandbox_workspace_write.network_access=true \
  -c "sandbox_workspace_write.writable_roots=[\"$GIT_DIR\"]" \
  -m "$MODEL" --json \
  --output-schema "$SKILL_REF/codex-completion.schema.json" \
  -o "$RUN_DIR/completion.json" - < "$RUN_DIR/prompt-b.md" \
  > "$RUN_DIR/phase-b.jsonl" 2> "$RUN_DIR/phase-b.stderr.log"
echo $? > "$RUN_DIR/phase-b.exit"

# ---- phase C: evidence upload と PR 作成（公開ゲート通過後）----
#      /dispatch は B に畳むのでこの呼び出しを行わない
codex exec -C "$WORKTREE" -s workspace-write \
  -c sandbox_workspace_write.network_access=true \
  -c "sandbox_workspace_write.writable_roots=[\"$GIT_DIR\"]" \
  -m "$MODEL" --json \
  --output-schema "$SKILL_REF/codex-completion.schema.json" \
  -o "$RUN_DIR/completion-pr.json" - < "$RUN_DIR/prompt-c.md" \
  > "$RUN_DIR/phase-c.jsonl" 2> "$RUN_DIR/phase-c.stderr.log"
echo $? > "$RUN_DIR/phase-c.exit"
```

### git が書けない罠（`writable_roots` を外さないこと）

`-s workspace-write` は cwd 配下のファイルを書けるが、**`.git/` への書き込みは拒否する**。
外すと phase B は実装まで進んだうえで `git commit` だけが
`fatal: Unable to create .../.git/index.lock: Operation not permitted` で落ちる
（ファイル編集は成功しているので、症状が「実装できたのに commit できない」に
なり原因が見えにくい）。

`writable_roots` に渡すのは **worktree の `.git` ではなく本体 repo の `.git` ディレクトリ**。
worktree の `.git` はファイルで、実体は `<repo>/.git/worktrees/<name>` にあるため、
worktree 配下だけを開けても commit は通らない。`rev-parse --git-common-dir` は
worktree の中から実行しても本体 `.git` を返すので、これを使う。

| 要求 | 手段 | 備考 |
|---|---|---|
| 作業ディレクトリ | `-C, --cd` | phase A=repo root / phase B・C=worktree |
| model 割当 | `-m, --model` | **明示必須**。省略すると `config.toml` の既定に落ちる |
| 構造化返答 | `--output-schema` ＋ `-o` | `-o` のファイルに**検証済み JSON がそのまま**入る |
| prompt 渡し | `-` ＋ stdin リダイレクト | §5 の先貼りで長大になる。引数渡しは非 TTY 環境で stdin 待ちに入る |
| 実行ログ | `--json` | JSONL。1 行目 `{"type":"thread.started","thread_id":...}` |

- **stdout をパースしない**。返答の正本は `-o` のファイル。stdout は進捗ログとして扱う。
- **`--dangerously-bypass-approvals-and-sandbox` を使わない**。`-s workspace-write`
  ＋ `network_access=true` ＋ `.git` だけの `writable_roots` が最小権限。ただし
  `network_access` は**全ネットワークを開ける**もので `gh` だけを通す粒度は無い。
  この粗さを承知の上で使う（`--codex` 指定がその同意）。

## 5. prompt 先貼り義務

phase A / B / C とも、**契約は起動時に全て prompt へ書く**。走り出した後の後貼りを
前提にしない。最低限これを含める:

1. **repo 内の絶対パスで SKILL.md を Read させる** — `skills/development/tackle/SKILL.md`
   等。**Codex 側にインストール済みの同名 skill を参照させない**。
   インストール済みの版は repo と drift しうるうえ、Codex は skill 記述を
   context 予算に収めるため説明を切り詰める。
2. **出力 template の固定見出しを verbatim** — `pr-body.{ja,en}.md` の
   `## 要約`（配下に `### 背景 / 現状 / 対応策 / 判断依頼`）`/ 目的 / 方針 / 設計 / 受入条件 /
   評価観点 / 発見`（en は対応見出し）。
   間接参照のロード保証は長い作業の後で減衰するため、作成時点の contract を
   prompt 内に持たせる。
3. **品質パスの手順**（`/tackle` §品質パス）— 見直しの 4 観点を prompt に直書きする。
   レビューを別の agent に出すなら、会話を引き継がない新しい agent に diff と 4 観点だけを
   渡す、という制約も含める。
4. **対話が届かないこと** — `AskUserQuestion` 相当は無い。CONSENT を要する操作は
   実行せず `blocked` に構造化して返す。
5. **作業ディレクトリの絶対パス**と、触れてはならない範囲（repo 本体の working tree・
   他 worktree・他 branch）。
6. **PR を作る phase では重複 PR の確認**（`/tackle` §PR 作成。確認のコマンドと、既存 PR を
   使ったときの返し方をそのまま載せる）。`/dispatch` のように phase C を B に畳むときは
   phase B の prompt に載せる。
7. phase B / C: **直前 phase の JSON を丸ごと埋める**（セッションは繋がらないので、
   phase B には承認済み計画を、phase C には phase B の completion を渡す）。

## 6. 構造化返答

- phase A → `codex-plan.schema.json`
- phase B / C → `codex-completion.schema.json`（C は `pr` と `degraded` を更新して返す）

呼び出し側はドライバの返答後、今回の呼び出しを次の順で機械検証する。

| phase | `-o` ファイル | `--output-schema` | 起動ログ |
|---|---|---|---|
| A | `$RUN_DIR/plan.json` | `codex-plan.schema.json` | `phase-a.jsonl` |
| B（C を畳む場合を含む） | `$RUN_DIR/completion.json` | `codex-completion.schema.json` | `phase-b.jsonl` |
| C | `$RUN_DIR/completion-pr.json` | `codex-completion.schema.json` | `phase-c.jsonl` |

1. `phase-{a,b,c}.exit` の終了コードが 0 であり、該当 `-o` ファイルが存在することを確認する。
2. ファイルが JSON として読めることを確認する。schema 適合は `--output-schema` が
   保証するので再検証しない（検証ツールの導入や手での照合をしない）。
3. 保存した JSONL の先頭行が JSON として読め、`type` が `thread.started` であることを
   確認する。これは起動証跡の検査であり、stdout を成果物として解析するものではない。

いずれか不成立なら **`BLOCKED[STATE]`**。ドライバや呼び出し側が労働を代行して
成功扱いにせず、終了コードとログ末尾を添えて停止する。
検収が成立した返答の `blocked` / `degraded[]` は §7 に従って扱う。

**自己申告だけで承認しない** —
PR の実在と本文構成は `gh pr view --json body` で機械照合する（`/tackle` の
公開ゲートと同じ基準）。

## 7. 劣化と BLOCKED — 黙って劣化させない

phase B は completion schema の `degraded[]` に、**やろうとしてできなかったこと**を
必ず構造化して返す（該当なしなら空配列）。想定される代表例:

| 事象 | 返し方 | 呼び出し側の処置 |
|---|---|---|
| `[UI]` 検証のブラウザ操作 / screenshot が取れない | `degraded[].kind = "ui-verification"` | Claude 側が playwright-cli で引き取る |
| `--attach` 付き `gh pr create`/`comment` が通らない（バージョン不足 / GHES 等） | `kind = "evidence-upload"` | Claude 側が引き取る。不可なら PR/コメント本文に local path 注記 |
| PR 作成が通らない | `kind = "pr-create"` ＋ branch は push 済みか | Claude 側が `gh pr create` を引き取る |
| env 不備 | `blocked.type = "ENV"` | `BLOCKED[ENV]` として停止 |
| 3 回の検証ループで直らない | `blocked.type = "STATE"` | `BLOCKED[STATE]` として停止 |

**引き取りが起きたら §8 の白状対象になる。** 劣化を黙って埋めると、どの労働が
実際に codex 側で払われたのかが観測不能になり、quota 分散の効果が測れなくなる。

## 8. 白状義務

lane を使った run の報告（`/tackle` はユーザへの完了報告、`/dispatch` は
dispatch report §3）に、必ず次を出す:

- phase ごとの **engine（codex / claude）と実行 model**
- Codex を呼んだ **ドライバの model（haiku）**。Codex の実行 model と分けて記録する
- 承認ゲートでの**差戻し回数**
- **Claude 側が引き取った労働**（§7 の `degraded[]` 由来）— 無ければ「特になし」

engine 欄が無い報告は契約違反とする。**どこまで本当に codex に出せたか**が
`--codex` の唯一の効果測定軸であり、それを隠す報告は lane の存在意義を消す。
