# fleet report — 完全形（ローカル HTML）

`/fleet` Step 5 が `.fleet/{YYYYMMDD}-{slug}.fleet.html` として**書き出す**集約レポートの
正本。chat には verdict 一行 ＋ ファイルパス ＋ 次の一手（`/sweep {manifest}`）だけを出し、
本体はこの HTML を書き出す。言語は consumer repo の `project_common_language`
（既定 `ja`）で解決し、`en` は `fleet-report.en.md` を使う。

固定セクション構造とし、分岐で構成を変えない。空節は省略せず「特になし」と明示する。
このレポートはDIFF REVIEW 画面の構成を **batch 文脈へ写像**した
もの: 「変更グループ」= PR、ヘッダ = batch 全体統計 ＋ レビュー進捗、各カードの「意図」
解説 = worker 返答の `summary` ＋ `critical_points`。

## 単体 HTML ファイルとしての制約（必ず守る）

- **自己完結**: 外部ホストへの fetch / 画像読込 / webfont / CDN に依存しない。CSS / JS は
  すべてインライン、画像は data URI のみ。UAT evidence（GitHub にある画像）は
  **ホットリンクしない** — カードには evidence への**リンク導線**（PR へのリンク）を置く。
- **テーマ追従**: `@media (prefers-color-scheme: dark)` を既定シグナルにしつつ、
  viewer のトグルが差す `:root[data-theme="dark"|"light"]` を両方向で勝たせる。
- **横スクロール禁止**: page body は横に流れない。幅広部品（表・diff）は
  各自の `overflow-x:auto` コンテナ内でだけスクロールさせる。
- **図表に外部 JS ライブラリを使わない**（mermaid 等は同梱 renderer が無い環境では描画
  されない）。cluster → worker の対応は worker 表の cluster 列で表現する（下記 HTML 完全形）。

## HTML 完全形（この構造をプレースホルダ `{...}` を埋めて書き出す）

ここで組む HTML は `.fleet/{YYYYMMDD}-{slug}.fleet.html` に書き出す**完全な単体ファイル**。
`<!DOCTYPE html>` から始め、`<head>`（`<meta charset="utf-8">` ＋ `<title>`）と `<body>` で
下記の中身を包む。

