# 報告の入出力 v2

## 入力

比べる対象はコマンドの引数で渡す。

```bash
python scripts/report.py build [--root docs/evals] [--label ラベル] \
  --baseline "[ラベル=]variant_id@実行フォルダ[#batch_id]" \
  --with "[ラベル=]variant_id@実行フォルダ[#batch_id]" ... \
  [--metric-name metric_id=表示名 ...]
```

実行フォルダは `runs/` の下の名前で書く。`/` を含むときはパス（今いる場所から解決）として
扱い、別の場所の実験も指せる。batch_idを省くと `initial`。ラベルを省くと
`variant_id@実行フォルダ` がラベルになる。ラベルは一意。基準は `--baseline` で必ず明示し、
最新や最高得点を自動で選ばない。

`build` は評価のルート（既定 `docs/evals`）の下に `reports/<日時>[_ラベル]/` を作り、
報告と一緒に、何を並べたかを `config.json` として残す。その形は次のとおり。
`run` は実行フォルダ名、`path` は実行フォルダへの絶対パス。

```json
{
  "format_version": 2,
  "baseline": "基準",
  "sources": [
    {"label": "基準", "run": "20261209_113000", "batch_id": "initial", "variant_id": "a"},
    {"label": "候補", "run": "20261210_090000_add-c", "batch_id": "initial", "variant_id": "c"}
  ]
}
```

`metric_names`（`--metric-name` で渡す）は `{"metric_id": "表示名"}`。保存済み仕様に
nameもreporting.labelも無い指標の表示にだけ使い、仕様側の名前は上書きしない。
キーは保存済み仕様のmetric_id、値は空でない20文字以内で改行を含めない。
採点・集計・比較条件の判定とreport.jsonには影響しない。

```json
"metric_names": {"answer-reached": "回答到達"}
```

各実行フォルダにはmanifest.json、events.jsonl、inputs/が必要。
inputsには各batchのsnapshot JSONと原本（版2は `criteria.json` / `cases/` / `config.json`、
版1は `eval-spec.json` / `dataset.jsonl` / `execution.json`）を含む。
版1で保存した実験の記録も読める。版1と版2の実験を並べると、原本のハッシュが違うので
比較不可と表示する。answers.jsonl / scores.jsonlは参照しない。
保存済み仕様とケースが入力であり、別の「現在の仕様」を混ぜない。
仕様確定前（status≠ready）のbatchを含む履歴も読める。
元アプリやjudge、絶対パスの元ファイルを必要としない。

eventsのハッシュ連鎖、重複キー、参照先ID、manifestと初期batch、
snapshotと原本hash・内容を検査する。未知の形式・破損はexit=1。
.lockが残る実行中の記録も拒否する。元記録を変更して修復しない。
hashは破損検出であり、改ざん防止・人の承認の真正性の証明ではない。

期待集合はcalibration以外の各case.metric_ids×trials。
未記録runはnot_run、未記録scoreはnot_scored / unknownとして補完する。
再採点が部分的でも、他batchの判定で埋めない。
runの実行エラーはscoreのunknown / unavailableと別に表示する。

## 実測値

既存のrun.evidenceに次の任意形式がある場合だけ集計する。
アダプターが実測した値を保存する。reportは測定や換算をしない。

```json
{
  "operations": {
    "latency": {"value": 1234, "unit": "ms", "scope": "target_request"},
    "cost": {"value": 0.002, "unit": "USD", "scope": "generation_only"}
  }
}
```

valueは非負有限数、unit / scopeは空でない文字列。
completedのrunだけ、指標数で重複させずに集計する。
unit / scopeの組ごとにcount / mean / sumを出す。異なる組は合算しない。
時間のsumは測定値の総和であり、壁時計の実験所要時間ではない。
失敗呼出しやjudge費用は含まないため、請求総額として使わない。
未取得・不正形式はmissingに含む。計画のcost_per_callを実費へ変換しない。

## 出力

