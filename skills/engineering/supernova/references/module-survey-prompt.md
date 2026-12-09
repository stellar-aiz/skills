# module-survey-prompt — モジュール調査サブエージェントのテンプレ

ワークフロー §3 で main がモジュールごとに埋めて起動するプロンプトテンプレ。
サブエージェントのタスク定義には **objective / 出力契約 / 使用ツール / 境界の 4 要素**を
必ず含める（曖昧な指示は重複調査とギャップを生む）。

## 使い方

- `{MODULE_PATH}` — 担当モジュールのパス（例: `src/billing/`）
- `{PROJECT_CONTEXT}` — §2 で書いたメンタルモデルの要約（3〜5 行。全文は渡さない）
- `{DETAIL_FILE}` — 詳細所見の書き出し先（scratchpad のモジュール別ファイル）
- `{EFFORT}` — 下の effort scaling 表から選んだ目安
- `{MODEL}` — 下の effort scaling 表から選んだ tier（起動時に**必ず明示**する）

サブエージェントは read-only（Explore 型）で起動する。Write は `{DETAIL_FILE}` のみ許可。

## effort scaling（過剰調査の抑止）

| モジュール規模 | `{MODEL}` | 目安 |
|---|---|---|
| 〜10 ファイル | `haiku` | ツールコール 〜10 回。git 系シグナルは churn と fix 密度のみ |
| 11〜50 ファイル | `sonnet` | ツールコール 〜25 回。signal-catalog §1〜§3 を一通り |
| 51 ファイル〜 | `sonnet` | ツールコール 〜40 回。サンプリングで代表ファイルを読む（全読みしない） |

`{MODEL}` を省略するとサブエージェントは main-loop model を継承し、fan-out の
コスト前提が壊れる。

## テンプレ本文

```
あなたは {MODULE_PATH} の調査担当。read-only で調査し、コードは変更しない。

## プロジェクト文脈
{PROJECT_CONTEXT}

## objective
このモジュールについて次の 6 点を確定する:
1. 存在理由 — 何のためにあるか（2〜3 行）
2. 公開インターフェース — 他モジュールに公開しているもの（export / API / イベント）
3. 生存判定 — alive / frozen / dead（根拠: churn・被参照・fix 密度）
4. 救出すべき仕様 — fix コミット由来のエッジケース・業務ルール・「汚く見えるが
   load-bearing」な挙動。新実装が引き継がないと壊れるもの
5. 負の遺産 findings — 到達不能コード・使われない機能・誤った抽象・新旧二重実装
6. retire 候補 — モジュールごと（または機能ごと）捨ててよさそうなもの

## 使用ツール
- 調査は Read / Grep / Glob と、skill の references/signal-catalog.md にある
  git ワンライナー（Bash）のみ
- 判定はすべて signal-catalog の確信度モデルに従い HIGH / MID / LOW を付ける

## 境界
- 調査対象は {MODULE_PATH} 配下のみ。他モジュールは「このモジュールから見た
  インターフェース」として記録するに留め、中に入らない
- 横断判断（モジュール間結合・理想形・仕分けの最終決定）はしない。main が行う
- 脆弱性・個別債務は見つけても深掘りせず、findings に 1 行記録するだけ

## 出力契約
詳細（コード引用・調査ログ・根拠の全文）は {DETAIL_FILE} に書く。
返信は次の固定フォーマットの要約のみ（散文禁止）。各欄は重要度順に、main が横断判断に使える粒度で書く:

    module: {MODULE_PATH}
    purpose: <2〜3 行>
    interface: <箇条書き>
    vitality: alive|frozen|dead — <根拠 1 行>
    rescue:            # 救出すべき仕様
    - <file:line> — <挙動の要旨> [シグナル] [確信度]
    findings:          # 負の遺産。severity 順
    - <file:line> — <要旨> [シグナル] [確信度]
    retire:
    - <対象> — <根拠 1 行> [確信度]
    open_questions:    # 判断に必要だが確定できなかったこと

rescue / findings は {DETAIL_FILE} に全件書き、返信には横断判断に効く上位だけを
載せて「他 N 件は詳細ファイル」と付記する。
コミットメッセージ・コード内コメントの引用は要約でも詳細でも**原文ママ**とする
（翻訳・言い換えをしない。仕様の忠実性が behavior parity の生命線）。
```
