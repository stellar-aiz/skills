# dispatch report — 完全形（ローカル HTML）

`/dispatch` Step 4 が走り切った後に `/tmp/dispatch-{N}-report.html` として**書き出す**最終
レポートの正本。読み手は**事後レビューする人**。人ゲートを省いたことへの対価として、
本来なら人に聞いていた問いと委譲の実績を全て白状する。chat には verdict 一行 ＋
ファイルパスだけを出す（PR コメントへの投下はユーザ指示がある場合のみ。UAT レポートは
uat が既に投下済みなので二重投下しない）。

言語は consumer repo の `project_common_language`（既定 `ja`）で解決し、`en` は
`dispatch-report.en.md` を使う。
**固定セクション**（分岐で構成を変えない。空節は省略せず「特になし」）。

生成した 1 PR ぶんの **PR カード**（summary / UAT バッジ / diff 規模 / 独断白状）を含める。
この PR カードは fleet report の PR カードと**同一部品**で、**デザインの正本は
`fleet-report.{ja,en}.md` の「PR カード（変更グループカード）」節**。ここは自己完結の
ため同じ markup を持つが、変更時は fleet 側を正として揃える（二重定義の解消は
スキルが自分のディレクトリだけで完結する制約下での妥協）。

## 単体 HTML ファイルとしての制約（必ず守る）

- 自己完結: CSS/JS はインライン、外部 fetch/webfont/CDN に依存しない。UAT evidence
  （GitHub の画像）はホットリンクせず、カードには PR / UAT コメントへのリンク導線を置く。
- テーマ追従（`prefers-color-scheme` ＋ `:root[data-theme]` 両方向）。
- 横スクロール禁止（表・diff は `overflow-x:auto` コンテナ内でだけ）。

## HTML 完全形（`{...}` を埋めて書き出す。完全な単体ファイルとして `<!DOCTYPE html>` から書く）

