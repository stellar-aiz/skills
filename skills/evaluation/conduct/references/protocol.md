# 実行形式v2

試験は評価のルート（既定 `docs/evals`）の `exam/` にある、format_version=2の
`criteria.json` と `cases/<case_id>.json`。同梱 `evals.py` が構造・runnable・ready・人の承認記録・
クラス別校正証拠を検査する。
承認者の実在・意味的妥当性は機械検証しない。
実行・再採点にはrunnableが必要。ready宣言の仕様は未確定事項を残せない。
statusがready以外なら仕様確定前の暫定実行とし、CLIの出力JSONに
`provisional`（文言）と `unresolved`（未確定事項の配列）を付ける。
manifestには保存しない。暫定かは保存済み仕様スナップショットのstatusで判定する。
通常実行はdevelopment / holdoutの全ケースを使い、calibrationは除く。

## config.json と実行フォルダ

設定は評価のルートに 1 つ置く（`docs/evals/config.json`）。候補（variants）・採点係
（evaluators）・試行数・上限を持ち、候補が増えたら書き足す。
`execute.py run [--variants a,b] [--label ラベル]` が `runs/<日時>[_ラベル]/` を作り、
選んだ候補だけを残した写しを `config.json` として置いてから実行する。写しの
`experiment_id` は実行フォルダ名。日時は `YYYYMMDD_HHmmss`、ラベルは任意
（`/` `\` `:`・先頭のドット・制御文字を使えない）。
再開（`resume RUN_DIR`）は写しを使う。再採点（`rescore RUN_DIR BATCH_ID`）は、
候補と試行数を写しのまま、採点係と上限を今の `docs/evals/config.json` から取る。

必須キーは以下。未知のキーを拒否する。相対ファイルパスとcommandの
作業ディレクトリは評価のルート（`docs/evals/`）。引数へshell構文を書かない。
どの実験でも基準が同じなので、評価器のファイルのパスがそろい、比較条件が一致する。

```json
{
  "format_version": 2,
  "trials": 2,
  "variants": [{
    "variant_id": "baseline",
    "configuration": {
      "code_version": "v1", "prompt_version": "v1", "model": null,
      "parameters": {}, "corpus_version": null, "endpoint": "local"
    },
    "command": ["python", "adapters/app_adapter.py"],
    "import_file": null,
    "cost_per_call": 0
  }],
  "evaluators": [{
    "metric_id": "format",
    "grader": "code",
    "version": "v1",
    "command": ["python", "adapters/grade_adapter.py"],
    "cost_per_call": 0
  }],
  "limits": {
    "timeout_seconds": 60,
    "max_attempts": 1,
    "max_calls": 100,
    "max_estimated_cost": 0
  }
}
```

configurationはobject。例の各キーを持ち、版・接続先が不明ならnull。
parametersはobject。利用先固有の追加キーをconfiguration内に書ける。
モデル・プロンプト・コーパスの実体の同一性はアダプター側で保証する。
version等は空文字不可。variant_idとmetric_idはそれぞれ一意。
trials / max_attempts / max_callsは正の整数、timeoutは正の有限数。
cost_per_callは同じ任意通貨の非負有限数またはnull（不明）。
max_estimated_costは非負有限数。単価は再試行を含む1呼出しの上限見積りにする。
初版の並列数は1固定。SDKや非同期スケジューラを持たない。

commandかimport_fileの一方だけを指定する。import_fileは収集済みJSONL。
取込みでも全case_id×trial_id（1始まり整数）が揃う必要があり、重複・未知IDを拒否する。
行形式はcase_id / trial_id / status / output / evidence。
statusはcompleted / error。outputは任意JSON、evidenceはobject。
errorはoutput=nullとし、evidenceに取得できた診断を入れる。
取込みの単価は0。取得済み回答の生成費用・日時を捏造せず、元データの証拠へ残す。

evaluatorsは仕様の全metric_idを過不足なく指定する。
graderは仕様と一致、versionは空でない文字列。
humanではcommand=null、単価0。自動承認や人の判定の取込みは初版に含めない。
llmでは追加必須キーjudge_sha256に、仕様のjudgeをsort_keys=true、
ensure_ascii=false、separators=(",", ":")でJSON化したUTF-8のSHA256を書く。
アダプターへ渡すjudgeと校正対象の設定が同じであるという宣言であり、
実際のリモートモデルやプロンプトを検査するものではない。

planは何も作成・起動しない。最大呼出し数は全対象のmax_attempts分を見積る。
max_callsより多い計画、既知の費用が上限超過の計画は実行前に拒否する。
費用不明はplanで表示し、run / rescoreには--allow-unknown-costが必要。
再採点前はplanに--rescore-planを付け、生成を除いた計画を確認する。
実費・トークン数はアダプターがevidenceへ返す。実課金の上限は接続先で設定する。

## 記録と再開

experiment_id / case_id / variant_id / trial_id / metric_idが共通キー。
run_idは前三者とtrialから決定的に作る。採点はbatch_id（初期値initial）で分離する。
runはstatus、output、evidence、recorded_atを持つ。
scoreはdecision（pass / fail / unknown / not_applicable）、value（任意JSON）、
reason、evidence、status（completed / error / missing_evidence /
pending_review / interrupted / unavailable）とevaluatorの版・ハッシュを持つ。
metric.reportingがある指標はpass / fail時のvalueを有限数で保存する。
真偽値・数値文字列・object・nullは確定スコアとして拒否し、採点エラーにする。
unknown / not_applicableではnullを許す。判定と数値を相互に自動変換しない。
run失敗はscore.status=unavailable、decision=unknown。NAを自動推測しない。

manifestは初期計画、Python / OS、取得日時、構成設定、採点基準・問題一式・設定・
取込みファイル・commandの実行ファイルと第1引数にあるファイルのハッシュを保持する。
バッチ開始イベントにも採点用の仕様と評価器のハッシュ・設定を残す。
inputsには元の `criteria.json`・`cases/`・`config.json` を生バイトで保存し、
再開時に照合する。問題一式のハッシュは「ファイル名→生バイトのハッシュ」の対応表から作る。
PATHで解決する実行ファイル、第2引数以降のファイル、間接的に読むファイルと
外部サービスの実体は自動追跡しない。Pythonは第1引数にスクリプトを指定する。

eventsが正本。1行ごとflush / fsyncしてから次へ進む。
各行はpreviousとsha256のハッシュ連鎖で破損を検出する。署名・改ざん防止ではない。
answers.jsonlとscores.jsonlはeventsのrun / score行を同じ順で投影し、再開時に再生成できる。
完了記録は再実行せず、未完了intentはinterruptedに確定する。
通信結果が不明な呼出しの自動再試行はしない。再実行するなら新しいexperimentを作る。
明示的に終了した非0 / 不正応答だけmax_attemptsまで再試行する。
timeoutは子プロセスを止めinterrupted扱い。アダプターは子孫を切離して起動しない。
外部API処理の停止・厳密なexactly-onceは保証できない。

.lockは排他作成。中断後も残る場合は所有プロセスが終了したか確認してから除く。
破損・切れたJSONL、未知イベント、重複IDを拒否し、自動で行を捨てない。
inputsのスナップショットを含む記録を保全し、復元はコピーで試す。
応答の記録前に落ちた場合は再送せず、運用者が接続先の状況を調べる。

再開時は初期入力とコマンドファイルのハッシュ一致を必須とする。試験や設定を直したあとの
再開は拒否する。開始時の内容に戻す（原本は `inputs/` にある）か、新しく `run` する。
再採点では問題一式の生バイト一致、experiment_id・trials・構成一致を必須とし、
改定した仕様と評価器を別batchに保存できる。生成コマンドを実行しない。
元のrun / scoreは変更しない。同じbatchの設定変更は拒否する。
人のレビュー完了・再試行したいerrorの扱いも、新しい採点batchに記録する。

CLIのexitは0=処理完了（fail判定も含む）、1=事前検査・記録エラー、
2=runまたはscoreに未完了・証拠不足・人の確認待ちがある。
exit=0は全指標合格や採用可を意味しない。
