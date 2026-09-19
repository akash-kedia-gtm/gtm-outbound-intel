# Clay system build: canonical pre-execution workflow

This repository designs a **Clay-only Company Intelligence system**. Codex uses the LLM, optional company/offer research, Python, SQLite, JSON contracts, and the canonical Excel X catalogue to prepare an operator brief. The campaign owner operates Clay and decides whether to spend Data Credits and Clay Actions. A design is not a Clay run or a company result. Read the [v3 reasoning contract](COMPANY_INTELLIGENCE_V3_CONTRACT.md) for the causal and assurance rules.

The canonical 0–11 reasoning order from *First Principles GTM Framework — Company Intelligence v3.0* governs the design. Before Clay has returned rows, Steps 6–10 are **conditional Clay instructions** for how to collect baseline facts, subtract known facts, validate rows, frame unresolved Y/C pathways, and obtain evidence through X. Step 11 is an assurance policy until factual E results exist. Do not invent facts to mark those steps as executed.

## The operator sequence

1. Understand the current client and offer. Use supplied material and research where needed; record sources and distinguish facts from assumptions. Keep client material outside the reusable repository.
2. Propose multiple bounded campaign hypotheses with business reasoning. The owner selects one. If the owner already supplied the selected campaign, register that choice without fabricating an approval of other options.
3. For that one campaign, autonomously write the full Steps 0–5: campaign brief, customer outcome, necessary conditions, measurable definitions, and factual Evidence Requirements. Include target filters, eventual designations, freshness, exclusions, qualification/rejection/review rules, downstream intent, QA, and cost constraints. Supply `causal_review` with one counterfactual, outcome-dependency explanation, proxy risk, and `necessary` verdict per Step 3 condition. Every Step 5 requirement needs `source_type` and `decision_impact` in addition to its exact fact, scope, freshness, and support/challenge/rule-out fields. A generic phrase such as “source-backed proof of the relevant workflow” is not a requirement. **Do not ask the owner to approve or freeze Steps 0–5. Do not report them complete from an outline or chat summary.** The owner may correct the brief at any time; record a new campaign version when a selected campaign materially changes.
4. Derive the material Y questions, C criteria and alternative pathways, and evidence axes from those requirements. Search for materially different Clay routes across coverage, source quality, cost, manual effort, and failure modes. Compare at least two, but include every identified feasible, nonredundant route as a complete option; explain why considered variants were excluded as infeasible, redundant, or outside scope. Each included route states Find Companies setup, conditional X choices, formula/AI decision logic, coverage, limitations, QA, and catalogue-backed worst-case Data Credits **and** Clay Actions with an explicit action-estimate basis. Do not present unverified credit figures for informal alternatives. The owner chooses one route by ID. A route choice is not permission to spend.
   Every proposed X must name the exact Step 5 `requirement_ids` it answers and state `why_this_x_answers_requirement`. A low price or familiar capability is not sufficient evidence fit.
5. Ask about a missing budget preference only if it materially changes the route comparison. Numeric ceilings and explicit `"no_limit"` are both valid. If the owner says “no limit,” use `"no_limit"` for `maximum_credits_per_row`, `maximum_data_credits`, and `maximum_clay_actions`; still calculate estimated credits and actions per row and for finite 10/100/1000-row scenarios. Propose a finite pilot-row scenario without claiming the owner authorized execution. Missing budget keys remain invalid; no-limit is not zero.
6. Build the selected route into a versioned **Clay Execution Brief** with `system-build`. This validates Steps 0–10 as a design, saves the exact design in SQLite, and renders the step-by-step operator instructions. No company name, Clay result, or Step 0–5 approval is required.
7. Hand the brief to the owner. The owner builds and runs it in Clay when ready. The return contract asks for factual values, source/time, row identity, status, actual Data Credits and Clay Actions, and limitations. Codex must label all results as design-only until evidence is actually returned.

## Step 11 and the learning loop

After the owner returns Clay E results, preserve E as facts and assess every affected C/pathway/Y. Reasonable assurance is qualitative: the active Y set is sufficiently supported, material contradictions are addressed, residual uncertainty is unlikely to change the decision, and another X has low expected decision value relative to cost.

If assurance has not been reached, return to the earliest affected reasoning level:

- Same Y and C, insufficient evidence: compare another Clay X or bundle.
- Existing pathway no longer fits: switch or revise the pathway and its C criteria.
- The evidence shows a missing material condition: add or revise C and its Evidence Requirement.
- The evidence reveals a new material business question: add Y, derive C and Evidence Requirements, then retrieve X.
- No feasible or affordable route remains: stop unresolved. A failed or empty X is not negative evidence.
- Usable evidence materially contradicts fit: stop negative.

Record the evidence that caused the revision, old and new Y/C/requirements/pathway, next X candidates, incremental Data Credits and Clay Actions, and the reason another action could change the decision. Keep the original version and history. The current `system-build` command writes the pre-execution policy; automatic post-E delta ingestion is **not implemented**. Do not claim it was tested live.

## Clay-specific design rules

- Step 6 uses Clay Find Companies and its baseline fields. It identifies candidate rows and does not itself prove deeper business conditions.
- Step 7 supplies exact Clay formulas that mark each Step 5 requirement answered, contradicted, irrelevant, or still unknown when the baseline fields arrive. Unknown stays unknown.
- Step 8 defines domain/entity, active status, duplicate, and source-quality checks. Failed checks hold a row before paid X actions.
- Step 9 states the Y/C/pathway questions that can remain after Step 7. It plans for all possible relevant unknowns; the actual active subset depends on Clay results.
- Step 10 configures only Clay actions and Clay formula/AI columns. Every X points to a Step 5 requirement and has exact inputs, setup, run condition, output, and cost. Formula is the default for deterministic logic. Clay AI requires an exact model, prompt, output schema, run condition, reason formula is insufficient, and human-review rule.
- Step 11 keeps E separate from Assessment and records a reasoned assurance action. It cannot be completed before E exists.
- Research in Steps 0–5 may use the LLM and external sources to understand the client and campaign. Data collection in Steps 6–11 is designed for Clay only. Codex does not call a different provider to imitate Clay.

## Commands and files

The API-free `strategy-review` / `strategy-select` or `campaign-register` commands save a selected campaign. Codex creates the input from the current client brief; the commands validate and persist it. `plan-review` input must include `campaign_brief`, complete canonical `campaign_steps` 0–5, `causal_review`, `route_space_review`, and at least two `execution_plans`. The route-space review needs `generation_basis`, `comparison_dimensions` (evidence_coverage, source_quality, cost, manual_effort, failure_modes), `closure_reason`, an empty `unassessed_candidates` list, and `candidates`. Each candidate names `route_id`, exact Step 5 `requirement_ids`, `distinctive_axis`, `assessment_reason`, and `disposition` (`included`, `infeasible`, `redundant`, or `outside_scope`). Every included route ID must have one full costed execution plan. This is an auditable coverage declaration, not a guarantee that an LLM imagined every possible route. The plan cannot be reviewed until the causal Steps 0–5 and route space validate. It creates `holistic_campaign_brief.md` and `execution_plan_portfolio.md`; `plan-select` persists the owner's chosen route. `system-build` takes the selected campaign, selected plan, and a fully filled design based on [`data/templates/clay_system_design.json`](../data/templates/clay_system_design.json):

For each `route_space_review.candidates` item, add `dimension_assessment` with a substantive written assessment for `evidence_coverage`, `source_quality`, `cost`, `manual_effort`, and `failure_modes`. The review appears in the operator-facing plan portfolio; a list of variant names alone is not a route comparison.

```bash
PYTHONPATH=src python3 -m company_intelligence system-build --database STRATEGY.sqlite --campaign SELECTED_CAMPAIGN.json --selected-plan SELECTED_PLAN.json --input CLAY_SYSTEM_DESIGN_INPUT.json --output-dir outputs/clay_system_design
```

It writes `clay_system_design.json` and `clay_execution_brief.md` and stores the design in SQLite. A second design for the same campaign version is rejected so earlier decisions cannot silently change. Use a new campaign version for a material revision. The template is a **shape example**; replace every placeholder and test proposed Clay formulas against positive, negative, missing, and boundary cases before giving the brief to the owner.

The older `company-start`, `framework-review`, `operator-plan`, and `campaign-frame-approve` commands remain for historical row-level experiments. They are not the entry point for building a new campaign system. The retired `discovery-plan` command remains blocked because it once skipped the causal chain.
