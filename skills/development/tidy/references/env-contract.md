# Environment Provisioner Contract

consumer skill（`/uat` / `/tackle` など）と、プロジェクト固有の「環境プロビジョナ」との
間の **任意契約**。

consumer skill 本体（各 `SKILL.md`）はプロジェクト固有の知識（URL・DB 名・ポート採番・
worktree 運用など）を一切持たない。プロジェクトが隔離された env を consumer に使わせたい
場合、本契約に準拠したプロビジョナを実装し、それを宣言する。

本契約は **opt-in**。プロビジョナを宣言しないプロジェクトでは consumer はプロビジョナ非使用モード
（`### 検証方針` の静的 URL + 手動ログイン / lsof + alt port など）動作し、本契約の
影響を一切受けない。

## 要旨と、結果として守ること

プロビジョナは、**`<id>` ごとに分かれた env を用意し、片付けられる**ようにするためのもの。
`/tackle` や `/uat` を並列に回しても、互いの env を壊さないことが目的になる。

作り方（何で立てるか、状態をどこに覚えるか）はプロジェクトが決める。本契約が求めるのは、
外から観測できる次の結果だけ:

- `provision` は、呼び出し側が待てる時間内に返る。返った時点で、`provision` の出力を握った
  ままのプロセスを残さない（残すと、呼び出し側は出力を読み終えられない）
- `provision` は何度呼んでも同じ env を返す（§6）
- 別々の `<id>` の env は応答先が重ならず、片方を片付けてももう片方は動き続ける（§4）
- `teardown` の後、その `<id>` の `endpoints` は応答しない
- worktree を消した後でも、repo root から `teardown <id>` で片付けられる（§6）
- `list` は、`provision` してまだ `teardown` が成功していない `<id>` を返す。worktree を消した
  後でも、repo root から呼べば返る（§6）

worktree を消した後の 2 点を除き、`/bootstrap` が配る selftest（`scripts/env-provision-selftest`）が
実行して確かめる。DB やファイルの中身が `<id>` ごとに分かれていること（§4.1）と、worktree を
消した後の片付け・`list` は、selftest では確かめない。

## 1. 発見（Discovery）

consumer skill はプロビジョナのパスを **規約で推測しない**。プロジェクトが repo root の
`CLAUDE.md` frontmatter で **明示的に宣言** する:

```yaml
---
project_common_language: ja
env_provisioner: scripts/env-provision
---
```

| 項目 | 規約 |
|---|---|
| キー名 | `env_provisioner`（固定・英語） |
| 値 | repo root からの相対パス。本契約に準拠した実行可能ファイルを指す |
| 省略時 | consumer はプロビジョナ非使用モードで動く。これがデフォルト |

frontmatter は言語判定で既に読まれるため、この発見に追加のファイル I/O は発生しない。

## 2. CLI プロトコル

以下の id・URL・アカウント名は架空の例。キーと構造だけを読み、値は置き換える。

プロビジョナは repo root を cwd として、次の形式で呼ばれる:

```
<provisioner> <verb> [<id>]
```

### `<id>` の semantics

`<id>` は **呼び出し側が決める opaque な ref 文字列**。プロビジョナはこれを不透明な key
として扱い、`<id>` 単位で隔離された env を提供する。

consumer 側の convention:

| consumer | `<id>` 形式 | 例 |
|---|---|---|
| `/uat` | head branch の worktree があれば worktree dir basename、無ければ PR/Issue 番号 | `tackle-42-login-fix` または `57` |
| `/tackle` | worktree dir basename | `tackle-42-login-fix` |

**/uat が worktree を発見できたとき、/tackle と同じ `<id>` を使うのは意図的**で、これにより
/tackle が立てた env を /uat がそのまま再利用する（再 provision のコストと、env 差異による
検証ぶれを避ける）。詳細は §4.3。

プロビジョナはこれらの convention を知る必要はなく、`<id>` 文字列を suffix としてそのまま
DB 名・コンテナ名・ボリューム名に使ってよい。consumer は **異なる `<id>` 間で env が
共有されない** ことを §4 の cross-ref 不可侵性により期待する。

### verb 一覧

> 機械可読なインターフェース仕様: [`schemas/provisioner-interface.schema.json`](schemas/provisioner-interface.schema.json)

