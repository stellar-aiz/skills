# Issue body template (`/issue`)

The complete form of the GitHub Issue body that `/issue` produces. Its character is
**record and collect facts above all**. The body must be implementable and verifiable
without going through `/grill`.

The body has two layers. The **observation layer** (Background / Symptom / Expected
Behavior) is unshakable fact. The **judgment layer** (Root Cause / Proposed Fix /
Acceptance Criteria) is hypothesis and promise, which `/grill` may later harden.

> Language: this is the `en` variant. `/issue` selects it when the consumer repo's
> `project_common_language` resolves to `en` (repo-root `CLAUDE.md` frontmatter; default
> `ja`). The `ja` counterpart is `issue-body.ja.md`. Language-neutral tokens (tag
> notation, `AC-n` IDs) stay English-fixed in both variants.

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
- The proposed solution and its intended effects.

### Decision Requested
- What needs a decision, or “None”.

Keep Summary consistent with the rest of the document, including when updating it.
Limit Summary to what the reader needs to decide; leave out review, merge, and
distribution logistics, undecided owners, and next update dates.
After Summary, write the items defined under Sections in order. Preserve AC-n IDs
and tags; do not move acceptance criteria into Summary or a folded block.

## Sections

**`## Summary`** — summarize Background, Current State, Solution, and Decision Requested.
Display the raw report as a quotation under `### Background` without folding it.
Raw reports **must not be altered (irreversible)**. Distinguish
the summary from the quotation and stay faithful to the source.

**`## Symptom`** — what is happening (the technical phenomenon). Also state the
**affected party** = "who is hurt, and how, by this." The hurt party may be a person, a
role, or a system.

**`## Expected Behavior`** — how it should behave. Also state the **beneficiary** =
"who gains what once this is fixed." **The beneficiary may differ from the hurt party**
(they may diverge, and there may be several).

**`## Root Cause`** — the root cause identified by investigating the codebase. Preserve
as much of what `/issue` uncovered as possible.

**`## Proposed Fix`** — the proposed approach (direction) for the fix.

**`## Acceptance Criteria`** — the heart of the contract. Enumerate verifiable items
with a **stable ID (AC-1, AC-2 …)** and **tags**. Each item is written unambiguously as
"reproducible steps → expected result."

Form: `- [ ] [TAG…] <reproducible steps> → <expected result>`

Verification-method tags (required, exactly one):

| Tag | Meaning |
|---|---|
| `[UI]` | Behavior observable in a browser |
| `[BUILD]` | Confirm a build command passes |
| `[LOGIC]` | Verify values via API / unit tests |
| `[MANUAL]` | Human subjective judgment (design, etc.) |

Safety tags (add only when there is an effect):

| Tag | Meaning |
|---|---|
| `[MUTATING]` | Mutates data |
| `[SIDE-EFFECT]` | Triggers an external notification |

When the criteria include UI verification, also attach **target screen / URL / auth role /
prerequisite data** to the acceptance criteria so `/uat` can read them (so that no
project-specific config is required).

### `### Verification Policy` format (when the criteria include UI verification)

The format depends on whether `env_provisioner` is declared in `CLAUDE.md`. Keep the
heading text `### 検証方針` as is (it is the token `/uat` reads).

Not declared (write full URLs per environment):

```markdown
### 検証方針
- Target screen: order list `/orders`
- URL: local: http://localhost:3000/orders
- Auth: admin role
- Prerequisite data: at least one cancelled order
```

Declared (no URLs; `/uat` navigates only to URLs returned by `provision`):

```markdown
### 検証方針
- Target screen: endpoints: web (order list `/orders`)
- Auth: accounts: admin
- Prerequisite data: fixture: cancelled-order
```

- Write only `endpoints` / `accounts` / `fixtures` names confirmed by reading the
  provisioner's implementation, README, or seed (never run the provisioner).
- If no fixture fits, write `fixture: <proposed name> (new; /tackle adds it to the seed)`.
- If a name could not be confirmed, say so in `### 検証方針`.
