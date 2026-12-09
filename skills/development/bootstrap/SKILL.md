---
name: bootstrap
description: Bootstrap. 開発ワークフロー用の隔離envプロビジョナを導入・点検するときに使う。
---

# Bootstrap — development ワークフローへの onboarding とドリフト照合

> bash ブロックは Git Bash で実行する（Windows）。規則は `references/interaction-contract.md` §6。

bootstrap は 2 つのモードを持つ:

- **既定 `/bootstrap`**: スタックを probe し、そのプロジェクト向けの `env_provisioner` を
  書き下ろして selftest で確かめ、`CLAUDE.md` frontmatter に宣言するセットアップ＋以後の
  ドリフト照合の起点。
- **`/bootstrap --check`**: 新規生成はせず、宣言済み `env_provisioner` と
  現スタックの乖離のみ報告する（env ドリフト照合モード）。

プロビジョナのテンプレートや見本は持たない。プロジェクトごとに dev server の立て方も
持っている状態も違うので、作り方はそのプロジェクトに合わせて決める。守るのは
`references/env-contract.md`（CLI プロトコルと「結果として守ること」）と
`references/schemas/` の JSON Schema で、守れているかは selftest が実行して確かめる。

## ワークフロー

### Step 1: 前提確認

repo root の `CLAUDE.md` frontmatter を読み、`env_provisioner` が**すでに宣言済みか**を確認する:

- **宣言済みかつファイルが存在する** — ユーザに「すでに宣言済みです（`<path>`）。
  再生成しますか？」と確認し、No なら終了、Yes なら Step 2 へ（上書きモード）
- **宣言済みだがファイルが存在しない** — 「宣言はありますが `<path>` が見つかりません。
  生成を続けます」と案内して Step 2 へ
- **未宣言** — そのまま Step 2 へ

### Step 2: Observe & Classify

プロジェクトを probe して観測値を抽出し、isolation tier を判定する。

#### probe 手順

以下の順で情報を収集する（存在するものだけ実行する）:

1. **compose**: `docker-compose.yml` または `compose.yml` があれば
   `docker compose config` を実行し、services / ports / volumes を読む
2. **package.json**: `scripts` フィールドから `dev` / `start` / `migrate` /
   `seed` の各コマンドを読む
3. **Makefile**: `dev` / `up` / `migrate` / `seed` / `test` の関連ターゲットを読む
4. **.env.example**: キー名の一覧から必須 secret 名を読む
5. **ports**: compose や package.json scripts から使用ポートを抽出する
6. **手元の永続状態**: compose の外でファイルに持つ DB（例: wrangler の D1、SQLite のファイル）を
   設定ファイルや scripts から読む

#### isolation tier 判定

probe 結果から isolation tier を判定する:

| tier | 条件 | 対応 |
|---|---|---|
| `tier-2 フル` | 永続状態がある（compose の DB / volume、またはファイルに持つ手元 DB: D1、SQLite など） | `<id>` 単位のフル隔離（DB 名・コンテナ名・状態ファイル・port に `<id>` suffix） |
| `tier-1 port のみ` | server はあるが永続状態なし | port を `<id>` ハッシュで分離 |
| `tier-0 なし` | server も永続状態も無い（pure library / CLI） | **enroll を辞退**（後述） |

#### tier-0 判定時: enroll 辞退

probe の結果が `tier-0`（server も永続状態も持たない pure library / CLI）と判定
された場合は、provisioner を生成せず次を案内して**終了**する:

> このプロジェクトは隔離 env を要しません（server / 永続状態なし）。
> `/tackle` の worktree 一次防御で十分です。
> env_provisioner は宣言しません。

#### 観測値の確認（staircase UX）

tier-1 / tier-2 の場合は、観測値と判定 tier をユーザに提示して 1 確認する:

