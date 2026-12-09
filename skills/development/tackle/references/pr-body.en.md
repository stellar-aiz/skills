# PR body template (`/tackle`)

The complete form of the PR body that `/tackle` produces. The reader is the **reviewer**.
Re-project what was settled in the Issue onto a line that is easy to review.

Lead with `Closes #N` (the Issue number this closes / relates to).

> Language: this is the `en` variant. `/tackle` selects it when the consumer repo's
> `project_common_language` resolves to `en` (repo-root `CLAUDE.md` frontmatter; default
> `ja`). The `ja` counterpart is `pr-body.ja.md`. Language-neutral tokens (tag notation,
> `AC-n` IDs) stay English-fixed in both variants.

## Writing the summary

Lead with **`## Summary`** and use the following four `###` headings in this order.
Use one or more bullets under each heading. Explain the purpose,
problem, solution, and requested decision without relying on jargon or code names.

### Background
- Why this issue matters, its purpose, and the impact on users.

### Current State
- The pre-change problem, existing behavior, limitations, and who is affected.
  Do not describe the changed state or work progress here.

### Solution
- This PR's changes and their intended effects.

### Decision Requested
- What needs a decision, or “None”.

Keep Summary consistent with the rest of the document, including when updating it.
Limit Summary to what the reader needs to decide; leave out review, merge, and
distribution logistics, undecided owners, and next update dates.
After Summary, write the items defined under Sections in order. Preserve AC-n IDs
and tags; do not move acceptance criteria into Summary or a folded block.

## Sections

**`## Summary`** — summarize Background, Current State, Solution, and Decision Requested.
Connect the pre-change problem with this PR's solution using the Issue's symptom,
affected party, beneficiary, and actual changes. Keep verification results in the
Acceptance Criteria section.

**`## Purpose`** — who gains what once it is fixed (the beneficiary).

**`## Approach`** — the root cause, and how you judged the hard design points. **Keep
references to code and file names to a minimum** and write the design thinking,
philosophy, and prioritized values in prose. Keep the decision trail (adopted vs.
alternative = the Issue's decision table) folded inside a `<details>` block (so the audit
trail, including the `Method`, is not lost).

**`## Design`** — the actual changes (fix / addition / new) in a table. **Attach to each
row the acceptance-criteria ID (AC-n) it satisfies.** If there are many, group them and
reference the AC per group.

**`## Acceptance Criteria`** — **mirror (a lower bound = must include them)** the Issue's
acceptance criteria, and add any extra checks noticed during implementation. Verified
items are `- [x]`, unverified `- [ ]`. This serves as the Test Plan.

**`## Review Focus`** — the perspectives / questions you want the reviewer to look at.
The seeds are the **`Provisional` rows of the Issue decision table** (decisions taken to
the safe side without explicit human agreement) plus the doubts `/tackle` itself had
during implementation.

**`## Findings`** — (if any) regressions or other defects found during implementation.
Seeds to sow back into `/issue` in the reverse direction.