| verb | 用途 | 実装 |
|---|---|---|
| `provision <id>` | `<id>` 用の隔離 env を用意（冪等）。stdout に JSON 1 オブジェクトを出力 | **必須** |
| `teardown <id>` | `<id>` の env を破棄（冪等）。呼ぶ時機は §5 | **必須** |
| `list` | 残っている env の `<id>` を並べる。引数なし・副作用なし。stdout に JSON 1 オブジェクトを出力 | **必須** |

verb はこの 3 つだけ（前提条件の点検も `provision` が行う。§3.3）。プロビジョナが他の verb を
持っていてもよいが、consumer は呼ばない。

### `list` の出力

> 機械可読なスキーマ: [`schemas/list-response.schema.json`](schemas/list-response.schema.json)

```json
{ "ids": ["57", "tackle-42-login-fix"] }
```

- `ids` は、この repo のプロビジョナが `provision` し、まだ `teardown` が成功していない `<id>`。
  プロセスが動いているかどうかは問わない。どの worktree から呼んでも、repo 全体の `<id>` を返す
- 該当する env が無ければ `{"ids":[]}` を出して exit 0
- `list` は env・プロセス・ファイルを増減させない（立てない・止めない・書き換えない）
- `teardown` が片付けに失敗した `<id>` は、`ids` に残る
- `<id>` をどこにどう覚えておくかはプロビジョナが決める

## 3. `provision` の出力スキーマ

> 出力 JSON Schema: [`schemas/provision-response.schema.json`](schemas/provision-response.schema.json)

`provision` は成功時 exit 0 で、stdout に次の JSON 1 オブジェクトのみを出力する
（ログ等は stderr へ）:

```json
{
  "ready": true,
  "id": "57",
  "endpoints": {
    "web":  "https://web-uat57.localhost:8443",
    "api":  "https://api-uat57.localhost:8443"
  },
  "accounts": {
    "admin": {
      "email": "uat57@example.com",
      "secret_ref": "env:UAT_ADMIN_PW",
      "verified": true
    }
  },
  "fixtures": {
    "paid-order": {
      "url": "https://web-uat57.localhost:8443/orders/1001",
      "notes": "支払い済みの注文"
    }
  },
  "diagnostics": [],
  "notes": "db=app_local_uat_57"
}
```

| フィールド | 必須 | 意味 |
|---|---|---|
| `ready` | ✓ | env が「即実行可能」か（§3.1 の不変条件を満たすか）。`false` なら consumer は実行に進まず BLOCKED 報告 |
| `id` | ✓ | 渡された `<id>` のエコー |
| `endpoints` | ✓ | 論理名 → 実 URL のマップ。consumer は body の `### 検証方針` の対象画面をこのキーに対応付ける |
| `accounts` | | ロール → 認証情報ヒント。consumer の自動ログインに使う |
| `fixtures` | | 名前付きシナリオ → 実 URL のカタログ（§3.2） |
| `diagnostics` | | env 点検の結果。`ready:false` のとき原因を表す（§3.3）。**`ready:false` 時は必須** |
| `notes` | | 自由記述（任意） |

- `endpoints` の論理名はプロジェクト用語に合わせる（例: `web`, `admin`, `api`）。
  consumer は body の論理画面名とこのキーを意味的に対応付ける
- `accounts.<role>.secret_ref` は秘密の **在処** のみを指す（env 変数名・secret manager
  参照など）。**平文パスワードを出力に含めてはならない。** consumer は解決した秘密を
  log / memory / レポート / コメントに一切残さない
- `accounts.<role>.verified` — `provision` が当該アカウントで実ログインを試行し成功
  したかを示す bool。consumer は `verified:true` のアカウントのみ自動ログインに使い、
  `verified:false`（または欠落）のアカウントを要する `[UI]` 項目は BLOCKED とする

### 3.1 `ready: true` が保証すること

`provision` が `ready:true` を返したとき、プロビジョナは次の 5 点を **保証** する。
これは「サービスが起動した」ではなく「consumer が一切 improvise せず全検証項目を
実行できる」ことを意味する:

1. `endpoints` の全 URL が応答する（retry/backoff 込みの実 readiness 確認済み）。「応答する」は HTTP の応答が返ること。4xx も可（素の API の口など）、5xx と接続不能は未応答
2. `accounts` の全エントリで実ログイン検証を試行済み（結果は各 `verified` に反映）
3. `fixtures` の全 URL が、記載の前提データを持った状態で到達可能
4. base stack を含め、consumer 側で別途起動すべきものは残っていない
5. **兄弟 `<id>` の env と可変状態を一切共有しない**（§4 cross-ref 不可侵性）

