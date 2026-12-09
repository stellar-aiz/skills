# dispatch report — complete form (local HTML)

The source of truth for the final report `/dispatch` Step 4 **writes as a local HTML
file** (`/tmp/dispatch-{N}-report.html`) once it finishes. The reader is **whoever
reviews after the fact**. As the price of skipping human gates, it discloses every
question a human would have been asked and the delegation record. Chat gets only the
verdict one-liner + file path (post to a PR comment only on the user's instruction;
the UAT report is already posted by uat, so do not double-post). Language resolves
from the consumer repo's `project_common_language` (default `ja`); this `en` variant
is selected when it resolves to `en`. The `ja` counterpart is `dispatch-report.ja.md`.
**Fixed sections** (do not reshape by branch; write "none" for an empty section).

Include a **PR card** for the single PR produced (summary / UAT badges / diff size /
autonomous calls). This card is the **same component** as the fleet report's PR card;
its **design source of truth is the "PR card (change-group card)" section of
`fleet-report.{ja,en}.md`**. The copy here is self-contained for standalone runtime,
but keep it in step with the fleet side when changing it (a concession to
each skill having to be self-contained in its own directory).

> Language-neutral tokens (tag notation, `AC-n` IDs, BLOCKED type names) stay English-fixed.

## Constraints for a standalone HTML file (must hold)

- Self-contained: inline CSS/JS; do not depend on cross-host fetch/webfont/CDN. UAT
  evidence (GitHub-hosted images) should not be hot-linked — link to the PR / UAT comment.
- Theme-aware (`prefers-color-scheme` + `:root[data-theme]`, both directions).
- No horizontal scroll (tables/diffs scroll only inside their `overflow-x:auto` container).

## Complete HTML form (fill `{...}` and write it out as a full standalone file, starting with `<!DOCTYPE html>`)

```html
<!DOCTYPE html>
<html lang="en">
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
  <div class="verdict">review needed / UAT {p} PASS · {f} FAIL · {b} BLOCKED · {s} SKIP</div>

  <!-- PR card for the produced PR (canonical: fleet-report's "PR card" section) -->
  <div class="prcard">
    <div class="top">
      <span class="prno mono"><a href="{pr_url}">#{M}</a></span>
      <span class="badge b-kind">{kind: feat|fix|refactor|docs|chore}</span>
      <span class="sum">{one-line PR summary}</span>
    </div>
    <div class="badges">
      <span class="badge b-pass">PASS {p}</span>
      <span class="badge b-fail">FAIL {f}</span>
      <span class="badge b-skip">SKIP {s}</span>
      <span class="badge b-blocked">BLOCKED {b}</span>
    </div>
    <div class="intent">
      <div class="label">Intent</div>
      <div>{what was changed and how + the key autonomously-adopted assumptions}</div>
    </div>
    <div class="diffbar">
      <span class="mono">+{adds} −{dels}</span>
      <span class="track"><span class="a" style="width:{a_pct}%"></span><span class="d" style="width:{d_pct}%"></span></span>
      <span class="mono">{changed_files} files</span>
    </div>
    <div class="approve"><input type="checkbox" disabled aria-label="Reviewed & approve (display only)">
      <span>Reviewed &amp; approve (display only)</span></div>
    <p style="font-size:12px;margin:8px 0 0"><a href="{pr_url}">→ Open PR #{M} for diff and UAT evidence</a></p>
  </div>

  <h2>1. Autonomously adopted assumptions (grill)</h2>
  <ul>
    <li>[adopted] {assumption} ← alternative: {alt}. <strong>If wrong</strong>: {affected files / behavior}</li>
    <!-- If grill was skipped, state "grill: no ambiguity to pin down" -->
  </ul>

  <h2>2. Design calls (tackle)</h2>
  <ul><li>{non-obvious choices / scope in·out. Transcribe from the tackle subagent's structured completion report}</li></ul>

  <h2>3. Engine / model assignment & delegation record</h2>
  <!-- For codex rows, model records the Codex execution model, not the haiku driver. -->
  <div class="tablewrap">
    <table>
      <thead><tr><th>phase</th><th>engine</th><th>model</th><th>topology</th><th>bounces</th><th>rationale</th></tr></thead>
      <tbody>
        <tr><td>{grill / tackle plan review / tackle impl / uat verify}</td>
            <td>{main loop|claude subagent|codex (driver: haiku)}</td><td>{model}</td>
            <td>{serial|parallel|mixed}</td><td class="tnum">{n}</td><td>{delegation-policy §1/§2/§4 row}</td></tr>
        <!-- Keep a `main loop` row even for judgment work you did not delegate -->
      </tbody>
    </table>
  </div>
  <!-- --codex only. Always surface labor that was meant for codex but came back -->
  <p class="note">Labor taken over by Claude: {from codex `degraded[]`; "None" if empty}</p>

  <h2>4. UAT results</h2>
  <ul>
    <li>❌ FAIL {N}: {what} (cause) / ⛔ BLOCKED: {what} / ⏭ SKIP: {what}</li>
    <li>✅ PASS is count-only (see the report uat already posted)</li>
  </ul>

  <h2>5. MUTATING / side effects run</h2>
  <ul><li>{destructive ops executed, or items halted awaiting CONSENT. If none: "none"}</li></ul>

  <h2>6. Drift / to verify</h2>
  <ul><li>{PR Test Plan vs Issue drift / assumptions carried on weak signal / env degradation}</li></ul>

  <h2>Links</h2>
  <ul>
    <li>PR: <a href="{pr_url}">{pr_url}</a> / UAT report: <a href="{comment_url}">{comment_url}</a>
        / Issue backup: <span class="mono">/tmp/issue-{N}-body.backup.md</span></li>
    <li>worktree: <span class="mono">{path}</span> / env id: <span class="mono">{id}</span> (when declared)</li>
  </ul>
</div>
</body>
</html>
```