```html
<!DOCTYPE html>
<html lang="ja">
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
  .callout ul { margin:6px 0 0; padding-left:18px; }
  .playbook { display:grid; gap:10px; }
  .pb-group { background:var(--surface); border:1px solid var(--line); padding:12px 16px; }
  .pb-head { font-weight:700; display:flex; align-items:baseline; gap:8px; margin-bottom:4px; }
  .pb-group ul, .pb-group ol { margin:6px 0 0; padding-left:20px; }
  .pb-note { margin:8px 0 0; padding:8px 10px; background:var(--surface-2); font-size:12px; color:var(--ink-soft); }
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
    <div class="verdict">{n} Issue → {m} PR ／ FAIL {f}・BLOCKED {b}・劣化 {d} ／ 要判断 {k} 件</div>
    <div class="stats">
      <div class="stat"><div class="k">Issue</div><div class="v tnum">{n}</div></div>
      <div class="stat"><div class="k">PR</div><div class="v tnum">{m}</div></div>
      <div class="stat"><div class="k">追加</div><div class="v add tnum">+{adds}</div></div>
      <div class="stat"><div class="k">削除</div><div class="v del tnum">−{dels}</div></div>
      <div class="stat progress"><div class="k">レビュー進捗 {reviewed}/{m}</div>
        <div class="bar"><i style="width:{reviewed_pct}%"></i></div></div>
    </div>
  </header>

  <h2>1. 要判断（越境・残置の突き合わせ）</h2>
  <p>全 worker の越境・残置判断を突き合わせ、人の裁定が要るもの。<strong>最初に読む節</strong>。</p>
  <div class="callout">
    <ul>
      <li>{対象}（{関係 PR}）— {なぜ要判断か} ／ 推奨: {処置案}</li>
      <!-- 無ければ <li>特になし</li> -->
    </ul>
  </div>

  <h2>2. マージ手順</h2>
  <p>この batch をどう落とすか。<strong>A は順不同で先に、B は記載順に 1 本ずつ</strong>。
     C は fleet が実行するのではなく、稼働中の監視の<strong>範囲を宣言する</strong>だけ。</p>
  <div class="playbook">
    <div class="pb-group">
      <div class="pb-head"><span class="badge b-pass">A</span> 順序不問・即マージ可</div>
      <ul>
        <li><a href="{pr_url}">#{pr_number}</a> {summary 短縮} — {独立と判断した根拠: 越境なし / 検証 green}</li>
        <!-- 無ければ <li>特になし</li> -->
      </ul>
    </div>
    <div class="pb-group">
      <div class="pb-head"><span class="badge b-risk">B</span> 順序必須（この順で 1 本ずつ）</div>
      <ol>
        <li><a href="{pr_url}">#{pr_number}</a> — {なぜこの位置か: 依存元 / 依存先}</li>
        <!-- 無ければ <li>特になし</li> -->
      </ol>
      <p class="pb-note">マージ操作の副作用: {該当するものを具体的に。例: stacked のときは
        マージ時に branch を削除すると次段が自動で {base} 向きに retarget されて CI が走る／
        中段を直すと子孫全ての rebase が要る／conflict が予期される組とその解消順}</p>
    </div>
    <div class="pb-group">
      <div class="pb-head"><span class="badge b-kind">C</span> マージ後の自動フォロー（宣言のみ）</div>
      <ul>
        <li>{稼働中の監視とその範囲。例: dev デプロイを検知 → smoke 実行 → 結果報告まで}</li>
        <!-- 監視が無ければ <li>特になし</li> -->
      </ul>
    </div>
  </div>

  <h2>3. 変更グループ（PR）</h2>

  <!-- PR カードを worker の PR 数だけ繰り返す（§2 のマージ手順と同じ順）。構造は下記「PR カード」節が正本 -->
  <div class="prcard">
    <div class="top">
      <span class="prno mono"><a href="{pr_url}">#{pr_number}</a></span>
      <span class="badge b-kind">{種別: feat|fix|refactor|docs|chore}</span>
      <span class="sum">{summary（worker 返答の一行。言い換えない）}</span>
    </div>
    <div class="badges">
      <span class="badge b-pass">PASS {pass}</span>
      <span class="badge b-fail">FAIL {fail}</span>
      <span class="badge b-skip">SKIP {skip}</span>
      <span class="badge b-blocked">BLOCKED {blocked}</span>
      <span class="badge b-risk">越境 {越境件数}</span>   <!-- 該当リスクのみ: 越境あり / UAT FAIL / 劣化 / BLOCKED -->
    </div>
    <div class="intent">
      <div class="label">意図</div>
      <div>{summary を敷衍 ＋ critical_points（仮解釈・設計判断の要点）}</div>
    </div>
    <div class="diffbar">
      <span class="mono">+{pr_adds} −{pr_dels}</span>
      <span class="track"><span class="a" style="width:{a_pct}%"></span><span class="d" style="width:{d_pct}%"></span></span>
      <span class="mono">{changed_files} files</span>
    </div>
    <div class="boundary">
      <strong>越境・残置判断</strong>
      <ul>
        <li>{対象} — {残置理由} ／ 統合時: {確認事項}</li>
        <!-- 無ければ <li>特になし</li>。§1 に昇格済みの項目はここに重複記載しない -->
      </ul>
    </div>
    <!-- diff が大きい PR は意味的グループに分割（AC-7）。各グループに「意図」とリスク注記 -->
    <details class="grp">
      <summary>{グループ名}（{hunks} hunks） · <span class="badge b-risk">要注意</span></summary>
      <div class="grp-body">
        <p>{このグループが何をどう整理したか・影響範囲の広狭}</p>
        <pre class="diff mono"><span class="hunk">h079 @@ ...</span>
<span class="add">+ ...</span>
<span class="del">- ...</span></pre>
      </div>
    </details>
    <div class="approve">
      <input type="checkbox" disabled aria-label="確認して承認（表示のみ）">
      <span>確認して承認（表示のみ — 状態の永続・共有はこのテンプレートでは扱わない）</span>
    </div>
    <p style="font-size:12px;margin:8px 0 0"><a href="{pr_url}">→ PR #{pr_number} で diff と UAT evidence を確認</a></p>
  </div>

  <div class="tablewrap">
    <table class="workers">
      <thead><tr><th>worker</th><th>cluster</th><th>Issue</th><th>PR</th><th>概要</th><th>model</th><th>UAT</th><th>越境</th></tr></thead>
      <tbody>
        <tr><td>w1</td><td>{cluster名 / 単独}</td><td>#{issue}</td><td class="mono"><a href="{pr_url}">#{pr_number}</a></td>
            <td>{summary}</td><td>{model}</td><td>PASS {pass}</td><td>{なし|N}</td></tr>
      </tbody>
    </table>
  </div>

  <h2>4. BLOCKED / 隔離</h2>
  <div class="callout" style="background:var(--blocked-bg)">
    <!-- interaction-contract §1.2 形式の transparent 転記。無ければ「特になし」 -->
    特になし
  </div>

  <h2>5. 独断ポイント集約</h2>
  <ul>
    <li><strong>fleet の独断</strong>: clustering の確定・model 割当とその理由</li>
    <li><strong>worker の独断</strong>: 各 worker の critical_points の要約</li>
  </ul>

  <h2>6. 残骸と次の一手</h2>
  <ul>
    <li>manifest: <span class="mono">{path}</span>（status: running）— worktree / port / env は実行節を参照</li>
    <li>worker の dev server が port {list} で稼働中の場合はその旨</li>
    <li>次: <span class="mono">/sweep {path}</span>（統合検証と着地。掃除は内包 tidy まで任せる）</li>
  </ul>
</div>
</body>
</html>
```