```
観測結果:
  tier: tier-2 フル
  ports: 3001 (app), 5432 (postgres)
  services: app, db
  db: myapp_db
  seed: npm run seed
  secrets: DATABASE_URL, SECRET_KEY

これで /tackle を並列で回しても、各実行が自分専用の DB（myapp_db_<id>）と port を持つので、
あなたの dev DB を汚さずに済みます。そのための env_provisioner を生成します。
続けますか？（tier や値を変えたい場合は「変更あり」を選択）
```

確認文は機構（生成する）ではなく **「このプロジェクトで何が嬉しくなるか（outcome）」を先に**
述べる。tier に応じて言い分けること:

- **tier-2 フル**: 「各実行が自分専用の DB・port を持つので dev DB を汚さない」（観測した db 名・port を埋める）
- **tier-1 port のみ**: 「各実行が自分専用の port を持つので起動が衝突しない」（観測した port を埋める）

**観測できなかった値（port / db 名等）は outcome 文に具体値を埋めず、機構表現に
フォールバックする**（「`<id>` 単位の専用 env を建てます」程度に留める）。これにより
未観測の項目で文が破綻しない。

ユーザが変更を求めた場合は `AskUserQuestion` で tier を選ばせ、
各値を個別に確認する。

### Step 3: scripts/env-provision を書き下ろす

`references/env-contract.md` を読む。まず冒頭の「要旨と、結果として守ること」を読み、
このプロジェクトで何を `<id>` ごとに分ければその結果になるかを、Step 2 の観測値から決める:

- **何を立てるか**: 観測した dev コマンド・compose の service・seed のコマンド
- **何を分けるか**: tier-1 なら port、tier-2 なら port に加えて DB・volume・状態ファイル
  （契約 §4.1 の表を、このプロジェクトに在るものに当てはめる）
- **何が前提か**: `.env.example` の必須 secret、docker などの外部ツール。欠けていたら
  `ready:false` と `diagnostics` で返す（契約 §3.3）

そのうえで `scripts/env-provision` を書く（`scripts/` が無ければ作る）。言語も構成も、
このプロジェクトの慣行に合わせてよい。verb は `provision <id>`・`teardown <id>`・`list` の 3 つ
（契約 §2）。値は観測したものを使い、決め打ちしない。`# TODO:` を残して終えない —
観測できず決められない値があれば、書く前にユーザに尋ねる。最後に `chmod +x` する。

### Step 3.5: selftest で確かめ、通るまで直す

`references/templates/env-provision-selftest.sh` を `scripts/env-provision-selftest` に
**そのままコピー**し、`chmod +x` する（検査する側なので、プロジェクトに合わせて書き換えない）。
実行して、契約の「結果として守ること」を確かめる:

```bash
./scripts/env-provision-selftest          # 初回の build が長いなら SELFTEST_TIMEOUT=<秒> を付ける
```

`SELFTEST FAIL` が出たら、メッセージが指す箇所を `scripts/env-provision` 側で直し、
もう一度実行する。selftest を直して通さない。3 回直しても通らなければ、そこで止めて
Step 4 に進む（宣言はする。通らなかった検査を Step 5 の報告に書く）。

### Step 4: CLAUDE.md frontmatter の更新

repo root の `CLAUDE.md` を読み、`env_provisioner:` キーの有無で分岐する:

**frontmatter がある場合**: `env_provisioner: scripts/env-provision` 行を追加または上書きする。
既に同じ値なら変更不要（冪等）。

```yaml
---
project_common_language: ja
env_provisioner: scripts/env-provision   # ← 追加 or 上書き
---
```

**frontmatter がない場合（`---` ブロックなし）**: ファイル先頭に frontmatter ブロックを挿入する:

```yaml
---
env_provisioner: scripts/env-provision
---
```

### Step 5: 結果の報告

selftest の結果で言い分ける。

**通ったとき**:

```
scripts/env-provision を作り、selftest が通りました。CLAUDE.md に env_provisioner: scripts/env-provision を
宣言しました。これで /tackle・/uat が、あなたの共有 DB を汚さない使い捨ての隔離 env 上で
自動検証を回せます。
selftest が確かめていないこと: DB やファイルの中身が <id> ごとに分かれているか /
worktree を消した後に repo root から teardown と list ができるか。
```

