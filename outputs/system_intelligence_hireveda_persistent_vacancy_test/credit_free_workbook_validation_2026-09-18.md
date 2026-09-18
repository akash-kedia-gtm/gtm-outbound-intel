# Credit-free workbook validation

Source inspected locally: `/Users/akash/Downloads/Hireveda- Manual outbound.xlsx`.
No Clay action, AI call, enrichment, export, or external write was performed.

## Workbook inventory

| Sheet | Data rows | Relevant contents |
| --- | ---: | --- |
| Reachouts Tracker | 952 | LinkedIn post, outreach date, status, remarks, and message history |
| Leads | 4,294 | Company, lead source, role, role/job link, identification date, outreach status |

## Leads-sheet findings

- 1,375 unique company names.
- 1,472 unique non-empty role/job links.
- 1,089 duplicated non-empty role-link groups, representing 2,656 repeated rows
  beyond the first occurrence.
- 3281 rows contain a seniority keyword such as Chief, VP, Head, General
  Manager, or Director; this is a screening count, not a qualification result.
- 273 role names and 166 role links are blank; 13 identification dates are blank.
- Identification dates range from 2025-11-26 through 2026-09-07.

## What this can and cannot establish

The workbook can support a **credit-free baseline**: identify companies and
role records already present, preserve existing source links, find duplicates,
and route rows for review. It does **not** establish that a particular role
was continuously public for at least 45 days. `Identification Date` is not
automatically the first-public date, and a LinkedIn/job link does not by itself
prove current live status or same-mandate continuity.

For this campaign, a row may be labelled only as one of:

- `existing_record_needs_history`
- `possible_45_plus_proxy` when the available date is at least 45 days old
- `review_same_mandate`
- `missing_persistence_evidence`

It must not be labelled `confirmed_persistent_45_plus` without dated evidence
that connects the same role or stable job identity over time and a current
active check.

## Deduplication rule for later local processing

Do not deduplicate by title similarity. Use a layered key:

1. normalized role/job URL or stable job ID, when present;
2. canonical company identity/domain;
3. normalized role title and location as supporting fields;
4. date and source history to distinguish reposts from duplicate exports.

Rows that share a title but have different company identities or job links stay
separate. Rows with the same link but different outreach history remain one
underlying role record with an attached history, not silently deleted.

## Current testing status

This is a **credit-free local data validation**, not a live campaign pilot.
The software suite has 75 passing unit/synthetic checks. No Step 11 campaign
decision is recorded because the workbook lacks sufficient persistence evidence.
The next safe action is to create a local review view from these existing rows;
running Clay is not required.
