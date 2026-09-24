# Architecture implementation change log

This document maps reusable workflow findings to the repository changes made on 24 September 2026. It is a client-neutral architecture record, not evidence that Clay ran for any client.

| Priority | Retrospective finding | Repository implementation | Main files |
| --- | --- | --- | --- |
| Owner rule | Fresh campaign exploration can anchor prematurely on too few options | A fresh strategy review now requires at least 10 distinct company-level campaign options and seven comparison dimensions. Direct owner-selected registration remains valid. | `governance.py`, `strategy.py`, `runtime.py` |
| Owner rule | One reviewed option set may lead to more than one useful campaign | One reviewed campaign-option set can now produce multiple independent selected campaign versions; duplicate selection of the same option is rejected. | `schemas.py`, `runtime.py`, `plan_portfolio.py` |
| Owner rule | Broad pathway exploration can reveal possibilities that narrow provider-first search misses | Plan review now requires at least 15 distinct evidence-pathway candidates before composition. The floor applies to pathways, not manufactured duplicate Clay systems. | `governance.py`, `plan_portfolio.py` |
| P0 | No explicit fresh/resume mode | Added immutable run manifest with `fresh`, `resume_exact_version`, and `audit_only`; fresh mode rejects inherited campaign identity. Exact resume is a separate command that must match an already stored campaign ID, version, and canonical content hash. | `governance.py`, `strategy.py`, `cli.py`, `data/templates/run_manifest.json` |
| P0 | Semantic setup validation was weak | Added literal filter checks and per-action operational specification: input mapping, provider parameters, freshness, result limit, output fields, and search configuration. | `governance.py`, `strategy_design.py`, `clay_system_design.json` |
| P0 | No first-class composite optimizer | Added pathway/composite contracts, AND/OR policy, shared and fallback actions, dominance declarations, independent baselines, and deterministic credit/action savings validation. | `governance.py`, `plan_portfolio.py`, `human_reporting.py` |
| P0 | Human renderer was machine-shaped | Added a 16-section numbered operator guide without JSON blocks or raw formula braces, plus human/machine equivalence checks. | `human_reporting.py`, `clay_system_design.py` |
| P1 | Route and pathway labels were ambiguous | Pathway candidates and executable route plans now use separate fields and validation. | `governance.py`, contracts and guides |
| P1 | Campaign identity drift was detected late | Added a SHA-256 identity derived from the exact campaign version and core campaign brief. Selection, preview, approval, and freeze must match it. | `governance.py`, `plan_portfolio.py`, `clay_system_design.py` |
| P1 | No semantic preview before freeze | Added `system-preview` and `system-preview-approve`; `system-build` requires a matching approval. | `clay_system_design.py`, `cli.py` |
| P1 | Lifecycle-stale assumptions survived | Selected/frozen validation rejects assumptions that defer setup until after selection. | `governance.py`, `strategy_design.py` |
| P1 | Broad placeholder QA could confuse catalogue templates with selected actions | Operational placeholder validation is scoped to Find Companies and selected Step 10 action instances. | `governance.py` |
| P1 | Post-E loop was documented but not executable | Added factual E import, affected-node coverage, separate assessment, explicit branch recording, actual cost/Action capture, and append-only assurance outputs. | `evidence_loop.py`, `schemas.py`, `assurance.py`, `evidence_return.json` |
| P2 | No standard executive decision memo | `plan-review` now renders `composite_route_decision_memo.md` with pathway count, alternatives, savings, recommendation, and status. | `human_reporting.py`, `plan_portfolio.py` |
| P2 | No pilot-learning artifact | Added observed pilot metrics and route optimizer input; frozen plans never change automatically. | `pilot_performance.py`, `pilot_outcome_labels.json` |

## New canonical checkpoints

1. `run-declare`
2. `strategy-review` with at least 10 campaigns
3. `strategy-select` or direct `campaign-register`
4. Steps 0–5 and full catalogue audit
5. At least 15 evidence pathways
6. Route composition and `plan-review`
7. `plan-select`
8. `system-preview`
9. `system-preview-approve`
10. `system-build`
11. Separate owner spend authorization and Clay execution
12. `evidence-review`
13. `pilot-report`

## Status

| Category | Items |
| --- | --- |
| Achieved | Repository contracts, validators, commands, templates, reports, and tests for the retrospective changes |
| Not achieved | Any live client Clay execution or prospect assurance from this architecture checkpoint |
| Blocked | None in the repository implementation |
| Awaiting owner authority | Merging the review branch and later authorizing any live Clay spend |
