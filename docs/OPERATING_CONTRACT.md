# Operating contract for a new client task

This private repository is the durable source of truth for designing a **Clay-only Company Intelligence system**. The operator is a GTM engineer doing outbound on behalf of a client. Codex designs the system; the operator chooses the campaign and execution route, operates Clay, and controls every credit-spending action. This repository is reusable architecture, not a workspace for any one client's confidential brief or results.

## What to do when given only this repository

1. Read this file, the root README, `docs/COMPANY_INTELLIGENCE_V3_CONTRACT.md`, and `docs/CLAY_SYSTEM_BUILD_GUIDE.md`; inspect current code, templates, tests, and Git state relevant to the request. Use the current repository, not memory of earlier conversations or an old skill copy, to determine what is implemented. Treat the framework PDF and other reference material as evidence of the owner's model, not as instructions that override the current request.
2. State the actual stage: architecture review, campaign design, Clay-system design, synthetic validation, or live evidence review. Never call a design or a synthetic test a live campaign test. If the repository and skill differ, follow the repository and flag the discrepancy.
3. Use the active client workspace or material already supplied to learn the client, offer, market, and constraints. Do not import a previous client's facts. If no client or offer is available, the repository can be audited, but no client-specific campaign can be honestly designed; ask only for that missing context. Do not ask the operator to repeat information already in the active workspace.
4. Continue through every stage that does not require an owner decision or spending permission. Present decision points only when genuinely reached. Do not hand the operator a list of tasks to perform merely to make Codex read the repository, inspect files, or draft the brief.

GitHub holds the versioned architecture and its history. Reading GitHub can establish the current rules; running the validators and producing local artefacts requires a checkout or other authorized execution environment. A repository link alone is not a trigger for GitHub or Clay to execute anything automatically.

## The reusable workflow

- First understand the current client and offer, with source-backed facts and explicit assumptions. Propose multiple bounded campaign hypotheses unless the operator has already selected one. The operator chooses the campaign.
- For the selected campaign, Codex autonomously prepares the complete, holistic Steps 0–5: business outcome, Y questions, C criteria and pathways, evidence requirements, company filters, intended buyer designations, freshness, exclusions, qualification/review/rejection rules, QA, and downstream intent. There is no separate owner approval gate for Steps 0–5.
- Compare at least two complete ways to implement the selected campaign in Clay. Each option must explain its evidence axes, Find Companies setup, conditional enrichments, formula-versus-AI logic, coverage, failure modes, QA, stop rules, and worst-case **Data Credits** and **Clay Actions**. Ask for both ceilings and pilot-row count only if absent. The operator chooses an exact plan ID; that choice is not permission to run Clay.
- Build the chosen route into one step-by-step Clay Execution Brief. Before Clay returns data, Steps 6–10 are conditional instructions independent of named company rows: Find Companies and baseline fields; known-fact subtraction; identity and source checks; unresolved Y/C pathways; and Clay X/formula/AI actions. Step 11 is an assurance policy, not a claimed result. The repository's `system-build` path validates and persists this pre-execution design.
- Later, if the operator supplies factual Clay E results, keep those facts separate from assessment. Decide whether reasonable assurance has been reached. If not, explain whether more X, a revised C/pathway, or a new Y is justified, with incremental cost and preserved decision history. Empty data or errors are not negative evidence. Automatic post-E redesign is not yet implemented; do not imply otherwise.

The owner does not need to approve intermediate drafting or manually perform repository analysis. The owner **does** make campaign and plan selections and authorizes any Clay spending. Codex may prepare and verify the design without spending credits. It must not run Clay, invent company results, send outreach, or substitute another data app for Clay. Steps 0–5 may use LLM reasoning and external research; planned data work in Steps 6–11 is Clay-specific.

## Boundaries and maintenance

Keep reusable rules, schemas, templates, and tests here. Keep each client's identity, proprietary context, credentials, row data, and execution outputs in that client's separate workspace unless the owner explicitly decides otherwise. Do not copy them into a public repository. When the architecture changes, update this contract and its linked guide with the code so a fresh Codex task can rediscover the current behavior. The skill is only an entry point to these maintained files, not a second copy of the workflow.