```html
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>dispatch report — Issue #{N} → PR #{M}</title>
<style>
  :root {
    --ink:#0f1720; --ink-soft:#48525c; --paper:#f6f8fa; --surface:#ffffff;
    --surface-2:#eef2f6; --line:#d8e0e7; --accent:#0e7aa6;
    --pass:#1a7f37; --fail:#cf222e; --blocked:#9a6700; --skip:#57606a; --risk:#bc4c00;
    --pass-bg:#e6f4ea; --fail-bg:#fce8e9; --blocked-bg:#fbf0d9; --skip-bg:#eceff2; --risk-bg:#fbe9dc;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --ink:#e8eef3; --ink-soft:#9aa7b2; --paper:#0c1116; --surface:#131a21;
      --surface-2:#1b242d; --line:#28323c; --accent:#3aa7d0;
      --pass:#3fb950; --fail:#f85149; --blocked:#d1a54a; --skip:#8b949e; --risk:#db6d28;
      --pass-bg:#132a1b; --fail-bg:#2d1518; --blocked-bg:#2b2410; --skip-bg:#1b232b; --risk-bg:#2c1a0f;
    }
  }
  :root[data-theme="light"] {
    --ink:#0f1720; --ink-soft:#48525c; --paper:#f6f8fa; --surface:#ffffff;
    --surface-2:#eef2f6; --line:#d8e0e7; --accent:#0e7aa6;
    --pass:#1a7f37; --fail:#cf222e; --blocked:#9a6700; --skip:#57606a; --risk:#bc4c00;
    --pass-bg:#e6f4ea; --fail-bg:#fce8e9; --blocked-bg:#fbf0d9; --skip-bg:#eceff2; --risk-bg:#fbe9dc;
  }
  :root[data-theme="dark"] {
    --ink:#e8eef3; --ink-soft:#9aa7b2; --paper:#0c1116; --surface:#131a21;
    --surface-2:#1b242d; --line:#28323c; --accent:#3aa7d0;
    --pass:#3fb950; --fail:#f85149; --blocked:#d1a54a; --skip:#8b949e; --risk:#db6d28;
    --pass-bg:#132a1b; --fail-bg:#2d1518; --blocked-bg:#2b2410; --skip-bg:#1b232b; --risk-bg:#2c1a0f;
  }
  * { box-sizing:border-box; }
  body { margin:0; }
  .wrap { max-width:900px; margin:0 auto; padding:20px 20px 64px;
    font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
    color:var(--ink); background:var(--paper); line-height:1.6; font-size:15px; }
  .mono { font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
  .tnum { font-variant-numeric:tabular-nums; }
  .eyebrow { font-size:11px; letter-spacing:.12em; text-transform:uppercase; color:var(--accent); font-weight:700; }
  h1 { font-size:22px; margin:2px 0 2px; text-wrap:balance; }
  h2 { font-size:16px; margin:30px 0 10px; padding-bottom:6px; border-bottom:1px solid var(--line); }
  .verdict { font-size:13px; color:var(--ink-soft); margin:6px 0 4px; }
  .prcard { background:var(--surface); border:1px solid var(--line); padding:16px 18px; margin:14px 0; }
  .prcard > .top { display:flex; flex-wrap:wrap; align-items:baseline; gap:8px; }
  .prcard .prno { font-weight:700; } .prcard .prno a { color:var(--accent); text-decoration:none; }
  .prcard .prno a:hover { text-decoration:underline; }
  .prcard .sum { flex:1 1 260px; }
  .badges { display:flex; flex-wrap:wrap; gap:6px; margin:10px 0; }
  .badge { font-size:11px; font-weight:700; padding:2px 9px; border:1px solid transparent; white-space:nowrap; }
  .b-kind { background:var(--surface-2); color:var(--ink-soft); border-color:var(--line); }
  .b-pass { background:var(--pass-bg); color:var(--pass); } .b-fail { background:var(--fail-bg); color:var(--fail); }
  .b-blocked { background:var(--blocked-bg); color:var(--blocked); } .b-skip { background:var(--skip-bg); color:var(--skip); }
  .b-risk { background:var(--risk-bg); color:var(--risk); }
  .intent .label { font-size:11px; letter-spacing:.1em; text-transform:uppercase; color:var(--ink-soft); font-weight:700; }
  .diffbar { display:flex; align-items:center; gap:8px; margin:8px 0; font-size:12px; }
  .diffbar .track { flex:1 1 120px; height:8px; overflow:hidden; display:flex; background:var(--surface-2); }
  .diffbar .track > .a { background:var(--pass); } .diffbar .track > .d { background:var(--fail); }
  .approve { display:flex; align-items:center; gap:8px; margin-top:12px; padding-top:10px; border-top:1px dashed var(--line); font-size:13px; color:var(--ink-soft); }
  .approve input { pointer-events:none; }
  .tablewrap { overflow-x:auto; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { border:1px solid var(--line); padding:6px 9px; text-align:left; vertical-align:top; }
  th { background:var(--surface-2); font-size:12px; }
  tbody tr { transition:background-color .15s cubic-bezier(.16,1,.3,1); }
  tbody tr:hover { background:var(--surface-2); }
  ul { margin:6px 0; } a { color:var(--accent); }
  @media (prefers-reduced-motion: reduce) { * { transition:none !important; animation:none !important; } }
</style>
</head>
<body>
<div class="wrap">
  <div class="eyebrow">dispatch report</div>
  <h1>Issue #{N} → PR #{M}</h1>
  <div class="verdict">レビュー要 / UAT {p} PASS · {f} FAIL · {b} BLOCKED · {s} SKIP</div>

  <!-- 生成した PR の PR カード（正本: fleet-report の「PR カード」節） -->
  <div class="prcard">
    <div class="top">
      <span class="prno mono"><a href="{pr_url}">#{M}</a></span>
      <span class="badge b-kind">{種別: feat|fix|refactor|docs|chore}</span>
      <span class="sum">{PR の一行要約}</span>
    </div>
    <div class="badges">
      <span class="badge b-pass">PASS {p}</span>
      <span class="badge b-fail">FAIL {f}</span>
      <span class="badge b-skip">SKIP {s}</span>
      <span class="badge b-blocked">BLOCKED {b}</span>
    </div>
    <div class="intent">
      <div class="label">意図</div>
      <div>{何をどう直したか ＋ 独断で採用した仮解釈の要点}</div>
    </div>
    <div class="diffbar">
      <span class="mono">+{adds} −{dels}</span>
      <span class="track"><span class="a" style="width:{a_pct}%"></span><span class="d" style="width:{d_pct}%"></span></span>
      <span class="mono">{changed_files} files</span>
    </div>
    <div class="approve"><input type="checkbox" disabled aria-label="確認して承認（表示のみ）">
      <span>確認して承認（表示のみ）</span></div>
    <p style="font-size:12px;margin:8px 0 0"><a href="{pr_url}">→ PR #{M} で diff と UAT evidence を確認</a></p>
  </div>

  <h2>1. 独断で採用した仮解釈（grill）</h2>
  <ul>
    <li>[採用] {仮解釈} ← 代替案: {alt}。<strong>外れていたら</strong>: {影響ファイル / 挙動}</li>
    <!-- grill をスキップした場合は「grill: 締めるべき曖昧点なし」と明記 -->
  </ul>

  <h2>2. 設計判断（tackle）</h2>
  <ul><li>{非自明な選択 / スコープの in・out。tackle subagent の構造化完了報告から転記}</li></ul>

  <h2>3. engine / model 割当と委譲実績</h2>
  <!-- codex 行の model 列には Codex の実行 model を記録する。driver の haiku と混同しない -->
  <div class="tablewrap">
    <table>
      <thead><tr><th>phase</th><th>engine</th><th>model</th><th>トポロジ</th><th>差戻し</th><th>根拠</th></tr></thead>
      <tbody>
        <tr><td>{grill / tackle 計画レビュー / tackle 実装 / uat 検証}</td>
            <td>{main loop|claude subagent|codex（driver: haiku）}</td><td>{model}</td>
            <td>{直列|並列|混成}</td><td class="tnum">{n}</td><td>{delegation-policy §1/§2/§4 の該当行}</td></tr>
        <!-- 委譲しなかった判断労働も main loop 行として残す -->
      </tbody>
    </table>
  </div>
  <!-- --codex 時のみ。codex に出したつもりで出せなかった労働を必ず出す -->
  <p class="note">Claude 側が引き取った労働: {codex の degraded[] 由来。無ければ「特になし」}</p>

  <h2>4. UAT 結果</h2>
  <ul>
    <li>❌ FAIL {N}: {内容}（原因）／ ⛔ BLOCKED: {内容} ／ ⏭ SKIP: {内容}</li>
    <li>✅ PASS は件数のみ（詳細は uat 投下済みレポート参照）</li>
  </ul>

  <h2>5. 走った MUTATING / 副作用</h2>
  <ul><li>{実行した破壊的操作、または CONSENT 待ちで止めた項目。無ければ「特になし」}</li></ul>

  <h2>6. drift / 要確認</h2>
  <ul><li>{PR Test Plan と Issue の drift / 弱いシグナルのまま進めた前提 / env 劣化の有無}</li></ul>

  <h2>リンク</h2>
  <ul>
    <li>PR: <a href="{pr_url}">{pr_url}</a> ／ UAT レポート: <a href="{comment_url}">{comment_url}</a>
        ／ Issue backup: <span class="mono">/tmp/issue-{N}-body.backup.md</span></li>
    <li>worktree: <span class="mono">{path}</span> ／ env id: <span class="mono">{id}</span>（宣言時）</li>
  </ul>
</div>
</body>
</html>
```