## How to write each section

- **verdict line** — the first line makes review-need and the UAT roll-up clear.
- **§1 Autonomously adopted assumptions (grill)** — a log of assumptions adopted
  without a human gate during autonomous grill. If grill was skipped (spec-compliant /
  no critical ambiguity), state "grill: no ambiguity to pin down".
- **§2 Design calls (tackle)** — non-obvious choices / scope in·out. Transcribe from
  the tackle subagent's structured completion report (delegation-policy §3).
- **§3 Engine / model assignment & delegation record** — per phase (grill / tackle plan
  review / tackle impl / uat verify …), record the engine and model used, the topology
  chosen, the number of autonomous-review bounces, and the selection rationale. Keep a
  `main loop` row for judgment work you did not delegate (surfaces where delegation is
  not paying off). With `--codex`, always surface the **labor Claude took over**
  (from codex-lane.md §7 `degraded[]`) below the table — how much actually ran on codex
  is the only way to measure `--codex`, so state "None" rather than omitting it.
- **§4 UAT results** — write the content and cause for FAIL / BLOCKED / SKIP. PASS is
  count-only.
- **§5 MUTATING / side effects run** — destructive ops executed, or items halted
  awaiting CONSENT.
- **§6 Drift / to verify** — PR Test Plan vs Issue drift / assumptions carried on weak
  signal / env degradation (UAT fell back to legacy mode with no env_provisioner).
- **PR card** — canonical in `fleet-report.{ja,en}.md`. dispatch draws the single PR.
  Use `summary` verbatim. PR number is always a link. "Reviewed & approve" is display only.

## Writing and displaying it

- **Default**: `Write` this HTML to `/tmp/dispatch-{N}-report.html`, and where
  possible show it in place via `SendUserFile` (`display: "render"`). Chat gets only
  the two lines `verdict + file path`. Post to a PR comment only on the user's
  instruction (the UAT report is already posted by uat; do not double-post).
- Writing the file never depends on tool availability, so there is no fallback branch.
