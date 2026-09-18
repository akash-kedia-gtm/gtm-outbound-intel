# Persistent leadership vacancy — execution-path audit

Date: 2026-09-18. This is a **readiness audit**, not a live company test.
The table below records the state found **before** the same-day software-gate
repair; the current state is summarized after the table.
The user selected the hypothesis: a consequential leadership role that remains
publicly active for at least 45 days may justify specialist search support,
especially when the mandate is narrow or has been reposted.

## What was checked

- Canonical *First Principles GTM Framework — Company Intelligence v3.0*,
  especially the 0–11 order, known-fact subtraction, evidence/assessment
  separation, and four decision outcomes.
- The saved `complete_campaign_test_plan.md` and the current campaign, plan,
  framework, run, and review entrypoints in the repository.
- The local unit/synthetic suite: 73 tests passed on this date. Those tests do
  not constitute a real-company pilot or establish the full campaign path.

| Required link | Current status | Evidence / limitation |
| --- | --- | --- |
| User-selected campaign | Selected in conversation, **not saved as a real campaign version** | `strategy-review` currently requires at least two options; the persistent-vacancy test creates a temporary synthetic selection. |
| Complete campaign-to-test plan | Written, **not yet human-reviewed or selected** | `complete_campaign_test_plan.md` covers Steps 0–11, three routes, costs, Clay setup, QA, and approval boundaries. It is prose, not a persisted structured plan portfolio. |
| Preliminary plan choice | **Missing** | No Plan A/B/C selection for this campaign. `plan-select` writes a JSON export but `company-start` does not require or bind that choice. |
| Approved campaign Steps 0–5 | **Synthetic only** | The campaign-specific test approves a temporary example frame, not a reviewed HireVeda version. |
| Named-company Steps 6–9 | **Missing for a real company** | The test stops at Step 5; no named employer was evaluated or identity checked. |
| Step 10 operator plan | Implemented generally, **not exercised for this campaign** | The code checks a case ledger, but no persistent-vacancy company case has reached Step 10. |
| Approved external execution and returned evidence | **Missing** | No Clay lookup, AI call, Data Credits, Actions, or actual job evidence used for this campaign. |
| Step 11 assessment and decision | **Missing** | No real company-level advance, continue, unresolved, or negative decision exists. |

## Verdict

**Not ready to claim a live campaign test.** At the initial audit, 73 passing
tests were unit/synthetic checks. A Git commit is a saved snapshot, not a plan
generator or execution agent. Codex authored the plan; the program validated
some contracts and sequence steps but did not require a selected plan before
`company-start`.

Before a real pilot, obtain the owner's review of the complete brief and
choice among plans, approve campaign Steps 0–5, then start a named-company
case. If Plan B is selected, identify its actual historical source and price
before representing it as a fixed-cost executable route. Clay execution
requires separate explicit approval after checking the live Actions and Data
Credit preview.

## Same-day repair, without a live pilot

The local code now supports registering a campaign already selected by the
owner, persisting an exact plan choice from a validated multi-plan portfolio,
and refusing a new company case without that stored choice and approved
Steps 0–5. Reviews reject a plan export changed after selection. The updated
suite has 75 passing **unit/synthetic** checks. This repairs the software
entrypoint but does not retroactively approve the HireVeda campaign brief,
select Plan A/B/C, create a real-company case, or provide live job evidence.

The 45-day distinction is material: Plan A's old posting date plus current
listing is a **screening proxy**, not proof that the same mandate remained
publicly active throughout. Advancing a company on the stated hypothesis
requires credible same-mandate history (Plan B) or a prospective recheck
(Plan C). Missing history means unresolved, not negative.
