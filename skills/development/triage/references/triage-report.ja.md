# triage report — 完全形（ローカル HTML）

`/triage` Step 6 が `.fleet/{YYYYMMDD}-{slug}.triage.html` として**書き出す**棚卸しレポート
の正本。chat には要約一行 ＋ ファイルパス ＋ 次の一手（`/fleet .fleet/{...}.md`）だけを出す。
言語は consumer repo の `project_common_language`（既定 `ja`）で解決し、`en` は
`triage-report.en.md` を使う。固定セクション（採用 / 除外 / 次の一手）。空節は「特になし」。

triage は選定のみで PR を持たない（fleet report のような PR カードは無い）。
候補テーブルを scan しやすい dashboard として出す。

## 単体 HTML ファイルとしての制約（必ず守る）

- 自己完結: CSS/JS はインライン、外部 fetch/webfont/CDN に依存しない（ネットワーク無しでも
  そのまま開ける）。画像を使うなら data URI のみ。
- テーマ追従（`prefers-color-scheme` ＋ `:root[data-theme]` 両方向）。
- 横スクロール禁止（表は `overflow-x:auto` コンテナ内でだけ横スクロール）。

## HTML 完全形（`{...}` を埋めて書き出す。完全な単体ファイルとして `<!DOCTYPE html>` から書く）