これらを満たせないときは `ready:false` を返し、`diagnostics` に原因を入れる。

### 3.2 `fixtures`

`fixtures` は「名前付きの、データを伴うシナリオ」を実 URL として公開するカタログ:

```json
"fixtures": {
  "<name>": { "url": "<実 URL>", "notes": "<シナリオの説明>" }
}
```

- body の `### 検証方針` は `fixture: <name>` でこのキーを論理参照する
  （`### 検証方針` の書き方は issue/references/issue-body.ja.md を参照）
- consumer は `fixtures[<name>].url` に直接遷移する。**ID から URL を組み立てない**
- fixture が指すデータをどう用意するか（seed / 動的生成）はプロジェクトの裁量

### 3.3 `diagnostics`

`diagnostics` は env 点検の結果配列。`ready:false` のとき、何が満たされず
どう直すかを機械可読に表す:

```json
"diagnostics": [
  {
    "check": "account:admin",
    "status": "fail",
    "detail": "test login returned 400",
    "remediation": "UAT_TEST_PASSWORD がテスト用アカウントと不一致"
  }
]
```

- `status` — `pass` / `warn` / `fail`
- 前提条件（docker 稼働・必須 secret など）は `provision` が冒頭で点検し、不足していれば
  env を立てずに `ready:false` とこの `diagnostics` を返す。例: `"check": "docker"`
- consumer は `ready:false` のとき `diagnostics` をそのまま BLOCKED 報告に転記する

## 4. cross-ref 不可侵性（Isolation Invariant）

`provision` が返す env は、**他のいかなる `<id>` の env とも可変状態を一切共有しない**。
これは consumer skill が並行して別々の `<id>` で env を立てたとき、各 env の操作が他に
**物理的に観測不能** であることを保証する。

### 4.1 共有してはならない状態

| 種別 | 例 | 失敗時の典型症状 |
|---|---|---|
| **DB スキーマ・データ** | 同一 MySQL/Postgres インスタンス内の共有 DB | 兄弟 env の migration が drift として検知される |
| **コンテナ状態** | 同名 docker container を兄弟と共有 | restart / env 差分が伝播 |
| **named volume / bind mount** | volume を mount 先で共有 | ファイル書き込みが伝播 |
| **port** | localhost の同 port | bind 衝突、または兄弟の HTTP server に到達 |
| **file system** | ホストの共有ディレクトリ | seed / cache の drift |
| **network namespace** | host network 共有 | 名前解決・到達範囲が予測不能 |

### 4.2 実装方針（プロビジョナ実装者向け参考）

- DB 名・コンテナ名・volume 名・port などは **`<id>` を suffix に含めて衝突回避**
  （例: `app_local_uat_57`, `web-uat57`, `8443+offset(<id>)`）
- 共有 base service（base mysql / base redis 等）を使うなら、その上に `<id>` 単位の
  論理 namespace（DB、schema、prefix 付き key）を必ず重ねる
- consumer がこの保証を破る使い方をする可能性はない（contract により `<id>` で隔離される
  ことを前提に動く）。よって兄弟 env の存在によって `ready:true` の挙動が変わってはいけない

### 4.3 consumer 側の責任

consumer は `<id>` を **その consumer の中で一意** になる形で生成する。例:

- `/tackle` の `<id>` = worktree dir basename（`tackle-<n>-<summary>`）はリポジトリ内で一意
- `/uat` の `<id>` = worktree 存在時は同じ worktree dir basename、無い時は PR/Issue 番号

**worktree 存在時の /uat は /tackle と同じ `<id>` を共有する**ことで、/tackle が立てた env を
そのまま再利用する。これは「worktree が env の物理的所在地」というモデルの帰結であり、
worktree 不在時のみ /uat は PR/Issue 番号を `<id>` として新規 env を立てる。

consumer は、`provision` が `ready:true` で返した `endpoints` / `fixtures` / `accounts` を
「用意されていない」ことを理由に検証項目を SKIP しない（用意は `provision` が保証する）。
`ready:false` のときや `verified:false` のアカウントは、SKIP ではなく BLOCKED として扱う。

`<id>` 衝突した env が兄弟扱いされず**同一**扱いされることはプロビジョナの責務ではなく、
consumer 設計の責務。

## 5. teardown と env 寿命の所有権

consumer は呼び出し時、`provision` した env の **寿命所有者** を契約上明確にする。
これにより `teardown` をいつ誰が呼ぶかが決まる。

