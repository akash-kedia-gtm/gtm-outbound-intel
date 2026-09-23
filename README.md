# GTM Outbound Intelligence — Clay system design

This private repository designs a client campaign's Company Intelligence workflow for **Clay**. Codex prepares the strategy, evidence logic, route comparison, and exact Clay operator brief. The campaign owner operates Clay and decides whether to spend Data Credits and Clay Actions.

**Starting a new client task?** Give Codex this repository and the active client workspace. Codex should begin with the [operating contract](docs/OPERATING_CONTRACT.md), then inspect the current implementation and continue until a real owner decision is needed. The repository supplies the reusable method; the client workspace supplies that client's facts. A repository link by itself cannot identify an unstated client or cause Clay to run.

The reasoning chain is:

`Client / Seller → Selected Campaign → Y question → C criterion/pathway → Evidence Requirement → Clay X → E fact → Assessment → Assurance`

The canonical 12-step framework governs the design. Steps 0–5 establish the business logic; Steps 6–10 specify conditional Clay operations; Step 11 defines the assurance review used after factual evidence arrives. The [v3 reasoning contract](docs/COMPANY_INTELLIGENCE_V3_CONTRACT.md) captures the durable business rules, and the [Clay system build guide](docs/CLAY_SYSTEM_BUILD_GUIDE.md) is the current workflow. The older named-company engine remains available as a historical execution prototype, but it is not the entry point for building a new campaign system.

## Current campaign workflow

1. Codex researches the client and offer where needed, proposes multiple bounded campaigns, and saves the owner's selected campaign. If the owner already supplied a selected campaign, `campaign-register` saves it directly.
2. Codex autonomously derives shared Steps 0–5, audits the complete Company/Both canonical catalogue, and builds every identified feasible, materially distinct strategy through conditional Steps 6–10 and an assumed Step 11 assurance policy. Every option includes exact Find Companies setup, formulas, identity checks, Y/C pathways, X/AI columns, QA, stop rules, and complete Data Credit and Clay Action estimates. `plan-review` rejects the entire portfolio if any included strategy stops at Steps 0–5 or lacks its Step 11 policy. The owner sees these complete alternatives and only then chooses a route by exact ID.
3. After selection, `system-build` does no new planning. It freezes the already-validated selected strategy in SQLite and renders `clay_execution_brief.md`. It needs no additional design input, named company, screenshot, or Clay result.
4. The owner may later operate Clay and return factual E results. Each result should be assessed against every affected C, pathway, and Y. If reasonable assurance has not been reached, the reasoning may call for another X, a revised C/pathway, or a new Y. Every continuation must explain its cause and incremental cost.

The current `system-build` path is **pre-execution only**. Automatic ingestion of returned Clay results into a revised design has not been implemented. Passing synthetic tests does not establish a live Clay result.

## Main files and commands

- `src/company_intelligence/`: schemas, SQLite storage, catalogue routing, design validation, and historical row-level reasoning code.
- `data/catalogue/Canonical_Clay_X_Catalogue_v3.xlsx`: human-maintained canonical X catalogue. The loader reads it and never edits it.
- `catalogue-audit-init --output CATALOGUE_AUDIT.json`: generates an unreviewed full Company/Both inventory. Complete its Step 5 evidence-fit assessments before `plan-review`; the validator rejects omitted or stale entries, including unpriced ones. This proves inventory coverage, not semantic correctness.
- `data/catalogue/Clay_Use_AI_Model_Costs_2026-09-16.json`: dated Clay model and price reference; verify current pricing in Clay before spending.
- `data/templates/clay_system_design.json`: Steps 6–11 shape embedded in every route before `plan-review`. Replace all placeholders and specify formula QA.
- `docs/CLAY_SYSTEM_BUILD_GUIDE.md`: exact workflow and boundary.
- `docs/OPERATING_CONTRACT.md`: standing instructions for a fresh client task and the boundary between repository, client workspace, Codex, and Clay.
- `tests/`: synthetic contract and design checks.

Run the local checks:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The command sequence remains `strategy-review` → `strategy-select` (or `campaign-register`) → `plan-review` → `plan-select` → `system-build`, but the gate has changed: `plan-review` validates every option through Step 11; `plan-select` records the owner's choice; `system-build` only freezes and renders that existing design. The selected plan and final design are saved against the exact campaign version in SQLite.

The earlier `docs/CAMPAIGN_TEST_HANDOFF_PROTOCOL.md`, `docs/COMPANY_WORKFLOW_GUIDE.md`, `company-start`, `framework-review`, and `operator-plan` describe historical row-level experiments. The retired `discovery-plan` command remains blocked because it skipped the full causal reasoning chain.

## Scope and current boundary

Client and offer research for Steps 0–5 may be LLM-led and source-backed. The planned data work in Steps 6–11 is Clay-only. Codex does not connect to Clay, return company rows, spend credits, source people, write outreach, or update a CRM in this repository.

The historical mock demo and benchmarks exercise storage, evidence separation, reassessment, and the four assurance outcomes. The optional LLM adapter produces bounded campaign/Y/C/evidence drafts; it does not operate Clay. A user-facing guided workflow and automatic post-E reasoning revision remain unimplemented.
