# System Intelligence v1

This repository currently contains the first working checkpoint of the
**Company Intelligence** engine. It establishes and demonstrates the durable
records, catalogue layer, controlled evidence path, and decision loop:

`Client / Seller -> Campaign -> Prospect Company -> Run -> Y -> C -> Evidence Requirement -> X -> E -> Assessment -> Assurance`

It also records every material run-state change as a transition event. The
implementation deliberately does not include People Intelligence, signals,
audiences, sequencing, CRM connections, or a Clay integration.

## First checkpoint

The new package is in `src/company_intelligence/`:

- `schemas.py` defines the shared, validated data contracts.
- `storage.py` creates a local SQLite database and persists the contracts.
- `tests/` demonstrates a complete saved foundation for a single run.

Run the checks with:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Run the controlled end-to-end demonstration with:

```bash
PYTHONPATH=src python3 -m company_intelligence demo --output-dir outputs/company_intelligence_demo
```

It creates a local SQLite database, a JSON run export, and a human-readable
Markdown report. The demo uses controlled mock facts and is not live company research.

Run the controlled assurance benchmarks with:

```bash
PYTHONPATH=src python3 -m company_intelligence benchmarks --output-dir outputs/company_intelligence_benchmarks
```

They exercise every permitted outcome—continue, reasonable assurance,
unresolved, and negative assurance—and create an auditable output for each.

## Evidence routing

For each evidence requirement, the routing layer first filters the canonical
catalogue by Company scope, available inputs, capability type, and optional
per-X cost. A semantic proposal may then select only from those candidates.
The system validates exact canonical X IDs, order, prerequisites, and total
budget; it persists the resulting bundle and executable X candidates. If no
eligible capability exists, it records a capability gap instead of pretending
the evidence was obtained.

## Resuming and changing pathways

Runs and their transition history are persisted in SQLite. Reopening the same
database preserves the active Y and pathway. A defined fallback pathway can be
activated only when it belongs to that Y and has criteria; the switch records
why it happened and which records it affects. This is distinct from changing
an assessment: it records a change in the route of inquiry, not a new fact.

The existing HireVeda prototype files remain in place and are not used by this
new package.

## Client and prospect boundary

The system is operated by a GTM engineer for a client/seller. The client owns
the offer and campaign; the prospect company is the company being evaluated as
a potential buyer. For example, HireVeda is the client/seller and an
India-based company with a fresh leadership opening is the prospect. Every new
guided run requires this client context, so reports and evidence do not imply
that the client itself is being assessed.

## Campaign choice is human-controlled

In guided mode, the reasoning provider proposes several campaign options from
the client brief. The full option set is saved first. The operator then
selects exactly one option, creating a frozen client campaign strategy. A
prospect company is attached later only when running account-level Company
Intelligence for that chosen campaign.
For HireVeda, a fresh leadership opening can be one campaign hypothesis, but
it is not a mandatory system rule: another approved hypothesis, such as an
expansion-related leadership need, can be selected instead.

Create a visible, API-free strategy review from a JSON input file with:

```bash
PYTHONPATH=src python3 -m company_intelligence strategy-review --input CLIENT_STRATEGY.json --output-dir outputs/strategy_review
```

The resulting Markdown file shows every option and its business logic before
selection. The companion JSON contains the selection ID needed to freeze one
option with the `strategy-select` command. This workflow does not require a
prospect company or call an external AI service; ChatGPT or a human can prepare
the contract-shaped option file for review.
If the owner has **already selected** a campaign, use `campaign-register`
with `{"client": {...}, "selected_campaign": {...}}` instead. It saves that
one chosen campaign without fabricating extra options or requesting a company.

## Canonical Company Intelligence workflow

For every new selected campaign, first prepare the complete plan described in
`docs/CAMPAIGN_TEST_HANDOFF_PROTOCOL.md`; a selected campaign alone is not a
company test or permission to run Clay.
Before reporting that any test passed, apply that protocol's test-claim
checklist and name its actual scope. Passing synthetic checks does not establish
that a real campaign ran end to end.

The selected campaign has two useful human-controlled planning checkpoints:

1. A holistic campaign brief is frozen with target-company filters, eventual
   buyer designations, evidence definitions, freshness, qualification,
   rejection/review, budget, downstream intent, and QA.
2. At least two **preliminary** execution routes are compared for coverage,
   fixed and conditional cost, failure modes, and QA. The operator selects one
   by exact ID. This is not a per-company Step 10 bundle or spending approval.

