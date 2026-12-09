# 試験の形式 v2

試験はプロジェクトの `docs/evals/exam/` に置く（評価のルート `docs/evals` は変えてよい）。

```
docs/evals/exam/
  criteria.json        採点項目・採点基準・合格ライン（下記「採点基準」）
  cases/<case_id>.json 問題と模範解答。1問1ファイル（下記「問題」）
  notes.md             人が読む設計メモ
```

JSONはUTF-8で、インデントを付けた複数行で書く。試験は同じ場所を直し続ける。
別の版として複製しない（実行のたびに当時の原本の写しが実行フォルダに残る）。
この文書は採点基準と問題のみを定義する。実行結果・点数は含めない。
検証器 `scripts/evals.py` はPython標準ライブラリで動き、ファイルを変更せず、
結果JSONを標準出力へ返す。

## 採点基準

`criteria.json`。必須キーは以下。拡張は `metadata` に置き、それ以外の未知キーは誤記として拒否する。
表の文字列は空白だけにせず、未確定はnullとする。nullはdraftで残せるがreadyでは拒否する。
runnableで残せるのは「検証結果と確定」の持ち越し可の項目だけ。

| キー | 型・意味 |
|---|---|
| format_version | 整数2。形式変更時に更新する識別子 |
| spec_version / dataset_version | 空でない文字列。内容の改定時に変更 |
| status | draft / ready |
| objective | task / decision / owner の文字列またはnullを持つobject |
| review | 下記の承認記録。仕様・尺度・採否条件全体の確認 |
| metrics | 1件以上の下記指標 |
| release_policy | rule / unknown_handling / pending_handling の文字列またはnullを持つobject |
| metadata | 任意のobject |

### 承認記録

`{"status":"pending","by":null,"evidence":null}` または
`{"status":"approved","by":"確認担当者","evidence":"確認記録の場所と版"}`。
仕様と参照正解の各々に記録する。LLM指標では校正結果にも記録する。
承認の真正性・権限・正解内容の正しさは検証器では保証できない。
実際の人の確認前にapprovedと書かない。

### 指標

| キー | 型・意味 |
|---|---|
| metric_id | 一意な空でない文字列 |
| name | 任意。人が読む短い表示名。下記 |
| purpose | 測る失敗・判断目的（文字列またはnull） |
| target | answer / retrieval / trajectory / outcome / operations |
| grader | code / llm / human |
| evidence | 必要証拠を表す1件以上の文字列。例 output / retrieved_documents |
| requires_reference | 正解の参照が必要かを示す真偽値 |
| rubric / scale / pass_condition | 判定手順・尺度の全値と意味・閾値や合格条件（各文字列またはnull） |
| critical | 重大失敗として扱うかの真偽値 |
| applicability | どのケース・証拠条件で適用するか（文字列またはnull） |
| unknown_policy / not_applicable_policy | 証拠不足／適用外の条件と扱い（各文字列またはnull） |
| judge | llmだけ下記object。それ以外はnull |
| reporting | 任意。数値スコアの平均を使う場合の下記object |

尺度は二値・カテゴリ・数値等を選べる。数値は範囲・単位・方向、
カテゴリは各値の境界を説明する。検証器は自然言語の判定手順を実行しない。

nameは報告の指標列・列見出しに出す名前（例 `"必須事実の充足"`）。
空でない20文字以内で改行を含めず、仕様内で重複させない。
新規の仕様では全指標に書く。省略した既存仕様も検証・実行でき、報告はmetric_idを表示する。
nameも仕様の一部なので、追加・変更すると仕様のhashが変わり、変更前の実行とは比較条件不一致になる。

平均スコアが判断に有効な指標だけ、次を追加する。カテゴリ・任意JSONを
便宜的に数値へ変換しない。既存仕様は省略でき、その場合は合否を集計する。

```json
"reporting": {
  "label": "正確性",
  "unit": "スコア",
  "direction": "higher",
  "aggregation": "mean",
  "review_threshold": 0.5
}
```

label / unitは空でない文字列、directionはhigher / lower、aggregationはmean。
labelは既存仕様との互換用。報告はnameを優先するため、nameと同じ文字列を書く。
review_thresholdは有限数またはnull。higherでは閾値未満、lowerでは閾値超を
要確認とする表示上の前提で、正式なpass_conditionとは別。
数値の全範囲・意味と平均を使う理由をscale / notes.mdに書く。
閾値を根拠なく例の0.5で埋めず、未定ならnullにする。
reportingを変更した場合も仕様版と承認を更新する。

### LLM採点の定義と校正証拠

