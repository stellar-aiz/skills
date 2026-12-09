# evaluation family

LLM アプリの候補（モデル・プロンプト・検索などの構成）を同じ試験で比べ、
どれを採るかを人が決められるようにするスキル群。
試験づくり・実施・比較表の 3 本が、評価仕様とデータセットを受け渡して順につながる。

スキルの利用回数を集計する `metrics` family とは別物。
LLM アプリの評価指標（何を測り、どう採点するか）は、この family の `examify` が決める。

## 含まれるスキル

| スキル | 役割 |
|---|---|
| `examify` | 評価を試験にする。評価指標・正解・判定基準を定め、版と承認状態を持つ評価仕様・データセットを作る |
| `conduct` | 評価を実施する。実行可能な仕様で構成ごとの実行・回答取込み・採点・中断再開・保存済み回答の再採点を行う |
| `report` | 評価を報告する。保存済み評価の回答と指標別スコアを同条件で横比較するExcel・JSON・短いMarkdownを作る |

## 流れ

1. `examify` が試験（採点基準 `criteria.json` と、1問1ファイルの `cases/`）を作る。
   案はスキルが出し、利用者は承諾か修正で進める。
2. `conduct` が実行可能（runnable以上）な試験を受け取り、アプリと評価器を
   JSONアダプターで呼び出して、回答と採点を実験の記録に残す。
3. `report` が保存済みの実験の記録と選択したbatch/構成を読み、
   外部呼出しなしでExcel・JSON・短いMarkdownを生成する。

## 置き場所

既定はプロジェクトの `docs/evals/`（変えてよい）。

```
docs/evals/
  exam/                      examify が作り、直し続ける
    criteria.json、cases/<case_id>.json、notes.md
  config.json                誰に受けさせ、誰が採点するか（候補・採点係・試行数・上限）
  runs/<日時>[_ラベル]/       conduct が作る。採点し直しも同じフォルダに追記
    config.json（実行時点の写し）、answers.jsonl、scores.jsonl、events.jsonl、manifest.json、inputs/
  reports/<日時>[_ラベル]/    report が作る
    config.json（何を並べたか）、report.xlsx、report.json、report.md
```

設定の中の相対パスは `docs/evals/` から解決する（例 `adapters/app.py`）。

日時は `YYYYMMDD_HHmmss`。実験とレポートは多対多なので、別々に並べる。
問題を直したら、新しい実験にする（直す前の実験と並べると比較不可になる）。

`conduct` はお金と時間がかかり、やるたびに記録が 1 つ増える。
`report` は記録を読むだけで、基準にする構成や比べる回を変えて何度でも作り直せる。

確定前の仕様による結果は暫定と表示し、最終採用判断は人に残す。

## 形式と検証器

仕様とデータセットの形式の説明は `examify` が持つ。
形式（版 2）の置き場所・読み込み・検証をまとめた `evals.py` は 3 本が共有する契約で、
正本は `contracts/` にある。
各スキルは単独で配布されるので、`scripts/sync-contract.sh` が正本を各スキルの
`scripts/` へ複製する。直すときは正本を編集し、repo root で `make sync` を実行する。

## インストール

[root README](../../README.md#インストール更新削除) のplugin手順で
`evaluation@stellar-skills` を導入する。
