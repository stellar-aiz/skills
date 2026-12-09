# UAT comment template (`/uat`)

The complete form `/uat` uses when it **posts the verification result as a PR comment**.
It does not author a new body (the body belongs to `/tackle`). The readers are whoever
decides the merge / the `/dispatch`・`/yolo` gate. **Fixed 6 sections** (do not drop an
empty one — write "none"). The goal is that a reviewer can **decide the merge from this
comment alone**, so evidence goes into the body (§Evidence), not behind external links.

> Language: this is the `en` variant. `/uat` selects it when the consumer repo's
> `project_common_language` resolves to `en` (repo-root `CLAUDE.md` frontmatter; default
> `ja`). The `ja` counterpart is `uat-comment.ja.md`. Language-neutral tokens (tag
> notation, `AC-n` IDs, the BLOCKED type names `ENV` / `STATE` / `SPEC` / `CONSENT`) stay
> English-fixed in both variants.

## Sections

**`## Verdict`** — the first line says `PASS / FAIL` and whether it is safe to merge.
Then the roll-up `N rows: PASS x / SKIP y / FAIL z`, the environment (headed / headless /
real GUI, real data or fixture, real LLM or stub), one line of reason per SKIP, and the
count and nature of the `Findings`.

**`## Verification Results`** — carve it in a table: `| Acceptance criterion | Result |
Evidence | Note |`. One row per criterion (AC-n) of the PR (the Issue is the source of
truth). Split a criterion with several aspects into several rows (`AC-7 ①`, `AC-7 ②`).
The Evidence column holds **only the numbers from §Evidence (E01 / T01)** — never put
images in table cells (they get crushed to the cell width). The Result cell always names
the kind of ground:

| Result | Meaning |
|---|---|
| `**PASS** (UI observed)` | `[UI]` exercised via Playwright / a real GUI. An E number is mandatory |
| `**PASS** (real-run observed)` | `[LOGIC]` confirmed from artifacts / logs / files in the real environment. A T number is mandatory |
| `**PASS** (CI)` / `**PASS** (mechanical)` | `[BUILD]` confirmed from CI results or deterministic checks (`wc -l`, `grep`, …) |
| `**FAIL**` | Behaviour differs from the expectation. Always with E / T numbers and the reproduction |
| `SKIP` | **Only when the environment cannot observe it.** Give the reason and the unit test that owns it |

Per-tag handling:

| Tag | How `/uat` runs it |
|---|---|
| `[UI]` | Run with Playwright (browser) or on a real GUI, taking screenshots |
| `[BUILD]` / `[LOGIC]` | If the environment exposes observable facts (artifacts, logs, CI, deterministic checks), **observe and PASS** (real-run observed / CI / mechanical). SKIP + guidance only when nothing is observable. **Do not SKIP because a unit test exists** (that is the PR's verification, not UAT's observation), and do not PASS on the mere existence of a unit test either |
| `[MANUAL]` | SKIP + guide to defer to the reviewer |
| `[MUTATING]` / `[SIDE-EFFECT]` | Take individual consent before running |

**`## Evidence`** — where the results table points. Two subsections.

- **Screenshots (E01…)** — one block per image: **bold caption → image → link to the
  original**. The caption names the AC and what is visible (`**E04** — AC-7 ③ the run
  stopped on an input error; the "… (resumable)" label and the "Resume" button`).
  Besides the full-screen shot, add **a zoomed crop** of the spot that grounds the verdict.
  **Attach every screenshot you took** (let the reviewer choose; an omitted shot reads as
  "not checked"). Never inside table cells or `<details>`.
- **Text evidence (T01…)** — observations for `[LOGIC]` / `[BUILD]`: file listings, log
  excerpts, the relevant section of a generated artifact, CI results — pasted verbatim in
  code blocks or tables (no paraphrase), with the time and place (path, run id).

**`## Benefit Verification`** — did the expected beneficiary actually gain the benefit:
`achieved / partial / unverifiable`. One per beneficiary if there are several. Whereas
the acceptance criteria ask "does the mechanism work," this asks one level up (did the
benefit land on screen).

**`## BLOCKED / Environment Reasons`** — classify the reason for any SKIP / FAIL into one
of these. This is the source `/dispatch`・`/yolo` read to judge "only these 4 stop us":
`ENV broken` / `STATE unrecoverable` / `SPEC unresolvable` / `CONSENT missing`.

**`## Findings`** — (if any) regressions, side effects, wording drift found during
verification. Number them; each is **bold one-line summary → severity (regression / minor
/ note) → observed fact with evidence numbers → whether it looks caused by this PR or
pre-existing**. They are seeds to sow back into `/issue`, so keep reproduction detail.

Close with **environment residue** (project folders created, processes stopped, files
left, how to clean up) and **where the run logs are**, in one or two lines.

## UI evidence is mandatory (no exceptions)

**For any acceptance criterion that includes UI, a screenshot (an E number in §Evidence)
is a necessary condition for PASS.** Without a screenshot it cannot be PASS (drop it to
FAIL, or SKIP + reason). "Result = PASS and `[UI]` yet Evidence is empty" is treated as a
contradiction and is forbidden. Take the screenshot and attach the image to the PR
comment (do not commit it to the repo). Benefit Verification too: for UI, a screenshot is
the proof that "the beneficiary reached the benefit on screen."

## LOGIC / BUILD: PASS when observed, SKIP only when unobservable

Mechanically dropping `[LOGIC]` to SKIP turns a run that observed 9 of 10 criteria into a
table reading "PASS 1 / SKIP 9", which is misread as "barely checked" unless the reader
digs into the notes. Reflect what was observed in the Result cell and ground it with a
T number.
