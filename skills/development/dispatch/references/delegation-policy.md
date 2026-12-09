# 委譲契約（`/dispatch`）— delegation policy

`/dispatch` が所有する委譲契約。「どの model に・どの並びで・どうレビューするか」をここに
固定化し、会話ごとの手書きプロンプトで判断が揺れるのを防ぐ。main loop（高価な model）は
**判断**だけを担い、**労働**は安価な model の subagent に振る — この分離が本契約の背骨。

## 1. model 選定ポリシー

本節は model tier（`haiku` / `sonnet` / `opus`）を `/dispatch` の phase に割り付ける。

| 層 | 担当 | 例 |
|---|---|---|
| **判断** | **main loop（委譲しない）** | 計画承認 / diff 検証 / BLOCKED 判定 / 仮解釈の採用 / dispatch report 作成 |
| **実装コア・設計判断を含む層** | **opus** | 機能実装、リファクタ、設計上の選択を伴う修正 |
| **tests / docs / 機械的変更** | **sonnet** | テスト記述、ドキュメント更新、rename・設定追記・フォーマット |
| **調査・読解** | **sonnet** | 関連コードの Explore 調査、影響範囲の割り出し |
| **機械的検証・収集** | **haiku** | テスト実行、AC タグ消化確認、lint、Playwright 実行、ファイル列挙 |

- **subagent 起動時の model 明示は必須**。省略すると subagent は main-loop model を継承する。
  Fable セッションでは subagent も Fable で走り、委譲のコスト削減目的が自壊する。
- 境界例は「外したときの手戻りコスト」で判定する: 設計をやり直す羽目になるなら opus、
  読み直すだけなら sonnet、再実行で済むなら haiku。
- **検証を実装と同じ subagent に抱かせない**。検証は判断を含まない収集なので phase を
  分けて haiku に落とす。分けないと tier が opus / sonnet に偏る。
- **subagent からユーザへの対話（AskUserQuestion 等）は届かない**。ユーザ判断が要る局面は
  subagent に構造化して返させ、main loop が中継する（レビューと BLOCKED 中継は main loop の仕事）。

## 2. トポロジ判断

委譲前にタスク間の**結合度分析**を行い、次の 3 経路から選ぶ:

| 結合度 | トポロジ | 実装手段 |
|---|---|---|
| **直列**（後段が前段の成果物を読む） | 逐次委譲 | Agent tool を順に起動。同一 agent への文脈継続は **SendMessage**（新規 Agent 起動は文脈を失う） |
| **独立並列**（触るファイル・AC が互いに素） | fan-out | Dynamic Workflows の `parallel()` ＋ **worktree 分離**。同一 worktree への並列書き込みは禁止 |
| **混成**（並列フェーズの間に判断が要る） | phase 分割 | Workflow を phase ごとに分割し、**phase 間で main loop が判断を挟んで継ぐ**（Workflow はスクリプトが決定論的に走り切るため、途中で判断を挟めない） |

- **既定は直列**（最も安全）。並列化は独立性が裏取りできたときだけ選ぶ。
- 選んだトポロジと根拠は dispatch report §3（model 割当と委譲実績）に記録する。

## 3. 自律レビュープロトコル

人承認ゲート（tackle の修正計画 / diff 承認）を main loop のレビューで代行する手順:

1. **構造化計画の要求** — subagent には作業着手前に、固定 schema の計画を返させる:
   **読了宣言**（tackle の SKILL.md を読了した旨） / 変更対象ファイル一覧 /
   各変更の概要 / 満たす受け入れ条件 ID（AC-n） / 非自明な設計判断。
2. **承認 / 差戻し** — main loop が Issue の受け入れ条件に照らして判定する。差戻しは
   「どの AC からどう逸脱しているか」の具体的指摘を添えて返す。
3. **差戻し上限 2** — 2 回の差戻しで計画が受け入れ条件に整合しない場合、
   **`BLOCKED[STATE]`** として停止する（interaction-contract §1.2 形式で報告）。