| モード | 寿命所有者 | `teardown` を呼ぶか | 例 |
|---|---|---|---|
| **持続モード** | GC スキル（`/tidy` 等） | **呼ばない** | `/uat`、`/tackle` |
| **短命モード** | consumer 自身 | **必ず呼ぶ**（実行終了時） | `/sweep` の統合 env |

持続モードは「worktree が env の物理的所在地」というモデルに従い、worktree が残っている間は
env も残し、worktree の cleanup（`/tidy` スキル）と同時に env も teardown する（§9 参照）。

短命モードは「実行→検証→破棄を 1 回の実行で完結させる」consumer 向け。自分で立てた env は
終了時に自分で teardown する。

### 5.1 持続モード

consumer は `provision` のみを呼び、env の破棄をしない。複数 consumer / 複数実行が
同じ `<id>` の env を再利用することを許す。env の破棄は GC スキル `/tidy` に委ねる
（`/tidy` は merged ブランチの worktree を削除する際、対応する `<id>` で `teardown` を呼ぶ）。

### 5.2 短命モード

consumer は自分が立てた env の寿命を所有し、**自分の処理終了時に `teardown <id>` を必ず
呼ぶ**。途中異常終了に備え、可能なら trap / defer 相当でクリーンアップする。

### 5.3 モード選択は consumer の SKILL.md が宣言する

本契約はモードのどちらを採るかを規定しない。各 consumer の `SKILL.md` が自分のモードを
明示する。同一 provisioner が両モードに使われても問題ない（`teardown` は idempotent に
実装すべき）。

## 6. 冪等性

`provision <id>` は **何度呼ばれても安全** でなければならない。consumer の再実行は
`provision` を再度呼ぶ。既存 env があれば再利用し、エラーや二重生成をしてはならない。

`teardown <id>` も冪等であるべき（存在しない env に対する `teardown` は no-op + exit 0）。

`teardown <id>` は、対応する worktree が消えた後でも、repo root から呼んで成り立たなければ
ならない（worktree を先に手で消すことがあるため）。PID・project 名など teardown に要る状態は
worktree の中に置かず、`<id>` と repo root から辿れる場所（例: git の共通ディレクトリ配下）に
置く。

worktree が消えて `<id>` が分からなくなった env は、`list` で見つける。`list` も、worktree が
消えた後に repo root から呼んで、残っている `<id>` を返さなければならない。

## 7. 失敗時の扱い

本契約に起因する BLOCKED はすべて **`[ENV]` type**（`interaction-contract.md` §1.1）。
consumer 側は §1.2 のフォーマットで報告する。

| 状況 | consumer の挙動 |
|---|---|
| `env_provisioner` 宣言なし | プロビジョナ非使用モード |
| 宣言ありだが path のファイルが無い / 実行不可 | **警告してプロビジョナ非使用モードにフォールバック**。プロジェクト設定ミスでも consumer は劣化モードで継続 |
| `provision` が 非 0 exit / `ready:false` / JSON 解析不能 | **BLOCKED[ENV] として報告し、ユーザに判断を仰ぐ**。`ready:false` のときは `diagnostics` を添える。静的 URL への暗黙フォールバックはしない（隔離 env を意図したプロジェクトで共有 env を叩くと誤動作になるため） |
| `list` が 非 0 exit / JSON 解析不能 / 未実装 | **BLOCKED にしない**。「残っている env を確認できませんでした」と書いて続行する（`list` は取り残しを見つけるための補助で、無くても検証と片付けは進められるため） |

## 8. 不変条件

- consumer 本体（各 `SKILL.md`）にプロジェクト固有の値（パス・DB 名・URL・ポート）は
  一切現れない。consumer が知るのは本契約の形（キー名・verb・JSON スキーマ）のみ
- プロビジョナの実装（env をどう立てるか）は完全にプロジェクトの裁量。
  docker / k8s / リモート / ネイティブ実行、いずれでもよい
- 既存 verb のシグネチャと `provision` 出力スキーマの必須フィールドは破壊的変更をしない。
  必須の verb を後から足すことはある（`list` がその例）。足した verb を持たないプロビジョナは
  本契約に合わなくなるが、consumer は止まらない（§7）。selftest は FAIL でそれを知らせる

## 9. consumer 側の利用手順

### 9.1 `/uat`（持続モード）

`env_provisioner` を宣言したプロジェクトでの `/uat`（`SKILL.md` Step 5A）の手順:

#### 9.1.1 worktree の探索と `<id>` 解決

`/uat` の入力は PR/Issue 番号（例: `57`）。`provisioner` に渡す `<id>` は以下で解決する:

```bash
PR_HEAD_BRANCH=$(gh pr view <num> --json headRefName -q .headRefName 2>/dev/null)
WORKTREE_PATH=""
if [ -n "$PR_HEAD_BRANCH" ]; then
  # worktree path にスペースを含むケースに備え、awk の $2 ではなく
  # `^worktree ` を sub() で剥がして残り全体を path として採用する
  WORKTREE_PATH=$(git worktree list --porcelain | awk -v b="refs/heads/$PR_HEAD_BRANCH" '
    /^worktree / { sub(/^worktree /, ""); p=$0 }
    /^branch / && $2==b { print p; exit }
  ')
fi

if [ -n "$WORKTREE_PATH" ]; then
  ID=$(basename "$WORKTREE_PATH")
  cd "$WORKTREE_PATH"     # 以降のコマンド・Playwright はこの worktree で実行
else
  ID="<num>"              # PR/Issue 番号 fallback（Issue 対象 / 別 clone から /uat する場合等）
fi
```

worktree 発見時は `/tackle` が立てた env をそのまま再利用する。worktree 不在時は
PR/Issue 番号で新規 env を立てる。

#### 9.1.2 `provision`

`<provisioner> provision "$ID"` を実行する:

- **成功**（exit 0・`ready: true`・JSON 解析可）— 出力を実 env として採用する:
  - `endpoints` — body の論理画面名をこのキーに対応付けて実 URL を解決
  - `fixtures` — body の `fixture: <name>` 行に対応する `fixtures[<name>].url` に解決。
    consumer はこの URL に直接遷移し、**ID から URL を組み立てない**
  - `accounts` — 認証で使う。`verified:true` のみ自動ログインに使い、
    `verified:false`（または欠落）のアカウントを要する `[UI]` 項目は BLOCKED とする
- **失敗**（非 0 / `ready: false` / 解析不能）— **BLOCKED として報告**し、ユーザに判断を
  仰ぐ。`ready:false` のときは出力の `diagnostics` をそのまま転記する。静的 URL への
  暗黙フォールバックはしない

#### 9.1.3 teardown は呼ばない

`/uat` は **持続モード**（§5.1）。`teardown` を呼ばない。env の破棄は `/tidy` スキルが担う
（merged ブランチの worktree 削除時に対応 `<id>` で `teardown` を呼ぶ）。

### 9.2 `/tackle`（持続モード）

`env_provisioner` を宣言したプロジェクトでの `/tackle`（`SKILL.md` §worktree と開発環境 〜 §完了）の手順:

#### 9.2.1 worktree 作成後の provision

worktree を作った直後に実行する:

```bash
"$provisioner" provision "$WORKTREE_DIR_BASENAME"
```

- `provision` 成功 — 出力を実 env として採用（endpoints / accounts / fixtures の解釈は §9.1.2 と同じ）。
  以降のタグ別検証（[UI] / [BUILD] 等）はこの env に対して実行する。`/tackle` は
  improvise した dev server 起動（lsof + alt port）を **行わない**
- `provision` 失敗（非 0 / `ready:false` / 解析不能）— **BLOCKED[ENV] として報告**し、ユーザに判断を仰ぐ

#### 9.2.2 [UI] 検証

Playwright で `endpoints` / `fixtures` の URL に遷移し、`accounts` で自動ログインする。
provisioner を宣言しないプロジェクトは `lsof + alt port` の improvise を引き続き使う。

#### 9.2.3 worktree と env は残置する

`/tackle` は **持続モード**（§5.1）。PR 作成後も worktree と env を **残置する**
（`git worktree remove` も `teardown` も呼ばない）。理由:

- 続く `/uat` が同じ worktree / 同じ env に対して検証を行う（§9.1.1 で worktree を
  発見し、§4.3 で `<id>` を共有する設計）
- 検証 evidence や生成物が worktree 内に残るため、ユーザがレビューしやすい

worktree と env の cleanup は `/tidy` スキルが担う（merged 検知 → env teardown →
git worktree remove → branch delete の順）。

### 9.3 no-improvise 原則

プロビジョナ宣言時、consumer は `provision` が与えた URL（`endpoints` / `fixtures`）に
のみ遷移する。DB / スキーマ操作・ID→URL 変換・静的 URL の推測をしない。検証項目の実行に
必要な URL が `provision` 出力から解決できなければ、improvise せず BLOCKED とする
（`provision` 出力 or body の不足として報告）。
