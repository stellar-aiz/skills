# fleet report — complete form (local HTML)

The source of truth for the aggregate report `/fleet` Step 5 **writes as a local
HTML file** (`.fleet/{YYYYMMDD}-{slug}.fleet.html`). Chat gets only the verdict
one-liner + file path + next step (`/sweep {manifest}`); the body of the report is
this HTML. Language resolves from the consumer repo's `project_common_language`
(default `ja`); this `en` variant is selected when it resolves to `en`. The `ja`
counterpart is `fleet-report.ja.md`.

> Language: this is the `en` variant. Language-neutral tokens (tag notation, `AC-n`
> IDs, the BLOCKED type names `ENV` / `STATE` / `SPEC` / `CONSENT`) stay English-fixed.

Fixed section structure — do not reshape by branch. Never drop an empty section;
write "none". This report **maps a DIFF REVIEW screen layout**
onto the batch domain: a "change group" = a PR, the header = batch-wide stats +
review progress, each card's "Intent" = the worker reply's `summary` + `critical_points`.

## Constraints for a standalone HTML file (must hold)

- **Self-contained**: do not depend on cross-host fetch / image loads / webfonts /
  CDNs. Inline all CSS/JS; embed images only as data URIs. UAT evidence (images
  hosted on GitHub) **should not be hot-linked** — put a **link** to the PR on the
  card instead.
- **Theme-aware**: `@media (prefers-color-scheme: dark)` is the default signal, and
  the viewer's toggle stamping `:root[data-theme="dark"|"light"]` must win in both
  directions.
- **No horizontal scroll**: the page body never scrolls sideways. Wide content
  (tables, diffs) scrolls only inside its own `overflow-x:auto` container.
- **Do not depend on an external JS library for diagrams** (mermaid etc. won't
  render without a bundled renderer). Represent the cluster → worker mapping via the
  cluster column in the worker table instead (see the HTML form below).

## Complete HTML form (fill the `{...}` placeholders and write it out as a full standalone file)

