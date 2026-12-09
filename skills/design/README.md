# design family

画面（UI）を考えるときに、「何を、どの順で考えるか」を揃えるためのスキル群。
ユーザからの聞き取りを重視し、成果物は手元で開いて押して試せる HTML の mock。
共通契約（`contracts/`）は持たず、各スキルが自己完結する。

## 含まれるスキル

| スキル | 対象 | 出すもの |
|---|---|---|
| `prototype` | 新しく作る画面 | 5 段階を聞き取りで埋め、押して試せる HTML の mock を出す |
| `brushup` | 既にある画面 | 現状を 5 段階に当てはめ、抜けを聞き取り、現状と改善案を切り替えて比べられる HTML を出す |

どちらもコードを変更しない。mock は一時領域に置き、リポジトリには保存しない。

## 5 段階の流れ

1. 誰が、どんな状況で、何を達成したいかを決める。
2. そのために必要なものと、不要なものを分ける。
3. 情報と操作を、頻度と重要度で階層にする。
4. 画面上の配置と見た目を決める。
5. 実際の利用者で確かめ、前の段階へ戻る。

下の「調べた主張」のうち、考える順序のモデル（Garrett の 5 段階、ダブルダイヤモンド、
ISO 9241-210、Norman の行為の 7 段階）に共通する順序をまとめたもの。原典にこの
5 段階がそのまま書かれているわけではなく、正しさを保証する手順でもない。

5 段階は 2 つの SKILL.md がそれぞれ本文に持つ。直すときは両方を揃える。

### 聞き取りの濃淡

| 段階 | 進め方 |
|---|---|
| 1・2 | 必ずユーザに聞く。答えが揃うまで先へ進まない |
| 3 | スキルが案を出す |
| 4 | mock で見せて、ユーザに確認する |
| 5 | 「依頼者が案に合意した」と「実際の利用者で確かめた」を分けて記録する |

型が無いと飛ばされやすいのは段階 2。設定を「どこへ畳むか」（段階 3）の議論が先に立ち、
「そもそもこの画面に要るか」が問われない。

### 当てはめの例

ある開始画面の改善案を当てはめた例（特定のプロダクトの事例を一般化したもの）。

| 段階 | 答え | 状態 |
|---|---|---|
| 1. 誰が・状況・目的 | 利用者が、会議直前の短い時間で、記録が残る状態にしたい | 書かれている |
| 2. 要る・要らない | 開始に要るのは主ボタンと言語。端末共通の設定がこの画面に要るかは未検討 | 未確認 |
| 3. 階層 | 会議ごとの操作を前面に、端末共通の設定を「詳細設定」に畳む | 提案の中心 |
| 4. 配置と見た目 | 1 行の要約、標準の印 | 提案に含まれる |
| 5. 確かめる | 実装後に報告者の実機で見てもらう | 案の段階での確認は無い |

## mock を Issue にする

mock に合意したあと、同じ会話のまま起票すれば、聞き取った内容がそのまま起票の材料に
なる。development family を導入している場合は、その起票スキルを引数なしで呼ぶ。
design family は development の導入を前提にしない。

## 調べた主張

「この順で考えれば正しい UI になる」と実証された単一の思考フローは見つからなかった。あったのは次の 3 種類。

### 1. 考える順序のモデル

| 主張 | 提唱 | 何を、どの順で考えるか |
|---|---|---|
| UX の 5 段階 | Jesse James Garrett『The Elements of User Experience』（2002） | 戦略 → 要件 → 構造 → 骨格 → 表層。抽象から具体へ進み、下の層が決まらないまま上の層を決めない。厳密な一方通行ではなく、行き来を前提にしている |
| ダブルダイヤモンド | 英国 Design Council（2003〜2005 頃） | 発見 → 定義 → 展開 → 提供。前半で「解くべき課題」を広げて絞り、後半で「解き方」を広げて絞る |
| 人間中心設計 | ISO 9241-210（現行は 2019 年版） | 利用状況の理解 → 要求の明確化 → 設計案の作成 → 要求に対する評価。目標に達するまで繰り返す |
| 行為の 7 段階 | Don Norman『The Design of Everyday Things』 | 利用者の行為を「実行の 4 段階」と「評価の 3 段階」に分ける。何をすればよいか分からない溝（実行）と、どうなったか分からない溝（評価）を小さくする |

