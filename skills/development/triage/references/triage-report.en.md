# triage report — complete form (local HTML)

The source of truth for the inventory report `/triage` Step 6 **writes as a local
HTML file** (`.fleet/{YYYYMMDD}-{slug}.triage.html`). Chat gets only a one-line
summary + file path + next step (`/fleet .fleet/{...}.md`). Language resolves from the consumer repo's
`project_common_language` (default `ja`); this `en` variant is selected when it
resolves to `en`. The `ja` counterpart is `triage-report.ja.md`. Fixed sections
(Taken / Dropped / Next). Empty sections write "none".

triage only selects and owns no PRs (there is no PR card as in the fleet report).
Present the candidate table as a scannable dashboard.

> Language-neutral tokens (tag notation, `AC-n` IDs, BLOCKED type names) stay English-fixed.

## Constraints for a standalone HTML file (must hold)

- Self-contained: inline CSS/JS; do not depend on cross-host fetch/webfont/CDN (it
  must open with no network access). Images only as data URIs.
- Theme-aware (`prefers-color-scheme` + `:root[data-theme]`, both directions).
- No horizontal scroll (tables scroll only inside their `overflow-x:auto` container).

## Complete HTML form (fill `{...}` and write it out as a full standalone file, starting with `<!DOCTYPE html>`)

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>triage report{filters ? " (filter: " + filters + ")" : ""}</title>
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
  <h1>Batch candidate inventory{filters ? " (filter: " + filters + ")" : ""}</h1>
  <div class="stats">
    <div class="stat"><div class="k">candidates</div><div class="v tnum">{candidates}</div></div>
    <div class="stat"><div class="k">taken</div><div class="v tnum">{taken}</div></div>
    <div class="stat"><div class="k">dropped</div><div class="v tnum">{dropped}</div></div>
  </div>

  <h2>Taken (<span class="pill p-take">fleet-ready</span>)</h2>
  <div class="tablewrap">
    <table>
      <thead><tr><th>Issue</th><th>Title</th><th>model</th><th>cluster</th><th>Reason</th></tr></thead>
      <tbody>
        <tr>
          <td class="mono"><a href="{issue_url}">#{n}</a></td>
          <td>{title one-line}</td>
          <td><span class="pill p-model">{sonnet|opus}</span></td>
          <td>{cluster hint / solo}</td>
          <td>{why taken}</td>
        </tr>
        <!-- if none: <tr><td colspan="5">none</td></tr> -->
      </tbody>
    </table>
  </div>

  <h2>Dropped</h2>
  <div class="tablewrap">
    <table>
      <thead><tr><th>Issue</th><th>Title</th><th>Reason dropped</th></tr></thead>
      <tbody>
        <tr><td class="mono"><a href="{issue_url}">#{n}</a></td><td>{title one-line}</td>
            <td>{too large / SPEC unresolved / likely resolved / closed·missing}</td></tr>
        <!-- if none: <tr><td colspan="3">none</td></tr> -->
      </tbody>
    </table>
  </div>

  <h2>Next step</h2>
  <div class="next">
    <span class="mono">/fleet .fleet/{YYYYMMDD}-{slug}.md</span>
  </div>
</div>
</body>
</html>
```

## Authoring rules

- Take/drop decisions rest on the Step 3 lightweight assessment (size, independence,
  spec tightness). cluster / model are "proposals" that `/fleet` may override at plan
  time — you may say so in the reason column.
- Issue numbers are always links (no bare number). URL comes from `gh issue view --json url`.
- **Do not copy the Issue body** (like the manifest, keep to the ID and a one-line title).
- With zero candidates or all dropped, create no manifest and no HTML file — report
  "nothing to do" in chat.
- Closing a "likely resolved" drop is `/reap`'s job (triage does not close).

## Writing and displaying it

- **Default**: `Write` this HTML to `.fleet/{YYYYMMDD}-{slug}.triage.html`, and where
  possible show it in place via `SendUserFile` (`display: "render"`). Chat gets only
  `one-line summary (taken a / dropped e) + file path + /fleet .fleet/{...}.md`.
- Writing the file never depends on tool availability, so there is no fallback branch.
