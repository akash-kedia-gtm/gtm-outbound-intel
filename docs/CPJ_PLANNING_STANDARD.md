# CPJ Planning Standard

This is the reusable Company–People–Job planning memory for future client campaigns. It is a planning standard, not permission to run a paid enrichment.

## Required order

1. Generate multiple campaign options.
2. Human selects one campaign.
3. Complete and freeze a holistic campaign brief.
4. Build at least two complete execution plans.
5. Compare coverage, cost at 10/100/1,000 rows, failure modes, and QA.
6. Human selects one execution plan.
7. Generate operator instructions and test the smallest useful sample.
8. Scale only after the sample passes QA and the user approves paid execution.

## Formula, AI, and research routing

- Use a formula when the answer follows explicit rules using data already in the row: normalization, exact filters, title keywords, date windows, counts, deduplication, fallbacks, and Boolean gates.
- Use AI only when the row contains the required evidence but correct treatment needs semantic interpretation, such as distinguishing an actual function leader from “assistant to” or “Editor-in-Chief.”
- Use web research only when the required evidence is absent and the campaign explicitly permits external research.
- Put formula rejection gates before paid AI. Run AI only for unresolved eligible rows.
- A generated formula is code. Preview it against positive, negative, missing, and boundary examples before applying it.

## Job-opening route learned on 2026-09-16

Clay's native **Find Active Job Openings — Clay** capability (`X-95D4EAD80A`) is the preferred first route when its structured filters cover the brief. It exposes company identifier, include/exclude title keywords, include/exclude locations, description keywords, recruiter presence, employment type, seniority, minimum and maximum days since posted, result limit, and reduced-data output.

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
