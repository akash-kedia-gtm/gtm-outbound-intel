# CPJ Planning Standard

This is the reusable Company–People–Job planning memory for future client campaigns. It is a planning standard, not permission to run a paid enrichment.

## Required order

The canonical Company Intelligence sequence is **Step 0 through Step 11** of
*First Principles GTM Framework — Company Intelligence v3.0*. Write a visible
output at every step. A selected campaign and a costed plan portfolio are not
substitutes for Steps 2–9.

0. Human selects one bounded campaign from multiple options.
1. Write the campaign brief: offer, target context, objective, company decision,
   prediction, and exclusions. Include downstream constraints and budget.
2. State the customer outcome the offer creates.
3. Derive the necessary customer conditions that make that outcome valuable.
4. Define observable measures and their limitations for each condition.
5. Define factual evidence needed, including scope, freshness, and what would
   support, challenge, or rule out each interpretation.
6. For each **named company**, record low-cost known facts with provenance.
7. Classify each evidence need as answered, contradicted, irrelevant, or unknown.
8. Verify the named operating company and domain; unresolved identity blocks
   paid evidence planning.
9. Frame remaining material questions, criteria, and alternate pathways.
10. Only now select exact catalogue X capabilities for unresolved needs and
    calculate their cost. A preliminary campaign-level plan choice is an option,
    not permission to enrich every row.
11. Record factual results separately from assessments and choose continue,
    stop with reasonable assurance, stop unresolved, or stop negative.

Clay Find Companies may source candidate rows before a named-company case. It
does not itself satisfy Steps 6–9. Compare multiple preliminary execution
approaches before selecting one, then adapt it to each company's remaining
evidence needs at Step 10. No live Clay test is implied by a planning artifact.

## Formula, AI, and research routing

- Use a formula when the answer follows explicit rules using data already in the row: normalization, exact filters, title keywords, date windows, counts, deduplication, fallbacks, and Boolean gates.
- Use AI only when the row contains the required evidence but correct treatment needs semantic interpretation, such as distinguishing an actual function leader from “assistant to” or “Editor-in-Chief.”
- Use web research only when the required evidence is absent and the campaign explicitly permits external research.
- Put formula rejection gates before paid AI. Run AI only for unresolved eligible rows.
- A generated formula is code. Preview it against positive, negative, missing, and boundary examples before applying it.

## Job-opening route learned on 2026-09-16

Clay's native **Find Active Job Openings — Clay** capability (`X-95D4EAD80A`) is a strong candidate **only when Step 5 and each named company's Step 9 justify job-opening evidence** and its structured filters cover the need. It exposes company identifier, include/exclude title keywords, include/exclude locations, description keywords, recruiter presence, employment type, seniority, minimum and maximum days since posted, result limit, and reduced-data output.

The generic **Company Job Openings** waterfall (`X-E1A96F2F37`) is a coverage fallback, not the default. Providers can return inconsistent schemas, status strings, oversized payloads, and false title-keyword matches. A waterfall requires deterministic normalization before any AI judgment.

## Campaign-brief minimum

A campaign brief is incomplete without the client offer, target-company rules, exclusions, eventual buyer designations, required evidence, freshness window, advance/reject/review rules, downstream intent, volume and budget limits, and QA rules. Naming eventual designations does not authorize People Intelligence during a Company Intelligence-only build.

## Cost controls

- Formula columns and filters are the default for transformation and do not consume Clay Actions or Data Credits.
- Record evidence-provider cost separately from AI cost.
- For conditional AI, show both worst-case cost and the formula `base cost + AI rate × eligible rows`.
- Reconfirm live provider/model pricing before a scaled run; dated catalogues are planning references only.
- Do not run any credit-consuming search, export, enrichment, or personal-contact access without the user's prior explicit approval.

## ChatGPT and Clay billing boundary

A paid ChatGPT subscription is not an OpenAI API balance. Clay can connect a separately created OpenAI API key and then avoid Clay Data Credits for that AI call, but OpenAI API usage is billed independently and Clay still records its platform Action. For the current manual workflow, rows can instead be exported for analysis in ChatGPT and re-imported, but that is a batch handoff rather than a live Clay AI column.

Official references:

- https://help.openai.com/en/articles/9039756-managing-your-work-in-the-api-platform-with-projects
- https://university.clay.com/docs/actions-data-credits
- https://university.clay.com/docs/use-ai-integration-overview