```html
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>triage report{filters ? "（filter: " + filters + "）" : ""}</title>
<style>
  :root {
    --ink:#0f1720; --ink-soft:#48525c; --paper:#f6f8fa; --surface:#ffffff;
    --surface-2:#eef2f6; --line:#d8e0e7; --accent:#0e7aa6;
    --take:#1a7f37; --take-bg:#e6f4ea; --drop:#57606a; --drop-bg:#eceff2;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --ink:#e8eef3; --ink-soft:#9aa7b2; --paper:#0c1116; --surface:#131a21;
      --surface-2:#1b242d; --line:#28323c; --accent:#3aa7d0;
      --take:#3fb950; --take-bg:#132a1b; --drop:#8b949e; --drop-bg:#1b232b;
    }
  }
  :root[data-theme="light"] {
    --ink:#0f1720; --ink-soft:#48525c; --paper:#f6f8fa; --surface:#ffffff;
    --surface-2:#eef2f6; --line:#d8e0e7; --accent:#0e7aa6;
    --take:#1a7f37; --take-bg:#e6f4ea; --drop:#57606a; --drop-bg:#eceff2;
  }
  :root[data-theme="dark"] {
    --ink:#e8eef3; --ink-soft:#9aa7b2; --paper:#0c1116; --surface:#131a21;
    --surface-2:#1b242d; --line:#28323c; --accent:#3aa7d0;
    --take:#3fb950; --take-bg:#132a1b; --drop:#8b949e; --drop-bg:#1b232b;
  }
  * { box-sizing:border-box; }
  body { margin:0; }
  .wrap { max-width:900px; margin:0 auto; padding:20px 20px 64px;
    font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
    color:var(--ink); background:var(--paper); line-height:1.6; font-size:15px; }
  .mono { font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
  .tnum { font-variant-numeric:tabular-nums; }
  .eyebrow { font-size:11px; letter-spacing:.12em; text-transform:uppercase; color:var(--accent); font-weight:700; }
  h1 { font-size:22px; margin:2px 0 4px; text-wrap:balance; }
  h2 { font-size:16px; margin:30px 0 10px; padding-bottom:6px; border-bottom:1px solid var(--line); }
  .stats { display:flex; flex-wrap:wrap; gap:10px; margin:12px 0; }
  .stat { background:var(--surface); border:1px solid var(--line); padding:8px 12px; min-width:88px; }
  .stat .k { font-size:11px; color:var(--ink-soft); } .stat .v { font-size:19px; font-weight:700; }
  .tablewrap { overflow-x:auto; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { border:1px solid var(--line); padding:6px 9px; text-align:left; vertical-align:top; }
  th { background:var(--surface-2); font-size:12px; }
  tbody tr { transition:background-color .15s cubic-bezier(.16,1,.3,1); }
  tbody tr:hover { background:var(--surface-2); }
  td a { color:var(--accent); }
  .pill { font-size:11px; font-weight:700; padding:2px 8px; white-space:nowrap; }
  .p-take { background:var(--take-bg); color:var(--take); }
  .p-drop { background:var(--drop-bg); color:var(--drop); }
  .p-model { background:var(--surface-2); color:var(--ink-soft); border:1px solid var(--line); }
  .next { background:var(--surface); border:1px solid var(--line);
    padding:12px 16px; }
  a { color:var(--accent); }
  @media (prefers-reduced-motion: reduce) { * { transition:none !important; animation:none !important; } }
</style>
</head>
<body>
<div class="wrap">
  <div class="eyebrow">triage report</div>
  <h1>batch 候補の棚卸し{filters ? "（filter: " + filters + "）" : ""}</h1>
  <div class="stats">
    <div class="stat"><div class="k">候補</div><div class="v tnum">{candidates}</div></div>
    <div class="stat"><div class="k">採用</div><div class="v tnum">{taken}</div></div>
    <div class="stat"><div class="k">除外</div><div class="v tnum">{dropped}</div></div>
  </div>

  <h2>採用（<span class="pill p-take">fleet-ready</span>）</h2>
  <div class="tablewrap">
    <table>
      <thead><tr><th>Issue</th><th>タイトル</th><th>model 案</th><th>cluster</th><th>理由</th></tr></thead>
      <tbody>
        <tr>
          <td class="mono"><a href="{issue_url}">#{n}</a></td>
          <td>{title 一行}</td>
          <td><span class="pill p-model">{sonnet|opus}</span></td>
          <td>{cluster ヒント / 単独}</td>
          <td>{採用理由}</td>
        </tr>
        <!-- 採用が無ければ tbody に <tr><td colspan="5">特になし</td></tr> -->
      </tbody>
    </table>
  </div>

  <h2>除外</h2>
  <div class="tablewrap">
    <table>
      <thead><tr><th>Issue</th><th>タイトル</th><th>除外理由</th></tr></thead>
      <tbody>
        <tr><td class="mono"><a href="{issue_url}">#{n}</a></td><td>{title 一行}</td>
            <td>{規模過大 / SPEC 未解消 / 解決済み疑い / closed・実在しない}</td></tr>
        <!-- 除外が無ければ <tr><td colspan="3">特になし</td></tr> -->
      </tbody>
    </table>
  </div>

  <h2>次の一手</h2>
  <div class="next">
    <span class="mono">/fleet .fleet/{YYYYMMDD}-{slug}.md</span>
  </div>
</div>
</body>
</html>
```

## 書き方の規則

- 採用/除外の判定・理由は Step 3 の軽量評価（規模・独立性・仕様の締まり）に基づく。
  cluster / model は「案」であり `/fleet` が計画時に上書きしてよい旨は理由列に含めてよい。
- Issue 番号は必ずリンク（裸番号禁止）。URL は `gh issue view --json url` の値。
- **Issue 本文を複写しない**（manifest 同様、ID とタイトル一行に留める）。
- 候補 0 件・全除外のときは manifest を作らず、HTML も書き出さずに「対象なし」を chat 報告する。
- 除外の「解決済み疑い」の close 自体は `/reap` の領分（triage は閉じない）。

## 書き出しと表示

- **既定**: `Write` でこの HTML を `.fleet/{YYYYMMDD}-{slug}.triage.html` に書き出し、
  可能なら `SendUserFile`（`display: "render"`）でその場に表示する。chat には
  `要約一行（採用 a / 除外 e）＋ ファイルパス ＋ /fleet .fleet/{...}.md` だけを出す。
- 書き出しは tool 可用性に依存しないため fallback 分岐は無い。