### 2. 評価の原則

- **Nielsen の 10 ヒューリスティクス**（1990 年に作成、1994 年に 10 項目へ整理）：状態の可視化、一貫性、エラー防止、「美的で最小限の設計」など。画面を点検するときに使う。
- **Shneiderman の 8 つの黄金律**（『Designing the User Interface』、1980 年代半ば）：一貫性、有益なフィードバック、操作の取り消しやすさ、短期記憶の負担を減らす、など。本人も「領域ごとに検証と調整が要る」と断っている。
- **段階的開示（progressive disclosure）**：大半の人が必要とする少数だけを先に見せ、高度な選択肢は 1 クリック奥に置く。10 項目そのものではなく、「最小限の設計」などの適用として説明される。

### 3. 実験に基づく法則

- **Hick-Hyman の法則**（1952〜53）：選択肢が増えるほど反応に時間がかかる。元の実験は「何を選ぶか分かっている人の反応時間」を測ったもので、「選択肢を減らせば迷いが減る」と読むのは拡大解釈だという批判がある。
- **Fitts の法則**（1954）：対象が遠く小さいほど、到達に時間がかかる。よく使う操作を大きく、近くに置く根拠になる。
- これらは統制された条件での平均的なふるまいを記述したもので、設計の処方箋ではない。

### 調べ方の限界

- 確認できたのは二次情報が中心で、原典（書籍・規格・論文）の本文は開いていない。年号は出典によって食い違うものがある（Garrett の図は 2000 年とする出典もある。ダブルダイヤモンドの公開年は 2004 年と 2005 年の両方がある。Shneiderman の黄金律は 1985 年と 1986 年の両方がある）。
- ISO 9241-210 の 4 つの活動の名前は、規格の本文ではなく、それを説明する論文から取った。
- Hick、Hyman、Fitts の原論文には到達していない。
- Hick の法則への批判は、1 つの出典だけに基づく。

## 出典

考える順序のモデル
- [The Elements of User Experience（Boxes and Arrows の書評）](https://boxesandarrows.com/the-elements-of-user-experience/)
- [The 5 elements of UX design explained（UX Design Institute）](https://www.uxdesigninstitute.com/blog/5-elements-of-ux-design/)
- [The Elements of User Experience 要約](https://summaries.muthu.co/posts/creativity_and_innovation/the-elements-of-user-experience)
- [History of the Double Diamond（Design Council）](https://www.designcouncil.org.uk/resources/the-double-diamond/history-of-the-double-diamond/)
- [Framework for Innovation（Design Council）](https://designcouncil.org.uk/our-resources/framework-for-innovation)
- [ISO 9241-210:2019（ISO）](https://www.iso.org/standard/77520.html)
- [ISO 9241-210 の活動を説明する論文（CORE）](https://core.ac.uk/download/288378257.pdf)
- [The Design of Everyday Things（Wikipedia）](https://en.wikipedia.org/wiki/The_Design_of_Everyday_Things)
- [Seven stages of action（Wikipedia）](https://www.wikipedia.com/wiki/Seven_stages_of_action)

評価の原則
- [10 Usability Heuristics for User Interface Design（NN/g）](https://www.nngroup.com/articles/ten-usability-heuristics/)
- [Nielsen's Heuristics（The Decision Lab）](https://thedecisionlab.com/reference-guide/design/nielsens-heuristics)
- [Usability heuristics（概念メモ）](https://concepts.dsebastien.net/concept/usability-heuristics/)
- [Progressive disclosure（echai.ventures）](https://echai.ventures/startingup/r/progressive-disclosure--r-progressive-disclosure)
- [The Eight Golden Rules of Interface Design（Shneiderman、メリーランド大学）](https://www.cs.umd.edu/~ben/goldenrules.html)

実験に基づく法則
- [Laws of UX](https://lawsofux.com/index.md)
- [Laws of UX（英国教育省のデザインガイド）](https://accessibility.education.gov.uk/profession-guidance/interaction-design/laws-of-ux)
- [UX laws part 2（Adobe）](https://xd.adobe.com/ideas/guides/comprehensive-guide-ux-design-ux-laws-part-2)
- [Laws of UX（UI/UX Atlas）](https://uiux-atlas.pages.dev/lessons/foundations/laws-of-ux)
