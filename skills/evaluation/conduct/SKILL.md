---
name: conduct
description: Evaluation run. 実行可能な評価仕様でLLM構成を実行・採点し、中断再開や保存済み回答の再採点をするときに使う。
---

# 評価を実行する

1. 試験（`docs/evals/exam/`）と、対象構成の呼出し方法または収集済み回答を読む。
   `references/protocol.md` に従い、プロジェクトに 1 つの `docs/evals/config.json`
   （候補・採点係・試行数・上限）を書く。候補が増えたら同じファイルに書き足す。
   相対パスは `docs/evals/` から解決する（例 `adapters/app.py`）。
   仕様のrunnable検査が通らなければ、未確定事項を返す。自分で承認を補わない。
   statusがready以外の仕様では、plan / run / resume / rescoreの出力に
   `provisional`（暫定である旨）と `unresolved`（未確定事項）が付く。
   計画の提示と完了報告で、暫定であることと未確定事項を利用者に伝える。
2. 各構成のモデル・プロンプト・コード・コーパス版、接続先、状態初期化、
   タイムアウト、独立試行数と再試行上限、費用見積りを確認する。
   秘密は環境変数等で渡し、引数・設定・回答・ログに含めない。
   実アプリへの送信と採点器の呼出しは、ユーザーが認めた範囲で行う。
3. `python scripts/execute.py plan [--root docs/evals] [--variants a,b]` を実行し、
   構成×ケース×試行、採点件数、最大呼出し数、接続コマンド、費用上限見積りを示す。
   見積り不明なら不明と伝え、実行の意向を確認してから
   `--allow-unknown-cost` を使う。予算は見積り制御であり実課金の保証ではない。
4. `python scripts/execute.py run [--variants a,b] [--label ラベル]` で実行する。
   実行フォルダ `runs/<日時>[_ラベル]/` ができ、その時点の設定の写しが
   `config.json` として残る。`--variants` で今回走らせる候補を選べる（既定は全部）。
   中断したら `python scripts/execute.py resume RUN_DIR` で再開する。試験か設定を
   直したあとの再開は拒否されるので、開始時の内容に戻すか、新しく `run` する。別プロセスで同じケース全体を渡すので、
   複数ターン内の履歴を保ちつつ、外部アプリのsessionをケース・試行ごとに初期化する。
   アダプターの実装は `references/adapter-guide.md` を読む。
   数値集計を定義した指標のvalueは有限数で保存し、文字列や合否から補わない。
   実測の費用・時間は単位・測定範囲とともにrun.evidence.operationsへ残す。
5. 成果物と診断を確認する。回答の引用一覧を実際の取得ログとして扱わない。
   証拠不足はunknown、human待ちはpending_review、エラーはerrorとして残る。
   未完了の呼出しはinterruptedとなり、自動再送しない。
   `.lock` が残ったら実行プロセスの終了を確認し、そのロックだけ除いて再開する。
6. 再採点は採点基準と、必要なら `docs/evals/config.json` の採点係を直す。
   候補と試行数は実行時の写しのまま、採点係と上限は今の設定を使う。
   `python scripts/execute.py plan RUN_DIR --rescore-plan`
   で生成を除いた呼出し数と費用を確認してから、
   `python scripts/execute.py rescore RUN_DIR BATCH_ID`
   を使う。同じ問題の保存済み回答を使い、新しいバッチへ追記する。
   同じbatchの再開では設定を変更しない。新規生成は行わない。
7. 暫定実行を確定評価へ上げるとき、仕様側だけの確定（承認・校正）なら
   `spec_version` を上げたready仕様で再採点する。正解の承認・根拠の追記で
   問題が変わると再採点は拒否されるので、ready仕様で新しく `run` する。
   回答を再生成しないなら、暫定実行の `answers.jsonl` から構成ごとに
   case_id / trial_id / status / output / evidence を取り出して `import_file` にする。

## 引渡し

実行フォルダ `runs/<日時>[_ラベル]/` に次が残る。

- `config.json`：実行時点の設定の写し（選んだ候補だけ、実験IDは実行フォルダ名）。
- `manifest.json`：構成・環境・計画・入力ハッシュ・版。
- `answers.jsonl`：構成×ケース×独立試行の回答・観測証拠・実行状態。
- `scores.jsonl`：バッチ×run×指標の判定・値・理由・証拠・評価器識別子。
- `events.jsonl`：呼出しintent・応答・run・scoreの追記記録。
- `inputs/`：開始時と再採点バッチの、試験と設定の写し。

完了件数、判定内訳、error / interrupted / pending_review / unknownを報告し、
残る業務判断を明示する。形式と復旧の制約は
`references/protocol.md` の「記録と再開」を読む。