- report.xlsx：左からOutput_Summary、Output_Comparison、Calc、Raw Data。
  サマリーは指標別平均／合格率と色の凡例。取得状況はCalcだけに保持する。
  比較表はID・入力・各構成の回答と
  指標別スコアを横並びにし、複数試行なら試行列を付ける。
  構成の切替位置に塗り・罫線・数式のない空白列を1列入れる。
  比較表に前提値表は置かず、閾値はCalcのセルを指す定義名で色付けに使う。
  Calcは前提値・有効性・集計・ケース計算を所有し、出力はその結果を参照する。
  右端は判定・実行・条件・保存原文。数式は置かない。
  右側か同シートだけを参照する。単一構成でも回答確認を残し、自己比較しない。
  出力には初期計算値のキャッシュとExcelの自動再計算設定を持たせる。
  選択batchの仕様スナップショットがreadyでない構成があれば、
  Output_Summaryの注記に「仕様確定前の暫定結果」と構成名を出す。
- report.json：summaries / aggregates / cases / review / records / sources。
  summariesのprovisionalは選択batchの仕様がreadyでないときtrue。
  aggregates / casesのnumericは明示定義された数値指標の平均・観測数・欠損数・
  母標準偏差・要確認件数。定義なしではnull。casesのdelta_scoreは同条件の平均差。
  recordsは期待される判定ごとの入力、参照、回答、理由、証拠、共通IDを持つ。
  sourcesは選択元、比較条件、設定、環境、最終イベントhashを保持する。
- report.md：構成ごとの重大失敗・判定不能・条件不一致と最終判断保留。
  暫定結果の構成があれば、その旨を表の前に1行出す。

比べる対象が読めないときは、レポートフォルダを作らずに exit=1 で止まる。exit=0は生成完了であり、全件合格・採用承認ではない。
同じ保存記録と設定からは同じreport.jsonを得る。
ExcelのZIPメタデータ等のバイト一致は要求しない。
Excelセルは型を区別し、分母0の比率は空欄、式のような回答も文字列として保存する。
長文の分割はUTF-16で30,000単位ごと。原記録の分割番号で復元できる。
Excelが表せない制御文字は可視エスケープし、JSONに元値を保持する。

## Excel内の参照・編集

元データ内の判定ブロックは1期待判定1行、実行ブロックは1期待run1行。
指標数によって費用や実行完了件数を重複計上しない。
重大は1/0で表示し、未取得の実測項目は「未取得」、原記録のnullは「null」で表す。
完全な値は元データ内の保存原文ブロック・report.jsonに保持する。
単価見積りで穴埋めせず、数値・単位・区間・実行完了が揃った実測だけ集計する。

保存判定、実行/採点状態から集計上の合否を計算する。
未完了はunknown、未知の判定文字列も集計上は判定不能に含める。
指標名は仕様のname、reporting.label、metric_names、metric_idの順で決める。
複数構成では基準構成を先頭に、最初に定義が見つかった構成の名前を全構成で使う。
別の指標と同じ名前になったら「名前（metric_id）」で区別する。
purposeは見出しに使わず、Calcの指標別の前提値の「説明」列に置く。
Output_Comparisonは1行1ケース1試行。構成ごとに回答と各指標をまとめる。
reportingがある指標は数値、ない指標は確定pass=1 / fail=0、未確定・NAは空欄。
summaryの数値平均は適用対象の全試行の数値が揃った場合だけ出す。
旧仕様は保守的合格率を出し、任意JSONのvalueを数値尺度と推定しない。
費用・時間は取得された実測の平均と取得数を表示し、異単位・範囲を混ぜない。
改善/悪化は仕様のhigher / lowerで色分けする。異条件には比較色を付けない。
Calcの指標別閾値で要確認件数と比較表の赤色を再計算する。
閾値未設定では任意の初期値を補わず、正式な合否判定も書き換えない。
独立試行番号を統計的な対とはみなさない。原判定・期待回答・理由はRaw Data。
サマリーに採否・判断理由の記入欄は置かない。結果から採用を自動承認しない。
新しい構成・ケース・指標・タスク区分・単位/測定範囲の追加は再生成する。
既存行の値の編集はExcel内の集計だけに反映し、元の採点やJSONは上書きしない。
