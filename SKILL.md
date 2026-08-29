---
name: change-impact-planner
description: Plan a safe code change in a large or unfamiliar repository by analyzing target files, likely consumers, related docs, tests, risks, and implementation steps. Use this when the user says they want to modify/add/fix a feature, asks what files must change, wants impact analysis, regression test recommendations, an IMPLEMENT-GUIDE.md, or "will changing X affect Y?"
---

# Change Impact Planner

Turn repository knowledge into a concrete change plan. This skill is for the moment between understanding code and editing it: identify likely blast radius, reusable code, risk constraints, test coverage, and an implementation sequence that future agents can follow.

## Default Outcome

Create or incrementally update `docs/guides/change-<slug>-guide.md` unless the user requests a different path.

The guide should answer:

- What change is being planned?
- Which files/modules are likely touched?
- Which downstream consumers may be affected?
- Which docs from previous skills matter: `REPO-MAP.md`, `HISTORY-CONTEXT.md`, `DECISION-LOG.md`, `docs/modules/*.md`, `RISK-CHECKLIST.md`, and `docs/callflows/*.md`.
- What risks and invariants must be respected?
- What implementation sequence is safest?
- What tests and manual checks should run?
- What remains unknown before coding?

## Workflow

1. Identify the repository root and the proposed change. Use the user's words as the source of truth.
2. Identify target files/symbols. Accept explicit paths from the user. If none are provided, inspect repo docs, search terms from the change request, and current `git diff --name-only`.
3. Run the bundled planner when shell access is available:

   ```bash
   python <this-skill>/scripts/change_impact_planner.py --repo <repo-root> --change "short change description" --target path/to/file
   ```

   If planning around current uncommitted changes:

   ```bash
   python <this-skill>/scripts/change_impact_planner.py --repo <repo-root> --from-diff --change "stabilize current work"
   ```

4. Read the generated guide and inspect high-signal files manually. The script provides a first-pass map; the agent must refine the implementation plan.
5. Keep human notes outside the managed block. If a maintainer confirms or rejects a risk, preserve that note.

## What To Analyze

Prioritize evidence that changes implementation choices:

- **Direct targets:** files, symbols, routes, config, migrations, tests, and docs named by the user or current diff.
- **Consumers:** imports, references, tests, callflows, generated clients, and config that touch target names or paths.
- **Contracts:** module docs and public APIs that mention the targets.
- **History:** repeated fixes, reverts, migrations, and decision logs related to target files or terms.
- **Risk constraints:** hidden invariants from `RISK-CHECKLIST.md` and local source signals around target files.
- **Tests:** nearest unit/integration/e2e tests, CI workflows, package scripts, fixtures, snapshots, and missing coverage.
- **Implementation path:** smallest safe sequence of edits, validation after each step, and rollback/compatibility considerations.

## Report Shape

Use [references/implement-guide-template.md](references/implement-guide-template.md) when creating or substantially refreshing the guide.

Important conventions:

- Separate `Known from evidence` from `Planner inference`.
- Include file paths and line references when available.
- Label risk by severity and confidence.
- Prefer small staged implementation steps over a broad refactor plan.
- Include test commands only when evidence exists; otherwise say how to discover them.
- Do not make code changes as part of this skill unless the user explicitly asks to proceed after the plan.

## Boundaries

This skill plans a change; it does not implement it. If the user explicitly asks to code after planning, use the guide as a checklist and then edit normally. If the plan reveals missing module contracts, callflows, or risks, generate those targeted docs first only when they materially reduce implementation risk.

If the request is tiny and low-risk, answer directly with a short impact note rather than creating a large document.
