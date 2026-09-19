# Company Intelligence workflow guide

> Historical named-company execution guide. The current pre-execution Clay
> system build uses [CLAY_SYSTEM_BUILD_GUIDE.md](CLAY_SYSTEM_BUILD_GUIDE.md).
> Do not send a new campaign through `company-start` to obtain its Clay brief.

This is the file-based, beginner-auditable route for the canonical *First
Principles GTM Framework — Company Intelligence v3.0*. It starts after one
campaign has been selected. The **client** owns the offer; each case concerns
one **target company** when the selected campaign is ready for account-level
evaluation. Do not treat the client as the target company.

Before a real test, use `docs/CAMPAIGN_TEST_HANDOFF_PROTOCOL.md` to prepare
the complete campaign-to-test plan. Do not skip straight from the selected
campaign to a company file or an enrichment.

## What each file is

- `selected_campaign.json`: the human-selected campaign from `strategy-select`.
- `holistic_campaign_brief.md`: useful context for the entire campaign, not a
  substitute for the numbered reasoning steps.
- `selected_plan.json`: the human-selected **preliminary** route from the
  portfolio, with a `plan_selection_id` bound to the exact campaign version
  in SQLite; not permission to run it across all rows.
- `campaign_framework_draft.json`: proposed campaign-specific Steps 0–5;
  start with `data/templates/campaign_framework_draft.json`. Review
  with the CEO; only explicit approval stores an immutable snapshot for this
  exact selected campaign version.
- `company_framework_case.json`: one named company's Steps 6–11, created by
  `company-start` with approved Steps 0–5 already copied in. Preserve its
  `case_id`, `run_id`, and framework revision fields.
  The older `data/templates/company_framework_case.json` remains for
  historical reference, but is not a runnable case under the approval gate.
- `framework_review.md`: the system's audit of all twelve steps. A step can be
  complete, pending, blocked, or not reached.
- `operator_plan.md`: exact Step 10 instructions, produced only after Steps
  0–10 pass. It still does not approve or perform any paid action.

## How to fill the case

The campaign frame has `steps` keys `"0"` through `"5"`; the company case
inherits them unchanged and adds `"6"` through `"11"` one key at a time.
Run `framework-review` after each addition to see the next
missing output. The machine verifies structure, references, and order; a human
must judge whether a business claim or source is actually credible.

| Step | Required substance |
| --- | --- |
| 0 | Exact `campaign_id` and why it was selected; the campaign file must carry a human `selection_id`. |
| 1 | `offer`, `target_context`, `objective`, `company_decision`, `prediction`, `exclusions_note`. Carry the broader buyer-designation, freshness, budget, and QA context in the holistic brief. |
| 2 | `customer_outcome` and `why_the_offer_creates_it`; an outcome, not a feature list. |
| 3 | `conditions`: each has a stable `id`, a causal `condition`, and `why_value_depends_on_it`. |
| 4 | `observables`: each has an `id`, `condition_id`, `measure`, and `limitations`. Every condition needs an observable. |
| 5 | `requirements`: each has `id`, `observable_id`, `fact_needed`, `scope`, `freshness`, `supports`, `challenges`, `rules_out`. Every observable needs a factual requirement. |
| 6 | `search_methods` and `facts`. Each fact has `id`, `statement`, `source`, `observed_at`, `limitations`. If none were found, use `facts: []` and explain `no_facts_reason`. Never invent a fact to pass the gate. |
| 7 | `coverage`: exactly one entry per Step 5 requirement. Give `requirement_id`, `status` (`answered`, `contradicted`, `irrelevant`, or `unknown`), `reason`, and `fact_ids`. Answered/contradicted needs cited Step 6 facts. Unknown is not false. |
| 8 | `company_name`, `domain`, `source`, `checked_at`, `verified_by`, `identity_reason`, `status: "verified"`, and affirmative `active_domain`, `operating_company`, `correct_entity`, `not_duplicate`. If identity is uncertain, record that truthfully; the gate blocks Step 10. This is an operator-attested check, not automated web verification. |
| 9 | `questions`, each with `id`, `question`, `why_it_matters`, and `pathways`. Each pathway has `id`, `name`, `reason`, and `criteria`. Each criterion cites an unknown `requirement_id`, states the `criterion`, and gives its `role` (`required`, `supporting`, `alternative`, or `disqualifying`). Cover every remaining unknown. |
| 10 | `selected_plan_id`; `status` (`planned`, `capability_gap`, or `no_bundle_needed`); `evidence_steps` and optional `capability_gaps`. Each X step names exact `x_id`, `requirement_ids`, `why_needed`, and `run_when`. Gaps name `requirement_id` and `reason`. The system checks scope, exact catalogue ID, fixed per-row price, selected route, and cap. If all needs were resolved, use `no_bundle_needed`, `evidence_steps: []`, and a reason. |
| 11 | `evidence` (source, time, literal result, and `found`/`no_data`/`error`) separate from `assessments` (interpretation and verdict with a cited evidence or known-fact ID). Record `action`, `decision_reason`, and `assessor`. Actions: `continue`, `stop_reasonable_assurance`, `stop_unresolved`, `stop_negative`. No data and errors do not justify a negative decision. |