## セクションの書き方

- **verdict 行** — 先頭 1 行でレビュー要否と UAT のロールアップが分かるようにする。
- **§1 独断で採用した仮解釈（grill）** — 自律 grill で人ゲート無しに採用した仮解釈のログ。
  grill をスキップした場合（仕様準拠 / critical ambiguity 無し）は
  「grill: 締めるべき曖昧点なし」と明記する。
- **§2 設計判断（tackle）** — 非自明な選択 / スコープの in・out。tackle subagent の構造化
  完了報告（delegation-policy §3）から転記する。
- **§3 engine / model 割当と委譲実績** — phase（grill / tackle 計画レビュー / tackle 実装 /
  uat 検証 …）ごとに、使った engine・model・選んだトポロジ・自律レビューの差戻し回数・
  選定根拠を記録する。委譲しなかった判断労働も `main loop` 行として残す
  （委譲が効いていないことの可視化）。`--codex` 時は表の下に**Claude 側が引き取った労働**
  （codex-lane.md §7 の `degraded[]` 由来）を必ず出す。どこまで実際に codex へ出せたかが
  `--codex` の唯一の効果測定軸なので、空でも「特になし」と明示する。
- **§4 UAT 結果** — FAIL / BLOCKED / SKIP は内容と原因を書く。PASS は件数のみ。
- **§5 走った MUTATING / 副作用** — 実行した破壊的操作、または CONSENT 待ちで止めた項目。
- **§6 drift / 要確認** — PR Test Plan と Issue の drift / 弱いシグナルのまま進めた前提 /
  env 劣化（env_provisioner 無しで UAT が従来モードに落ちた等）の有無。
- **PR カード** — 正本は `fleet-report.{ja,en}.md`。dispatch は 1 PR ぶんを描く。
  summary は言い換えない。PR 番号は必ずリンク。「確認して承認」は表示のみ。

## 書き出しと表示

- **既定**: `Write` でこの HTML を `/tmp/dispatch-{N}-report.html` に書き出し、
  可能なら `SendUserFile`（`display: "render"`）でその場に表示する。chat には
  `verdict 一行 ＋ ファイルパス` だけを出す。PR コメント投下は
  ユーザ指示時のみ（UAT レポートは uat が投下済み。二重投下しない）。
- 書き出しは tool 可用性に依存しないため fallback 分岐は無い。