**通らなかったとき**（宣言はしてある）:

```
scripts/env-provision を作り、CLAUDE.md に宣言しましたが、selftest が通っていません。
通らなかった検査: <SELFTEST FAIL のメッセージ>
このままだと /tackle・/uat は env を用意できず BLOCKED[ENV] で止まります。
scripts/env-provision を直し、./scripts/env-provision-selftest が通ることを確かめてください。
```

深掘りを希望する場合のみ、`AskUserQuestion` で次を提示する（staircase UX）:

> `env_provisioner の selftest を通す` という Issue を `/tackle` 用に起票して
> 実装を委譲しますか？（起票する / しない）

起票を選んだ場合は `/tackle` が消費できる形式の Issue を作成する。

## --check モード（env ドリフト照合）

`/bootstrap --check` が呼ばれた場合は**新規生成を一切行わず**、以下の手順で
宣言済み `env_provisioner` と現スタックの乖離を報告して終了する。

### 未宣言時の self-defense

repo root の `CLAUDE.md` frontmatter を読み、`env_provisioner` が未宣言であれば
照合せず次を案内して **no-op 終了**する:

> `env_provisioner` が未宣言です。先に `/bootstrap` で生成してください。

### 宣言あり時の照合手順

1. **宣言済み provisioner を読む**: `CLAUDE.md` の `env_provisioner:` で示された
   スクリプトが存在するか確認し、その本文（隔離している service・port・DB 名）を読む。
   provisioner は実行しない。

2. **現スタックを再 probe する**: Step 2 と同じ手順で現スタックを観測する:
   - `docker compose config` で services / ports / volumes を読む（compose がある場合）
   - `package.json` scripts から `dev` / `start` / `migrate` / `seed` を読む

3. **乖離を検出し報告する**（生成も上書きもしない）:

   - **未隔離の新サービス**: compose に存在するが provisioner が `<id>` 隔離
     していない service（cross-ref 不可侵性 §4 の漏れ）
   - **値の不一致**: 観測した port / service 名と provisioner 内の値が異なる

固定セクションのドリフトレポートとして列挙する。乖離がなければ「ドリフトなし」
と明示する:

```
## env ドリフトレポート

provisioner: scripts/env-provision

### 未隔離の新サービス
- redis（compose に追加されているが provisioner が <id> 隔離していない）

### 値の不一致
- 特になし

---
乖離があります。`scripts/env-provision` を更新してください。
再生成する場合は `/bootstrap`（上書きモード）を実行してください。
```

## 重要なルール

- **目的→機構の語り口（observed stack の言葉で）**: 受諾パスの全接触点
  （frontmatter description / Step 2 の観測値確認 / Step 5 の結果の報告）は、「このプロジェクトで
  何が嬉しくなるか（outcome）」を先に、機構（env_provisioner 生成・宣言）を後に書く。基準は
  tier-0 enroll 辞退文（「このプロジェクトは隔離 env を要しません… `/tackle` の worktree
  一次防御で十分です」）— なぜ要る / 要らないかを観測事実で説明できている register に揃える。
  観測できなかった項目は具体値を出さず機構表現にフォールバックする。
- **テンプレートを持たない**。プロビジョナは契約を読んで、そのプロジェクト向けに書き下ろす。
  他のプロジェクトのプロビジョナや、過去の見本を写さない
- **結果は selftest で確かめる**。通すために selftest を書き換えない
- **cross-ref 不可侵性**（`references/env-contract.md` §4）: 書くプロビジョナは、兄弟 env と
  状態を共有しないこと。DB やファイルの中身の分離は selftest では確かめられないので、
  Step 3 で「何を分けるか」を決めるときに §4.1 の表と照らす
- **冪等**: Step 1 と Step 4 で既存宣言・既存ファイルを確認し、同一内容なら変更しない
- **readiness は計測する（assert しない）**（`references/env-contract.md` §3.1）。
  `ready:true` を literal で書かない。用意できなかったときは `diagnostics` を添えて
  `ready:false` を返す