## PR カード（変更グループカード）— 部品の正本

`.prcard` の DOM 構造がこの部品の**正本**。`/dispatch` の最終レポート（`dispatch-report.{ja,en}.md`）は
生成した 1 PR ぶんに**同じ部品**を使う（`dispatch-report` 側は自己完結のため同じ markup を
持つが、デザインの正本はここ。変更時は両者を揃える）。カードの構成要素:

| 要素 | 由来（worker 返答 / gh） | 意味 |
|---|---|---|
| PR 番号 + リンク | `pr.number` / `pr.url` | 変更グループの識別。裸番号禁止・必ずリンク |
| 種別バッジ | branch/commit prefix から推定（`feat`/`fix`/`refactor`/`docs`/`chore`） | 変更の性格 |
| 概要（summary） | `summary` | 一行の「何をした PR か」。**言い換えない** |
| UAT バッジ | `uat.{pass,fail,skip,blocked}` | 受け入れ結果のロールアップ |
| リスクバッジ | 越境あり / UAT FAIL / 劣化 / BLOCKED を検出時のみ | 当たり付け。無リスクなら出さない |
| 意図 | `summary` ＋ `critical_points` | 「何をどう整理したか」の解説（DIFF REVIEW の意図欄に対応） |
| diff 規模バー | `gh pr view --json additions,deletions,changedFiles` | 追加/削除の比率と規模 |
| 越境・残置判断 | `boundary_decisions`（PR 本文の同名セクションと一致） | 統合時の確認材料。§1 昇格済みは重複記載しない |
| 意味グループ | 大 diff の PR のみ、内部を分割（AC-7） | 各グループに意図解説 ＋ `要注意` バッジ ＋ hunk ID 付き diff |
| 確認して承認 | — | **表示のみ**（`disabled`）。状態の永続・共有は runtime capabilities が要るためスコープ外 |
| evidence 導線 | `pr.url` | 画像をホットリンクしない方針のため PR へのリンクで代替 |

## 書き方の規則

- §1 は worker の `boundary_decisions` を**全 worker 分 pairwise で突き合わせて**書く
  （「PR#46 が新設した要素」×「PR#48 が残置した要素」の**組**で要判断を立てる）。
  worker 単体の報告を転記するだけの節ではない。
- §1 に載せた項目は §3 のカード（`.boundary`）・worker 表に**重複記載しない**（正本は §1）。
- verdict の「劣化」は `env_provisioner` 無しで UAT が従来モードに落ちた worker 数。
- BLOCKED の内容は改変・要約しない（transparent 転記）。
- **§2 の A / B 振り分け**: 全 PR をどちらかに必ず入れる（取りこぼし禁止）。
  - **A（順序不問）**— 他 PR と依存が無く、UAT に FAIL / BLOCKED が無い PR。
  - **B（順序必須）**— 依存する PR がある（stacked の親子・§1 が依存ペアを名指し・
    Step 2 で conflict を観測した組）、または先に落とすと他 PR の前提を壊す PR。
  - **B 内の順序**（上のルールほど優先）: (1) stacked の親 → 子。(2) §1 の要判断が
    名指しした「先にマージすべき側」。(3) 依存元 → 依存先。(4) 決まらなければ Issue 番号昇順。
  - **A 内の並び**: 越境なし・劣化なしをレビューコストの低い順に。決まらなければ Issue 番号昇順。
- **§2 B の「マージ操作の副作用」は観測事実だけを書く**。stacked なら retarget の挙動、
  conflict を観測した組ならその解消順。何も無ければ行ごと省かず「特になし」と書く。
- **§2 C は宣言であって実行ではない**。fleet は merge / deploy をしないので、C には
  「既に稼働している監視の範囲」だけを書く。予定・意向（「〜する予定」）を書かない。
- **§3 のカードと worker 表の行順序は §2 の並び（A 群 → B 群、各群内の順）に一致させる**。
  §2 と §3 で順序が食い違ってはならない。
- PR 番号は必ずリンク（裸番号禁止）。URL は worker 返答の `pr.url` をそのまま使う。
- 概要は worker 返答の `summary` をそのまま使う（fleet 側で言い換え・Issue タイトルから作文しない）。
- 種別バッジ・リスクバッジは**推定**であることを前提に、断定的な文言を避ける。

## 書き出しと表示

- **既定**: `Write` でこの HTML を `.fleet/{YYYYMMDD}-{slug}.fleet.html` に書き出し、
  可能なら `SendUserFile`（`display: "render"`）でその場に表示する。chat には
  `verdict 一行 ＋ ファイルパス ＋ /sweep {manifest path}` の 3 点だけを出す
  （次の一手チェーンは chat に残す）。
- 書き出しは tool 可用性に依存しないため fallback 分岐は無い。