4. **完了報告も構造化** — subagent には完了時に AC-n ごとの消化状況 / 触ったファイル /
   残課題 / **作成した PR が `pr-body.{ja,en}.md` template の固定セクション構成に
   従っているか** / **UAT レポートを PR コメントに投下し `uat-comment.{ja,en}.md` の
   固定 6 セクション構成に従っているか** / **tackle の品質パス（`/simplify` 相当）を
   実行したか（skip した場合はその理由）** を返させる。main loop は `gh pr view` で本文を、
   `gh pr view --json comments` で UAT レポートを照合してから承認する。
   dispatch report §3 の材料になる。
5. **作業 worktree の絶対パスを毎回明記** — 委譲プロンプトには初回・継続（SendMessage）を
   問わず、作業 worktree の絶対パスを毎回書く。subagent は継続時に作業場所の文脈を保持して
   いる保証がなく、同名の別チェックアウト（メインリポジトリ等）を誤編集しうる。完了報告には
   編集ファイルの**絶対パス**を返させ、main loop がそれを worktree 配下と検証してから承認する。
6. **委譲プロンプトに tackle SKILL.md の所在を毎回明記** — §3-5 の worktree 絶対パス明記と
   同型のルールとして、委譲プロンプトには毎回 tackle SKILL.md のロード手順
   （Skill tool 経由の起動を優先し、それができなければ main loop が解決した install 先の
   絶対パス〈例: `.claude/skills/tackle/SKILL.md`〉を Read するフォールバック）を
   明記する。subagent が SKILL.md 本文を確実にロードすることを委譲契約として保証するため。
7. **委譲プロンプトに pr-body / uat-comment 固定見出しを直貼り** — PR 作成を含む委譲では
   `pr-body.{ja,en}.md`、UAT 実行を含む委譲では `uat-comment.{ja,en}.md`
   （いずれも consumer repo の `project_common_language` で解決、既定 `ja`）の
   固定セクション見出しを委譲プロンプト自体に verbatim で書く。§3-4 の完了報告
   （自己申告）と `gh pr view` 照合だけに依存しない — 間接参照のロード保証（§3-6）は
   長い作業の後で減衰するため、作成時点の contract をプロンプト内に持たせる。

- 機械的検証（テスト実行・AC タグ消化確認）は §1 に従い安価な agent に委譲してよい。
  ただし**判断（承認・差戻し・BLOCKED 判定）は main loop のみが行う**。検証結果の解釈を
  subagent に委ねない。

## 4. engine 選定

§1 が「どの model に」を決めるのに対し、engine は「どの実行系に」を決める軸。
**model 割当は同一 quota プール内の振り替えでしかない**ため、プールそのものを
分散させたいときは engine を替える。

経路は両 engine とも main loop → Agent tool の subagent → 実行系とする。

| engine | 適用 | subagent の割当 | 内部の実行系 |
|---|---|---|---|
| **claude**（既定） | 常時 | §1 の model 割当 | Claude |
| **codex** | `--codex` の tackle 労働のみ | `model: haiku` 明示のドライバ | ローカル Codex CLI（`codex exec`）。起動は `codex-lane.md` §4 |

- **契約は `codex-lane.md` が正**（本ファイルには再掲しない）。phase 構造・起動コマンド・
  prompt 先貼り義務・劣化の返し方・白状義務はすべてそちらを読む。
- **engine を替えても §1 の判断層と §3 の自律レビュープロトコルは不変**。codex lane の
  phase 境界は §3 の承認 / 差戻しにそのまま対応する（phase A の返答をレビューし、
  差戻しは phase A の再実行、上限 2 も据え置き）。
- **§3-5〜3-7 の先貼り義務は engine を問わず適用される。** codex は Skill tool を
  持たないため、SKILL.md のロード手順・worktree 絶対パス・出力 template の固定見出しを
  prompt に verbatim で埋める必要性はむしろ高い。
