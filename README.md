# GTM Outbound Intelligence — Clay system design

This private repository designs a client campaign's Company Intelligence workflow for **Clay**. Codex prepares the strategy, evidence logic, route comparison, and exact Clay operator brief. The campaign owner operates Clay and decides whether to spend Data Credits and Clay Actions.

**Starting a new client task?** Give Codex this repository and the active client workspace. Codex should begin with the [operating contract](docs/OPERATING_CONTRACT.md), then inspect the current implementation and continue until a real owner decision is needed. The repository supplies the reusable method; the client workspace supplies that client's facts. A repository link by itself cannot identify an unstated client or cause Clay to run.

The reasoning chain is:

`Client / Seller → Selected Campaign → Y question → C criterion/pathway → Evidence Requirement → Clay X → E fact → Assessment → Assurance`

The canonical 12-step framework governs the design. Steps 0–5 establish the business logic; Steps 6–10 specify conditional Clay operations; Step 11 defines the assurance review used after factual evidence arrives. The [v3 reasoning contract](docs/COMPANY_INTELLIGENCE_V3_CONTRACT.md) captures the durable business rules, and the [Clay system build guide](docs/CLAY_SYSTEM_BUILD_GUIDE.md) is the current workflow. The older named-company engine remains available as a historical execution prototype, but it is not the entry point for building a new campaign system.

## Current campaign workflow

1. Declare the run as `fresh`, `resume_exact_version`, or `audit_only`. A fresh run cannot inherit a prior campaign silently.
2. Research the client and offer. For fresh exploration, compare at least **10** bounded company-level campaigns against outcome fit, observability, repeatability, market breadth, sales friction, signal diversity, and risk. If the owner already supplied an exact campaign, `campaign-register` records it without fake alternatives.
3. For each selected campaign, derive Steps 0–5 and audit the complete Company/Both catalogue. Explore at least **15** distinct evidence pathways before closure, including rejected and redundant pathways.
4. Compose overlapping pathways into adaptive routes: AND across material Y questions, OR across valid alternatives, shared base actions, conditional fallbacks, dominance decisions, and explicit credit/action savings. Every included route still contains complete conditional Steps 6–10 and its assumed Step 11 policy.
5. `plan-review` validates causal coverage, the full catalogue audit, pathway breadth, composition math, operational specificity, costs, and every complete alternative. The owner then selects one exact route ID.
6. `system-preview` renders the exact machine preview and plain-language operator guide without persistence. `system-preview-approve` records the human semantic review. Only then may `system-build` freeze the matching selected design.
7. The owner may operate Clay after separate spend authorization. `evidence-review` imports factual E, requires separate assessments for every declared affected C/Y pair, records one explicit continue/stop branch, and preserves append-only history.
8. `pilot-report` calculates observed found rate, error rate, resolution yield, decision-change yield, false-positive rate when labelled, actual cost, and route-optimizer input. A material route change still creates a new campaign version.

`system-build` remains **pre-execution only**. Returned E can now be imported and audited through `evidence-review`, but the repository does not let a model invent assessments or silently rewrite a frozen design. Passing tests or previews does not establish a live Clay result.

## Main files and commands

- `src/company_intelligence/`: schemas, SQLite storage, catalogue routing, design validation, and historical row-level reasoning code.
- `data/catalogue/Canonical_Clay_X_Catalogue_v3.xlsx`: human-maintained canonical X catalogue. The loader reads it and never edits it.
- `catalogue-audit-init --output CATALOGUE_AUDIT.json`: generates an unreviewed full Company/Both inventory. Complete its Step 5 evidence-fit assessments before `plan-review`; the validator rejects omitted or stale entries, including unpriced ones. This proves inventory coverage, not semantic correctness.
- `data/catalogue/Clay_Use_AI_Model_Costs_2026-09-16.json`: dated Clay model and price reference; verify current pricing in Clay before spending.
- `data/templates/run_manifest.json`: explicit fresh/resume/audit-only declaration.
- `data/templates/clay_system_design.json`: Steps 6–11 shape embedded in every route before `plan-review`. Replace all placeholders, add exact operational specifications, and specify formula QA.
- `data/templates/route_space_review.json`: minimum-15 pathway and composite-route contract.
- `data/templates/evidence_return.json`: factual E, separate assessments, and one assurance-loop branch.
- `data/templates/pilot_outcome_labels.json`: optional observed labels for false-positive measurement.
- `docs/CLAY_SYSTEM_BUILD_GUIDE.md`: exact workflow and boundary.
- `docs/OPERATING_CONTRACT.md`: standing instructions for a fresh client task and the boundary between repository, client workspace, Codex, and Clay.
- `tests/`: synthetic contract and design checks.

Run the local checks:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The fresh-run sequence is `run-declare` → `strategy-review --run-manifest ...` → `strategy-select` (or `campaign-register --run-manifest ...`) → `catalogue-audit-init` → `plan-review` → `plan-select` → `system-preview` → `system-preview-approve` → `system-build`. A manifest may instead be embedded in strategy input, but if both forms are supplied they must match. For a resume, use `campaign-resume`; it only re-exports a stored campaign when the manifest's ID, version, and canonical content hash match, and never creates a replacement v1. After an authorized Clay run, use `evidence-review` and then `pilot-report`. The selected plan and final design are saved against the exact campaign version and campaign identity hash.

The earlier `docs/CAMPAIGN_TEST_HANDOFF_PROTOCOL.md`, `docs/COMPANY_WORKFLOW_GUIDE.md`, `company-start`, `framework-review`, and `operator-plan` describe historical row-level experiments. The retired `discovery-plan` command remains blocked because it skipped the full causal reasoning chain.

The reusable architecture changes are documented in [the implementation change log](docs/ARCHITECTURE_IMPLEMENTATION_CHANGELOG_2026-09-24.md). Client-specific retrospectives, campaign artefacts, and evidence remain in their respective client workspaces and are not used to identify or brand the reusable architecture.

## Scope and current boundary

Client and offer research for Steps 0–5 may be LLM-led and source-backed. The planned data work in Steps 6–11 is Clay-only. Codex does not connect to Clay, return company rows, spend credits, source people, write outreach, or update a CRM in this repository.

The historical mock demo and benchmarks exercise storage, evidence separation, reassessment, and the four assurance outcomes. The optional LLM adapter produces bounded campaign/Y/C/evidence drafts; it does not operate Clay. A user-facing guided workflow and automatic post-E reasoning revision remain unimplemented.