Create that review with:

```bash
PYTHONPATH=src python3 -m company_intelligence plan-review --campaign SELECTED_CAMPAIGN.json --input PLAN_PORTFOLIO.json --output-dir outputs/plan_review
```

Record the human choice with `plan-select --database STRATEGY.sqlite
--portfolio EXECUTION_PLAN_PORTFOLIO.json --plan-id PLAN_ID --selected-by NAME
--output SELECTED_PLAN.json`. The exact plan is now saved in SQLite and bound
to later company cases; an arbitrary edited plan export cannot replace it.
The reusable decision rules and
the 2026-09-16 Clay CPJ lessons are recorded in
`docs/CPJ_PLANNING_STANDARD.md`.

Next, review and explicitly approve campaign-specific Steps 0–5 once for the
selected campaign version, then use `company-start` to create one bound case
per named company. See `docs/COMPANY_WORKFLOW_GUIDE.md` for those commands and
the draft JSON shape. The case inherits those approved rules unchanged;
Steps 6–9 record known
company facts, subtract what they already answer, verify the company's
identity, and frame the remaining questions and pathways. Review the ledger:

```bash
PYTHONPATH=src python3 -m company_intelligence framework-review --database STRATEGY.sqlite --campaign SELECTED_CAMPAIGN.json --case COMPANY_CASE.json --selected-plan SELECTED_PLAN.json --output-dir outputs/framework_review
```

The review lists all twelve steps as complete, pending, blocked, or not
reached. It can run with an incomplete case and shows exactly what is missing.
It reads the stored plan choice and rejects a changed plan export.
Step 10 accepts only still-unknown evidence requirements and exact Company-
scoped X IDs in the human-selected preliminary plan, checks the per-row cap,
and does not execute Clay. Once Steps 0–10 pass, render a manual operator plan:

```bash
PYTHONPATH=src python3 -m company_intelligence operator-plan --database STRATEGY.sqlite --campaign SELECTED_CAMPAIGN.json --case COMPANY_CASE.json --selected-plan SELECTED_PLAN.json --output outputs/framework_review/operator_plan.md
```

The old `discovery-plan` route has been retired because it could jump from
campaign selection to enrichments. Existing prototype outputs remain for
historical comparison; they are not approved instructions for another test.
Clay Find Companies can still provide candidate rows, but it is separate from
the canonical X bundle and does not replace the per-company Steps 6–9.

When a selected plan genuinely requires AI, its planning input must also supply an exact
Clay Use AI setup: source column, run condition, copy-paste prompt, structured
output schema, human-review rule, and a separate AI-cost note. A vague
instruction such as "classify with AI" is rejected before the plan is created.

The dated Clay Use AI pricing reference is stored at
`data/catalogue/Clay_Use_AI_Model_Costs_2026-09-16.json`. It preserves the 41
model options and per-row prices observed by the operator on 2026-09-16.
Future plans must use exact model names from this snapshot and should reconfirm
the live Clay price before a scaled run.

Formula columns are the default for deterministic transformation and gating.
AI is permitted only where the plan explains why an explicit formula cannot
make the decision reliably; external research is a third route used only when
required evidence is absent from the table.

## Manual Clay loop

The system can render a Manual Clay Operator Plan from an approved evidence
bundle. It names the exact canonical X ID, provider, required inputs, expected
cost, and a result-return template. You run those enrichments in Clay using
your own access and credits, then record the factual result back into the run.
The system does not interpret `no_data` or an execution error as negative
evidence, and it does not connect to Clay or send outreach in this mode.

## Canonical X catalogue

The project-owned master catalogue is
`data/catalogue/Canonical_Clay_X_Catalogue_v3.xlsx`. It is the v3 canonical
source with 1,224 X capabilities. Keep this Excel workbook human-maintained;
the loader reads it but never edits it. The older spreadsheet in `sources/` is
reference material only and is not the runtime catalogue.

## Current v1 boundary

The controlled demo proves the storage, catalogue, mock evidence, assessment,
assurance, and export architecture. A live LLM reasoning adapter is now
available as an *optional* boundary: it creates campaign/Y/C/evidence drafts
only, and never stores data or executes enrichment. It needs the optional
``openai`` package plus ``OPENAI_API_KEY`` and ``OPENAI_MODEL`` at runtime.
Those values are not stored in this repository. The live adapter has offline
contract tests but has deliberately not made a live network call here.

A live Clay provider and a user-facing guided/open run workflow remain
unimplemented.