The HTML built here is written out as `.fleet/{YYYYMMDD}-{slug}.fleet.html`, a
**complete standalone file**. Start with `<!DOCTYPE html>` and wrap the content below
in `<head>` (`<meta charset="utf-8">` + `<title>`) and `<body>`.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>fleet report — batch {batch_slug}</title>
<style>
  :root {
    --ink:#0f1720; --ink-soft:#48525c; --paper:#f6f8fa; --surface:#ffffff;
    --surface-2:#eef2f6; --line:#d8e0e7; --accent:#0e7aa6; --accent-ink:#ffffff;
    --pass:#1a7f37; --fail:#cf222e; --blocked:#9a6700; --skip:#57606a; --risk:#bc4c00;
    --pass-bg:#e6f4ea; --fail-bg:#fce8e9; --blocked-bg:#fbf0d9; --skip-bg:#eceff2; --risk-bg:#fbe9dc;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --ink:#e8eef3; --ink-soft:#9aa7b2; --paper:#0c1116; --surface:#131a21;
      --surface-2:#1b242d; --line:#28323c; --accent:#3aa7d0; --accent-ink:#08131a;
      --pass:#3fb950; --fail:#f85149; --blocked:#d1a54a; --skip:#8b949e; --risk:#db6d28;
      --pass-bg:#132a1b; --fail-bg:#2d1518; --blocked-bg:#2b2410; --skip-bg:#1b232b; --risk-bg:#2c1a0f;
    }
  }
  :root[data-theme="light"] {
    --ink:#0f1720; --ink-soft:#48525c; --paper:#f6f8fa; --surface:#ffffff;
    --surface-2:#eef2f6; --line:#d8e0e7; --accent:#0e7aa6; --accent-ink:#ffffff;
    --pass:#1a7f37; --fail:#cf222e; --blocked:#9a6700; --skip:#57606a; --risk:#bc4c00;
    --pass-bg:#e6f4ea; --fail-bg:#fce8e9; --blocked-bg:#fbf0d9; --skip-bg:#eceff2; --risk-bg:#fbe9dc;
  }
  :root[data-theme="dark"] {
    --ink:#e8eef3; --ink-soft:#9aa7b2; --paper:#0c1116; --surface:#131a21;
    --surface-2:#1b242d; --line:#28323c; --accent:#3aa7d0; --accent-ink:#08131a;
    --pass:#3fb950; --fail:#f85149; --blocked:#d1a54a; --skip:#8b949e; --risk:#db6d28;
    --pass-bg:#132a1b; --fail-bg:#2d1518; --blocked-bg:#2b2410; --skip-bg:#1b232b; --risk-bg:#2c1a0f;
  }
  * { box-sizing:border-box; }
  body { margin:0; }
  .wrap {
    max-width:960px; margin:0 auto; padding:0 20px 64px;
    font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
    color:var(--ink); background:var(--paper);
    line-height:1.6; font-size:15px;
  }
  .mono { font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
  .tnum { font-variant-numeric:tabular-nums; }
  h1 { font-size:22px; margin:0 0 2px; text-wrap:balance; letter-spacing:-.01em; }
  h2 { font-size:17px; margin:34px 0 12px; padding-bottom:6px; border-bottom:1px solid var(--line); }
  .eyebrow { font-size:11px; letter-spacing:.12em; text-transform:uppercase; color:var(--accent); font-weight:700; }
  header.fleet-head {
    position:sticky; top:0; z-index:5; background:var(--paper);
    border-bottom:1px solid var(--line); padding:18px 0 14px; margin-bottom:4px;
  }
  .verdict { font-size:13px; color:var(--ink-soft); margin-top:6px; }
  .stats { display:flex; flex-wrap:wrap; gap:10px; margin-top:12px; }
  .stat { background:var(--surface); border:1px solid var(--line); padding:8px 12px; min-width:96px; }
  .stat .k { font-size:11px; color:var(--ink-soft); letter-spacing:.04em; }
  .stat .v { font-size:19px; font-weight:700; }
  .stat .v.add { color:var(--pass); } .stat .v.del { color:var(--fail); }
  .progress { flex:1 1 180px; min-width:180px; }
  .progress .bar { height:8px; background:var(--surface-2); overflow:hidden; margin-top:6px; }
  .progress .bar > i { display:block; height:100%; background:var(--accent); }
  .callout { background:var(--risk-bg); border:1px solid var(--line); padding:12px 16px; }
  .playbook { display:grid; gap:10px; }
  .pb-group { background:var(--surface); border:1px solid var(--line); padding:12px 16px; }
  .pb-head { font-weight:700; display:flex; align-items:baseline; gap:8px; margin-bottom:4px; }
  .pb-group ul, .pb-group ol { margin:6px 0 0; padding-left:20px; }
  .pb-note { margin:8px 0 0; padding:8px 10px; background:var(--surface-2); font-size:12px; color:var(--ink-soft); }
  .callout ul { margin:6px 0 0; padding-left:18px; }
  .prcard { background:var(--surface); border:1px solid var(--line); padding:16px 18px; margin:14px 0; }
  .prcard > .top { display:flex; flex-wrap:wrap; align-items:baseline; gap:8px; }
  .prcard .prno { font-weight:700; }
  .prcard .prno a { color:var(--accent); text-decoration:none; }
  .prcard .prno a:hover { text-decoration:underline; }
  .prcard .sum { flex:1 1 260px; color:var(--ink); }
  .badges { display:flex; flex-wrap:wrap; gap:6px; margin:10px 0; }
  .badge { font-size:11px; font-weight:700; letter-spacing:.02em; padding:2px 9px; border:1px solid transparent; white-space:nowrap; }
  .b-kind { background:var(--surface-2); color:var(--ink-soft); border-color:var(--line); }
  .b-pass { background:var(--pass-bg); color:var(--pass); }
  .b-fail { background:var(--fail-bg); color:var(--fail); }
  .b-blocked { background:var(--blocked-bg); color:var(--blocked); }
  .b-skip { background:var(--skip-bg); color:var(--skip); }
  .b-risk { background:var(--risk-bg); color:var(--risk); }
  .intent { margin:8px 0; }
  .intent .label { font-size:11px; letter-spacing:.1em; text-transform:uppercase; color:var(--ink-soft); font-weight:700; }
  .diffbar { display:flex; align-items:center; gap:8px; margin:8px 0; font-size:12px; }
  .diffbar .track { flex:1 1 120px; height:8px; overflow:hidden; display:flex; background:var(--surface-2); }
  .diffbar .track > .a { background:var(--pass); } .diffbar .track > .d { background:var(--fail); }
  .boundary { margin:8px 0 0; padding:10px 12px; background:var(--surface-2); font-size:13px; }
  .boundary ul { margin:6px 0 0; padding-left:18px; }
  details.grp { border:1px solid var(--line); margin:8px 0; }
  details.grp > summary { cursor:pointer; padding:8px 12px; font-weight:600; list-style:none; transition:background-color .15s cubic-bezier(.16,1,.3,1); }
  details.grp > summary:hover { background:var(--surface-2); }
  details.grp > summary::-webkit-details-marker { display:none; }
  details.grp[open] > summary { border-bottom:1px solid var(--line); }
  details.grp .grp-body { padding:10px 12px; }
  pre.diff { margin:0; overflow-x:auto; background:var(--surface-2); padding:10px 12px; font-size:12px; line-height:1.45; }
  .diff .add { color:var(--pass); } .diff .del { color:var(--fail); }
  .hunk { color:var(--ink-soft); }
  .approve { display:flex; align-items:center; gap:8px; margin-top:12px; padding-top:10px; border-top:1px dashed var(--line); font-size:13px; color:var(--ink-soft); }
  .approve input { pointer-events:none; }
  table.workers { width:100%; border-collapse:collapse; font-size:13px; }
  .tablewrap { overflow-x:auto; }
  table.workers th, table.workers td { border:1px solid var(--line); padding:6px 9px; text-align:left; vertical-align:top; }
  table.workers th { background:var(--surface-2); font-size:12px; }
  table.workers tbody tr { transition:background-color .15s cubic-bezier(.16,1,.3,1); }
  table.workers tbody tr:hover { background:var(--surface-2); }
  a { color:var(--accent); }
  @media (prefers-reduced-motion: reduce) { * { transition:none !important; animation:none !important; } }
</style>
</head>
<body>
<div class="wrap">
  <header class="fleet-head">
    <div class="eyebrow">fleet report</div>
    <h1>batch {batch_slug}</h1>
    <div class="verdict">{n} Issue → {m} PR / FAIL {f} · BLOCKED {b} · degraded {d} / {k} to decide</div>
    <div class="stats">
      <div class="stat"><div class="k">Issue</div><div class="v tnum">{n}</div></div>
      <div class="stat"><div class="k">PR</div><div class="v tnum">{m}</div></div>
      <div class="stat"><div class="k">added</div><div class="v add tnum">+{adds}</div></div>
      <div class="stat"><div class="k">deleted</div><div class="v del tnum">−{dels}</div></div>
      <div class="stat progress"><div class="k">reviewed {reviewed}/{m}</div>
        <div class="bar"><i style="width:{reviewed_pct}%"></i></div></div>
    </div>
  </header>

  <h2>1. To decide (cross-boundary reconciliation)</h2>
  <p>Cross-matched boundary decisions from every worker that need a human ruling.
     <strong>Read this first</strong>.</p>
  <div class="callout">
    <ul>
      <li>{target} ({related PRs}) — {why it needs a ruling} / recommend: {action}</li>
      <!-- if none: <li>none</li> -->
    </ul>
  </div>

  <h2>2. Merge playbook</h2>
  <p>How to land this batch. <strong>A in any order first, then B one at a time in the
     listed order</strong>. C is a <strong>declaration of scope</strong> for monitoring
     already running — fleet does not execute it.</p>
  <div class="playbook">
    <div class="pb-group">
      <div class="pb-head"><span class="badge b-pass">A</span> Any order — ready to merge</div>
      <ul>
        <li><a href="{pr_url}">#{pr_number}</a> {summary short} — {why independent: no boundary / verification green}</li>
        <!-- if none: <li>none</li> -->
      </ul>
    </div>
    <div class="pb-group">
      <div class="pb-head"><span class="badge b-risk">B</span> Ordered (one at a time, in this order)</div>
      <ol>
        <li><a href="{pr_url}">#{pr_number}</a> — {why here: what it depends on / what depends on it}</li>
        <!-- if none: <li>none</li> -->
      </ol>
      <p class="pb-note">Side effects of merging: {be concrete. e.g. for a stack, deleting the
        branch on merge auto-retargets the next PR onto {base} and re-runs CI / editing a
        middle PR forces a rebase of every descendant / conflicting pairs and their resolution order}</p>
    </div>
    <div class="pb-group">
      <div class="pb-head"><span class="badge b-kind">C</span> Post-merge auto-follow (declaration only)</div>
      <ul>
        <li>{monitoring already running and its scope. e.g. detect dev deploy → run smoke → report}</li>
        <!-- if no monitoring: <li>none</li> -->
      </ul>
    </div>
  </div>

  <h2>3. Change groups (PRs)</h2>

  <!-- Repeat the PR card once per worker PR (same order as the §2 playbook). The card structure below is canonical -->
  <div class="prcard">
    <div class="top">
      <span class="prno mono"><a href="{pr_url}">#{pr_number}</a></span>
      <span class="badge b-kind">{kind: feat|fix|refactor|docs|chore}</span>
      <span class="sum">{summary (worker reply's one-liner; do not paraphrase)}</span>
    </div>
    <div class="badges">
      <span class="badge b-pass">PASS {pass}</span>
      <span class="badge b-fail">FAIL {fail}</span>
      <span class="badge b-skip">SKIP {skip}</span>
      <span class="badge b-blocked">BLOCKED {blocked}</span>
      <span class="badge b-risk">boundary {n}</span>   <!-- only when applicable: boundary / UAT FAIL / degraded / BLOCKED -->
    </div>
    <div class="intent">
      <div class="label">Intent</div>
      <div>{summary expanded + critical_points (assumptions / design calls)}</div>
    </div>
    <div class="diffbar">
      <span class="mono">+{pr_adds} −{pr_dels}</span>
      <span class="track"><span class="a" style="width:{a_pct}%"></span><span class="d" style="width:{d_pct}%"></span></span>
      <span class="mono">{changed_files} files</span>
    </div>
    <div class="boundary">
      <strong>Boundary decisions</strong>
      <ul>
        <li>{target} — {why left} / on integration: {what to check}</li>
        <!-- if none: <li>none</li>. Items promoted to §1 are not repeated here -->
      </ul>
    </div>
    <!-- Large-diff PRs split into semantic groups (AC-7). Each group gets an "Intent" and a risk note -->
    <details class="grp">
      <summary>{group name} ({hunks} hunks) · <span class="badge b-risk">review</span></summary>
      <div class="grp-body">
        <p>{what this group reorganizes and how; how wide its blast radius is}</p>
        <pre class="diff mono"><span class="hunk">h079 @@ ...</span>
<span class="add">+ ...</span>
<span class="del">- ...</span></pre>
      </div>
    </details>
    <div class="approve">
      <input type="checkbox" disabled aria-label="Reviewed & approve (display only)">
      <span>Reviewed &amp; approve (display only — persistence/sharing is out of scope for this template)</span>
    </div>
    <p style="font-size:12px;margin:8px 0 0"><a href="{pr_url}">→ Open PR #{pr_number} for diff and UAT evidence</a></p>
  </div>

  <div class="tablewrap">
    <table class="workers">
      <thead><tr><th>worker</th><th>cluster</th><th>Issue</th><th>PR</th><th>summary</th><th>model</th><th>UAT</th><th>boundary</th></tr></thead>
      <tbody>
        <tr><td>w1</td><td>{cluster name / solo}</td><td>#{issue}</td><td class="mono"><a href="{pr_url}">#{pr_number}</a></td>
            <td>{summary}</td><td>{model}</td><td>PASS {pass}</td><td>{none|N}</td></tr>
      </tbody>
    </table>
  </div>

  <h2>4. BLOCKED / quarantined</h2>
  <div class="callout" style="background:var(--blocked-bg)">
    <!-- transparent transcription in interaction-contract §1.2 form. If none: "none" -->
    none
  </div>

  <h2>5. Autonomous calls</h2>
  <ul>
    <li><strong>fleet's calls</strong>: clustering decisions, model assignment and rationale</li>
    <li><strong>workers' calls</strong>: a digest of each worker's critical_points</li>
  </ul>

  <h2>6. Leftovers & next step</h2>
  <ul>
    <li>manifest: <span class="mono">{path}</span> (status: running) — worktrees / ports / envs in the run section</li>
    <li>note any worker dev servers still listening on port {list}</li>
    <li>next: <span class="mono">/sweep {path}</span> (integration verification and landing; cleanup via its embedded tidy)</li>
  </ul>
</div>
</body>
</html>
```

## PR card (change-group card) — canonical component

The `.prcard` DOM structure is the **canonical** definition of this component.
`/dispatch`'s final report (`dispatch-report.{ja,en}.md`) uses the **same component**
for the single PR it produced (its copy is self-contained for standalone runtime, but
the design's source of truth is here; keep both in step when changing it). Parts:

| Part | Source (worker reply / gh) | Meaning |
|---|---|---|
| PR number + link | `pr.number` / `pr.url` | identifies the change group. No bare number — always a link |
| kind badge | inferred from branch/commit prefix (`feat`/`fix`/`refactor`/`docs`/`chore`) | character of the change |
| summary | `summary` | one-line "what this PR does". **Do not paraphrase** |
| UAT badges | `uat.{pass,fail,skip,blocked}` | acceptance roll-up |
| risk badge | only when boundary / UAT FAIL / degraded / BLOCKED is detected | at-a-glance. Omit if no risk |
| Intent | `summary` + `critical_points` | the "what and how it reorganizes" explanation (maps to the DIFF REVIEW intent field) |
| diff-size bar | `gh pr view --json additions,deletions,changedFiles` | add/delete ratio and scale |
| boundary decisions | `boundary_decisions` (matches the PR body's same-named section) | integration material. Items promoted to §1 are not repeated |
| semantic groups | large-diff PRs only, split internally (AC-7) | each group gets an intent note + `review` badge + hunk-ID diff |
| Reviewed & approve | — | **display only** (`disabled`). Persistence/sharing needs runtime capabilities, out of scope |
| evidence link | `pr.url` | images are not hot-linked (self-contained file), so link to the PR instead |

## Authoring rules

- §1 is written by **pairwise cross-matching `boundary_decisions` across all workers**
  (raise a to-decide item as a **pair**: "element PR#46 added" × "element PR#48 left").
  It is not a section that merely transcribes single-worker reports.
- Items placed in §1 are **not duplicated** in the §3 cards (`.boundary`) or worker table
  (§1 is canonical).
- "degraded" in the verdict is the count of workers whose UAT fell back to legacy mode
  (no `env_provisioner`).
- Never alter or summarize BLOCKED content (transparent transcription).
- **§2 A / B assignment**: every PR goes into exactly one of them (none left out).
  - **A (any order)** — no dependency on another PR, and no FAIL / BLOCKED in UAT.
  - **B (ordered)** — depends on another PR (stack parent/child, a dependency pair named
    in §1, a conflicting pair observed in Step 2), or breaks another PR's premise if landed first.
  - **Order within B** (higher rule wins): (1) stack parent → child. (2) the side §1 names
    as "merge first". (3) depended-upon → dependent. (4) otherwise ascending Issue number.
  - **Order within A**: no-boundary, no-degradation first (lowest review cost); otherwise
    ascending Issue number.
- **§2 B's "side effects of merging" states observed facts only** — retarget behavior for a
  stack, resolution order for pairs where a conflict was observed. If there are none, keep
  the line and write "none" rather than dropping it.
- **§2 C is a declaration, not an action**. fleet does not merge or deploy, so C lists only
  the scope of monitoring **already running**. Never write intentions ("will do …").
- **The §3 cards and worker table follow the §2 order** (group A then group B, in their
  within-group order). §2 and §3 must never disagree on order.
- PR numbers are always links (no bare number). Use the worker reply's `pr.url` verbatim.
- Use the worker reply's `summary` verbatim (do not paraphrase or invent from the Issue title).
- kind/risk badges are **inferred** — avoid categorical wording.

## Writing and displaying it

- **Default**: `Write` this HTML to `.fleet/{YYYYMMDD}-{slug}.fleet.html`, and where
  possible show it in place via `SendUserFile` (`display: "render"`). Chat gets only
  the three lines `verdict + file path + /sweep {manifest path}` (the next-step chain
  stays in chat).
- Writing the file never depends on tool availability, so there is no fallback branch.