`judge` は model / parameters（object）/ prompt / prompt_version /
calibration を持つ。model・prompt・prompt_versionは文字列またはnull。
promptは採点プロンプト全文を入れる。
モデル名だけでなく温度等の再現に必要な設定をparametersに記録する。

`calibration` は未実施ならnull。実施済みなら以下を持つ。

- labels：期待する判定クラスの文字列配列。2クラス以上。
- min_class_agreement：0より大きく1以下の数値。業務担当者と事前に決める。
- samples：example_id / human_label / judge_label の文字列を持つobjectの配列。
- review：校正の承認記録。

検証用の人のラベルと、そのjudgeの固定版・設定で得た出力を記録する。
プロンプト調整に使った例を校正の検証例に再利用しない。
各human_labelクラスに1件以上必要で、各クラスの一致率が閾値以上か検査する。
judge_labelのunknown等もlabelsへ定義し、期待クラス内の不一致として数える。
数値尺度の場合は、人の判定との差の許容範囲をpass_conditionに定義し、
校正証拠にはその規則で区分した合格・不合格等のクラスを記録する。
証拠は外部で得たものを入力し、この検証器でjudgeは呼ばない。

## 問題

`cases/<case_id>.json` に1問ずつ置く。ファイル名はcase_idに `.json` を付けたものにする。
`cases/` には問題の `.json` だけを置く（先頭がドットのファイルは無視する）。
読み込み順はcase_idの昇順。
必須キー：case_id / group_id / split / task_type / input / metric_ids / reference。
任意キーはmetadata（object）のみ。

- case_id：全体で一意な空でない文字列。ファイル名になるので、`/` `\` `:`・先頭のドット・
  制御文字を使わない。追加時に既存IDを再採番しない。
- group_id：同一会話・派生例を束ねる空でない文字列。
- split：development / holdout / calibration。同じgroupや同じinputはsplitを跨がない。
- task_type：質問型・タスク種別の空でない文字列。型の分類は利用先で決める。
- input：空でないobject。複数ターンはmessages配列等を含む1ケースとして保持する。
- metric_ids：このケースに適用する指標IDの重複しない文字列配列（1件以上）。
- reference：正解不要の指標だけならnullを許す。それ以外は下記object。

### 参照正解

必須キーはすべて書く。内容未確定はdraftとして保存する。
資料から正解を作れないケースは `cases/` に入れず、notes.mdに保留として残す。

| キー | 型・意味 |
|---|---|
| expected_behavior | answer / refuse / clarify |
| expected_output | 期待する文章・数値・構造化値。単一出力を定めないときはnull |
| required_facts / required_documents / constraints / allowed_variations | 文字列配列。不要なら空配列 |
| sources | 根拠のid / version / locator（各文字列）のobject配列 |
| review | 人が確認した正解の承認記録 |

参照が必要な指標では、sourcesが空ならpending。
answerではexpected_outputかrequired_factsかrequired_documentsのどれかが必要。
refuse / clarifyはその期待動作が正解となるが、判断を支える根拠と承認は必要。
一般の要件・正解スキーマも、根拠の版と場所をsourcesへ記録できる。
取得できない文書の内容や引用を補わない。

## 検証結果と確定

`valid` は構造・参照整合のエラーがないこと。
`pending` は正解、基準、承認、校正等の未解決事項。
`runnable` はvalid=trueで、pendingが下表の持ち越し可だけのときtrue。
status=readyの仕様では、pendingが空のときだけtrue。
`ready` はstatus=ready、valid=true、pendingが空のときだけtrue。
statusは自動で昇格しない。

| 区分 | 項目 |
|---|---|
| 持ち越し可（人の確認・外部作業） | 仕様・正解・校正の承認記録（review）／reference.sourcesが空／judge.calibration（未実施・検証例不足・一致率未達）／objective.owner／適用ケースのない指標 |
| 実行に必須 | 上記以外のpendingすべて。objective.task / decision、release_policy、指標の内容、LLM指標のjudge、正解が要るケースのreference内容 |

draftの正常保存はexit 0でもready・runnableを意味しない。
`--require-runnable` の検査ではrunnableでなければexit 1。
status=readyまたは `--require-ready` の検査ではpendingがあるとexit 1。
ファイルがない・JSONが壊れている場合も診断を返してexit 1。

出力のsha256は、`criteria.json` の生バイトと、`cases/` の全ファイル（校正用を含む）の
「ファイル名→生バイトのハッシュ」の対応表を識別する。ファイルの列挙順には依らない。
承認後に内容が変われば版を更新してpendingへ戻す運用とする。
検証器は以前の承認対象との一致・人の署名・意味的重複・ルーブリックの妥当性までは検証しない。
