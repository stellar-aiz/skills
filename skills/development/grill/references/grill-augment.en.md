# Issue augmentation template (`/grill`)

How `/grill` surfaces **critical ambiguity** in requirements / design, agrees a
provisional interpretation + alternatives through dialogue, and reflects the decisions
back into the Issue body. It keeps the existing body (especially the raw report under
`## Summary` › `### Background`) intact, and appends / updates. The goal is to promote the Issue into a
spec that `/tackle` can implement directly without re-interpreting.

> Language: this is the `en` variant. `/grill` selects it when the consumer repo's
> `project_common_language` resolves to `en` (repo-root `CLAUDE.md` frontmatter; default
> `ja`), and follows the language of the existing body (which `/issue` set from the same
> rule). The `ja` counterpart is `grill-augment.ja.md`. Section headings mirror `/issue`'s
> output format (`## Summary / Symptom / Expected Behavior / Root Cause / Proposed Fix
> / Acceptance Criteria`). Language-neutral tokens (tag notation, `AC-n` IDs, the
> `GRILL:BEGIN/END` markers) stay English-fixed in both variants.

## Section to add

**`## Decisions`** — a log of how each ambiguity was settled. Each row corresponds to one
critical ambiguity.

| # | Target | Question | Adopted | Alternative | Rationale / prioritized value | Method |
|---|---|---|---|---|---|---|

- **Target**: the section / acceptance-criterion ID the decision touches (e.g.
  `Proposed Fix`, `AC-3`, `Proposed Fix + AC-3`). The anchor that ties the table to the
  body.
- **Rationale / prioritized value**: why that option was adopted. When a second opinion
  from a third-party LLM overturned the provisional interpretation, keep
  `overturned by second opinion (<engine>): <reason>` in this cell, so the Issue records
  which decisions changed because of external rebuttal.
- **Method**: one of:
  - `Agreed`      … decided explicitly in dialogue with a human
  - `Provisional` … auto-adopted to the safe side with no human gate (common under
    `/dispatch`・`/yolo`; becomes a downstream review target)
  - `Deferred`    … could not be settled, carried over

## Body update rule (target-column driven)

Do not hard-code "which section to update." **Update the section that each decision's
`Target` points to.** Harden the provisional text of the judgment layer in place with the
decided content.

- **Mechanism decisions** (how to fix it / which design) → update `## Proposed Fix`
  (always happens).
- **Scope decisions** (whether to cover this case) → also update `## Acceptance
  Criteria`. Because the observable acceptance changes, fix the AC so it does not demand
  out-of-scope cases.
- When a decision changes facts in the summary (Current State / Solution / Decision
  Requested) → also update `## Summary` so it stays consistent with the other sections.

When adding / amending acceptance criteria, keep the stable-ID and tag (verification
method tag required) conventions.

## Re-grill idempotency (marker append)

When reflecting only an additional round of discussion into an already-clean body, wrap
it with markers. On re-grill, replace only the marked region so the body does not
double-expand:

```markdown
<!-- GRILL:BEGIN -->
## Decisions (grill append)
| # | Target | Question | Adopted | Alternative | Rationale / prioritized value | Method |
|---|---|---|---|---|---|---|
<!-- GRILL:END -->
```
