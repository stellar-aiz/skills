# 監査プロンプト（subagent 用の雛形）

1 クラスタ（5〜7 文書）につき 1 subagent。モデルは `sonnet` を明示指定する。read-only。`<...>` を埋めて渡す。

```
Repo: <repo-root>（現在のコードを正典とする）。READ-ONLY: 何も編集しない。

次の文書を 1 本ずつ全文読み、claim 単位で現在のコードと突合せよ:
- <path 1>
- <path 2>
...

裏取りに使うもの: ファイルパスと関数・クラス名の実在（grep / find）、CLI の verb と flag（`--help` を実行してよい）、
テスト（何を固定しているか）、Issue の状態（`gh issue view N --json state,title`。呼び出しは 10 回まで）、
git log（いつ消えたか）。<repo 固有の正本があればここに: 例 設定 schema のファイル、ステージ定義の置き場>

文書ごとに、次の形式で報告せよ:

### <path>（<size>KB）
- 種別: decision / plan / investigation-report / evaluation / guide
- 現行性: CURRENT / PARTIALLY_STALE / OBSOLETE
- まだ効いている決定・不変則（コードから読めない「なぜ」を含むもの）: 1 行ずつ
- 陳腐化した記述: 「文書は X と言う → コードは Y（path:line）」の形で 1 行ずつ
- 実装済みなのに「計画」として残っている部分:
- この文書をコード・テスト・他文書から参照している箇所: grep の結果
- 圧縮案: 3KB 以内に残すもの（決定 / なぜ / 正本のコードへのポインタ / 1 段落の経緯）と、丸ごと落とせる節
- 推奨: KEEP / COMPACT / MOVE_TO_HISTORY / MARK_OBSOLETE / DELETE

推測しない。裏取りできなかった claim は「未検証」と書く。最後にクラスタ全体の要約を、main が仕分けに使える重要度順で書く。
```

## 手順書（guide）向けの追加指示

手順書は「今のコードで正しいこと」が要件なので、claim ごとに verdict を CURRENT / STALE / WRONG / UNVERIFIED で返させ、WRONG には**そのまま貼れる修正文**を付けさせる。外部向け文書（セキュリティ説明等）には「コードがやっているのに文書が黙っていること」の列挙も求める。手順書の突合はコード側のバグを見つけることがある（手順どおりに実行すると落ちる）。その場合は再現手順と根拠を書かせ、文書の修正とは分けて報告させる。

## 監査結果の受け取り方

- 要点（仕分けに効くものだけ）を scratch ノートに写す（長い session では監査結果が context から落ちる）
- 「実装済み」「未実装」「CLOSED」の判定は、削除や書き直しの前に自分で `gh issue view` と grep で再確認する
- 監査が「KEEP」と言った文書も、サイズが目安（3KB）を大きく超えていれば COMPACT の候補に戻す
