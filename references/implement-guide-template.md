# IMPLEMENT-GUIDE.md Template

Use this template for change planning. It should be specific enough that another agent can safely start implementation without repeating the investigation.

```markdown
# Implementation Guide: `<change>`

Last updated: YYYY-MM-DD
Repository root: `<path-or-name>`
Generated/updated by: change-impact-planner

## Human Notes

<!-- Keep maintainer notes and confirmed decisions here. change-impact-planner should preserve this section. -->

<!-- change-impact-planner:start -->

## Change Summary

- User goal:
- Current understanding:
- Proposed scope:
- Out of scope:
- Confidence:

## Target Files And Modules

| Target | Why it matters | Evidence | Planned action |
| --- | --- | --- | --- |

## Impact Analysis

| Affected area | Impact type | Evidence | Risk | Follow-up |
| --- | --- | --- | --- | --- |

## Relevant Existing Knowledge

| Source | Relevant section/path | Why it matters |
| --- | --- | --- |

## Implementation Plan

| Step | Change | Files | Validation |
| --- | --- | --- | --- |

## Tests And Verification

| Test/check | Evidence | Why | Command/status |
| --- | --- | --- | --- |

## Risks And Guardrails

| Risk/invariant | Severity | Evidence | Guardrail |
| --- | --- | --- | --- |

## Rollback / Compatibility Notes

- Rollback:
- Compatibility:
- Migration/data concerns:

## Unknowns / Questions

| Unknown | Why it matters | How to resolve |
| --- | --- | --- |

<!-- change-impact-planner:end -->
```

## Editing Rules

- Automated refreshes should replace only the managed block between the start and end markers.
- Keep human notes outside the managed block.
- Use repository-relative paths.
- Prefer concrete evidence over vibes.
- When evidence is missing, mark the item as an unknown instead of inventing certainty.
