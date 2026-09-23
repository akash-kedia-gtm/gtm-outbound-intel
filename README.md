# GTM Outbound Intelligence — Clay system design

This private repository designs a client campaign's Company Intelligence workflow for **Clay**. Codex prepares the strategy, evidence logic, route comparison, and exact Clay operator brief. The campaign owner operates Clay and decides whether to spend Data Credits and Clay Actions.

**Starting a new client task?** Give Codex this repository and the active client workspace. Codex should begin with the [operating contract](docs/OPERATING_CONTRACT.md), then inspect the current implementation and continue until a real owner decision is needed. The repository supplies the reusable method; the client workspace supplies that client's facts. A repository link by itself cannot identify an unstated client or cause Clay to run.

The reasoning chain is:

`Client / Seller → Selected Campaign → Y question → C criterion/pathway → Evidence Requirement → Clay X → E fact → Assessment → Assurance`

The canonical 12-step framework governs the design. Steps 0–5 establish the business logic; Steps 6–10 specify conditional Clay operations; Step 11 defines the assurance review used after factual evidence arrives. The [v3 reasoning contract](docs/COMPANY_INTELLIGENCE_V3_CONTRACT.md) captures the durable business rules, and the [Clay system build guide](docs/CLAY_SYSTEM_BUILD_GUIDE.md) is the current workflow. The older named-company engine remains available as a historical execution prototype, but it is not the entry point for building a new campaign system.

## Current campaign workflow

1. Codex researches the client and offer where needed, proposes multiple bounded campaigns, and saves the owner's selected campaign. If the owner already supplied a selected campaign, `campaign-register` saves it directly.
2. Codex autonomously derives Steps 0–5 and a holistic brief for that campaign, with an explicit causal review and specific factual requirements. It validates the complete artefact before claiming that **planning checkpoint** complete. It reviews the route space and compares every identified feasible, materially distinct Clay route—not merely the first two—with evidence axes, alternative pathways, coverage, limitations, and complete Data Credit and Clay Action estimates, including verified Find Companies/source cost. Each configured use has its own action ID even when actions share a canonical X. An explicit `no_limit` budget is allowed, but cost estimates remain mandatory. The owner chooses a route by exact ID. There is no separate approval gate for Steps 0–5.
3. `system-build` validates Steps 0–10 as a **design**, saves it in SQLite, and renders `clay_execution_brief.md`. It needs no named company or Clay result. The brief specifies Find Companies filters, formulas, identity checks, Y/C pathways, conditional X and AI columns, QA, stop rules, cost ceilings, and a Step 11 assurance policy.
4. The owner may later operate Clay and return factual E results. Each result should be assessed against every affected C, pathway, and Y. If reasonable assurance has not been reached, the reasoning may call for another X, a revised C/pathway, or a new Y. Every continuation must explain its cause and incremental cost.

The current `system-build` path is **pre-execution only**. Automatic ingestion of returned Clay results into a revised design has not been implemented. Passing synthetic tests does not establish a live Clay result.

## Main files and commands

- `src/company_intelligence/`: schemas, SQLite storage, catalogue routing, design validation, and historical row-level reasoning code.
- `data/catalogue/Canonical_Clay_X_Catalogue_v3.xlsx`: human-maintained canonical X catalogue. The loader reads it and never edits it.
- `catalogue-audit-init --output CATALOGUE_AUDIT.json`: generates an unreviewed full Company/Both inventory. Complete its Step 5 evidence-fit assessments before `plan-review`; the validator rejects omitted or stale entries, including unpriced ones. This proves inventory coverage, not semantic correctness.
- `data/catalogue/Clay_Use_AI_Model_Costs_2026-09-16.json`: dated Clay model and price reference; verify current pricing in Clay before spending.
- `data/templates/clay_system_design.json`: structure for a complete pre-execution design. Replace all placeholders and test generated formulas.
- `docs/CLAY_SYSTEM_BUILD_GUIDE.md`: exact workflow and boundary.
- `docs/OPERATING_CONTRACT.md`: standing instructions for a fresh client task and the boundary between repository, client workspace, Codex, and Clay.
- `tests/`: synthetic contract and design checks.

Run the local checks:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The current command sequence is `strategy-review` → `strategy-select` (or `campaign-register` for an already chosen campaign) → `plan-review` → `plan-select` → `system-build`. The [build guide](docs/CLAY_SYSTEM_BUILD_GUIDE.md) explains the input and output at each stage. The selected plan and final design are saved against the exact campaign version in SQLite.

The earlier `docs/CAMPAIGN_TEST_HANDOFF_PROTOCOL.md`, `docs/COMPANY_WORKFLOW_GUIDE.md`, `company-start`, `framework-review`, and `operator-plan` describe historical row-level experiments. The retired `discovery-plan` command remains blocked because it skipped the full causal reasoning chain.

## Scope and current boundary

Client and offer research for Steps 0–5 may be LLM-led and source-backed. The planned data work in Steps 6–11 is Clay-only. Codex does not connect to Clay, return company rows, spend credits, source people, write outreach, or update a CRM in this repository.

The historical mock demo and benchmarks exercise storage, evidence separation, reassessment, and the four assurance outcomes. The optional LLM adapter produces bounded campaign/Y/C/evidence drafts; it does not operate Clay. A user-facing guided workflow and automatic post-E reasoning revision remain unimplemented.