The selected campaign, plan, and case must agree by ID. A plan chosen before
the named-company review is only a *candidate approach*. Each company may
need a smaller bundle, a different approved approach, or no X at all after
known facts are subtracted.

## Commands

Run from the repository root:

```bash
PYTHONPATH=src python3 -m company_intelligence campaign-frame-review --database STRATEGY.sqlite --campaign-id CAMPAIGN_ID --input CAMPAIGN_FRAME_DRAFT.json
```

The draft file is `{"steps":{"0":{...},"1":{...},...,"5":{...}}}`.
The review prints the six-step ledger and `ready_for_approval`. A complete
structural review is not a substitute for your judgment about the claims.
Only after you approve the actual contents, explicitly freeze that version:

```bash
PYTHONPATH=src python3 -m company_intelligence campaign-frame-approve --database STRATEGY.sqlite --campaign-id CAMPAIGN_ID --input CAMPAIGN_FRAME_DRAFT.json --approved-by YOUR_NAME
PYTHONPATH=src python3 -m company_intelligence company-start --database STRATEGY.sqlite --campaign-id CAMPAIGN_ID --framework-id APPROVED_FRAME_ID --plan-selection-id PLAN_SELECTION_ID --company-name 'Prospect Ltd' --company-url https://prospect.example --budget 2 --output COMPANY_CASE.json
PYTHONPATH=src python3 -m company_intelligence framework-review --database STRATEGY.sqlite --campaign SELECTED_CAMPAIGN.json --case COMPANY_CASE.json --selected-plan SELECTED_PLAN.json --output-dir outputs/framework_review
```

Once the ledger says Steps 0–10 are complete:

```bash
PYTHONPATH=src python3 -m company_intelligence operator-plan --database STRATEGY.sqlite --campaign SELECTED_CAMPAIGN.json --case COMPANY_CASE.json --selected-plan SELECTED_PLAN.json --output outputs/framework_review/operator_plan.md
```

Both commands compare the case against its stored run and approved campaign
snapshot; they refuse a changed campaign or company identity. Changing Steps
0–5 requires a new campaign version and a new approval. `company-start`
refuses to create a run without the campaign's stored human-selected plan.
It records a run but does not verify the company's identity (Step 8) or spend
credits. The bundled `demo` and `benchmarks` are synthetic internal examples,
not a shortcut for a real campaign.

Neither command uses Clay, an AI API, or credits. Do not run any
credit-consuming search, export, enrichment, or personal-contact access
without the user's prior explicit approval. The old `discovery-plan` command
is intentionally retired because it skipped the causal and known-fact steps.
