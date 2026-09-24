# Company Intelligence v3: reasoning contract

This is a maintained implementation summary of the owner's *First Principles GTM Framework — Company Intelligence v3.0* PDF, read on 2026-09-19. The PDF is the canonical business reference. This summary records the rules needed by the Clay system builder and the owner's clarified pre-execution operating model.

## Purpose and boundary

Company Intelligence buys enough confidence to decide whether a company is worth advancing for **one selected campaign**. It is not a generic company profile, score, or promise that a company will buy. People Intelligence, outreach, sequences, CRM, signals, and performance learning are separate contracts.

The original PDF explains the business sequence using a named company. The owner has clarified a preceding **system-building use** of the same 12 steps: before Clay has returned any rows, design the conditional Clay method for Steps 6–10 and the Step 11 assurance policy. This is not a second phase performed after a route is chosen. After Steps 0–5 and the full catalogue audit, every materially distinct feasible route must be carried through conditional Steps 6–10 and Step 11 before the owner compares and selects a strategy. Do not invent company facts or label designed steps as executed.

## Fixed causal order

| Step | Business question | Pre-execution Clay system output |
| --- | --- | --- |
| 0 | Which bounded campaign? | Several hypotheses proposed; owner selects exactly one. |
| 1 | What will this campaign achieve, decide, and predict? | Complete campaign brief with offer, target context, objective, decision, prediction, exclusions, targeting and QA context. |
| 2 | Why would the customer buy? | Customer outcome, stated without relying on feature names. |
| 3 | What must already be true for that outcome to matter? | Causal necessary conditions, not convenient filters. |
| 4 | What would each condition look like? | Observable definitions and limitations; multiple routes may be valid. |
| 5 | What facts could support, challenge, or rule out those definitions? | Evidence Requirements with scope, freshness, and decision impact, written before tool selection. |
| 6 | Which low-cost facts are available first? | Clay Find Companies filters and baseline fields, plus source limitations. |
| 7 | What does that baseline already answer? | Formula rules to mark each requirement answered, contradicted, irrelevant, or unknown. |
| 8 | Is this the right, active entity? | Domain, operating-presence, duplicate, and source-quality checks before paid actions. |
| 9 | Which remaining uncertainties could change the decision? | Connected Y questions, C criteria, alternative pathways, roles, and disqualifiers. Actual active paths depend on row results. |
| 10 | Which feasible combination of actions best reduces those uncertainties? | Conditional, costed Clay X bundle with exact inputs, order, outputs, and gaps. |
| 11 | Have we reached reasonable assurance? | Assumed policy for assessing returned E collectively and continuing or stopping. It is designed without screenshots; the actual decision awaits E. |

An output at each step must give the next step its input. When a requirement can already be answered by reliable baseline facts, do not buy the same fact again. A basic filter is not proof of a deeper condition.

The pre-execution portfolio is atomic: a Steps 0–5-only output is incomplete and must not be presented as the route-selection checkpoint. Each option must expose its source setup, formulas, quality controls, unresolved reasoning pathways, configured actions, cost/action model, QA, stop rules, evidence return contract, assumptions, and all Step 11 continuation/stop branches. Selection chooses among complete designs; it does not trigger a new design exercise.

## Y, C, X, E, Assessment, and Assurance

- **Y** is a material business question that can change advance, pause, reject, or the next learning action.
- **C** is an observable criterion bearing on a Y. Its role is required, supporting, alternative, or disqualifying. A Y may have several valid pathways of C combinations; a single favourable signal is not automatically sufficient.
- An **Evidence Requirement** is a precise fact needed to assess C. State it before choosing X.
- **X** is an exact company-information capability from the versioned canonical catalogue. Retrieve candidate Xs semantically from the active requirements, then validate scope, prerequisites, reliability, expected fields, cost, and order. A missing X is a capability gap, not negative evidence.
- **E** is the literal factual result, with source, time, scope, cost, status, and limitations. No data, staleness, ambiguity, and provider error are distinct from a fact that contradicts fit.
- **Assessment** interprets E against all affected C/Y pathways. Facts and interpretation remain separate; conflicts remain visible.
- **Assurance** records the current conclusion, material contradictions, residual uncertainty, budget, and next action. It is qualitative; no invented precision or hidden score.

## Step 11 loop

Reasonable assurance exists when the relevant active Y set is sufficiently supported, material contradictions have been handled, residual uncertainty is unlikely to change the decision, and further evidence has low expected value relative to cost and constraints.

After each E, re-evaluate **every affected C and Y**, including alternate pathways. If assurance is not reached:

1. When the same Y/C remains material and a better source could answer it, compare another Clay X bundle.
2. When the evidence changes the correct route to the Y, switch or revise the pathway and C criteria before choosing X.
3. When a new necessary condition becomes visible, add or revise C and its Evidence Requirement before choosing X.
4. When a genuinely new material business question appears, add Y, derive C and requirements, then choose X.
5. If no feasible or affordable source can resolve a material uncertainty, stop unresolved. Do not pass by default.
6. If usable evidence materially contradicts fit or establishes a disqualifier, stop negative.
7. If the active Y set is sufficiently supported and more research has low decision value, stop with reasonable assurance and advance the company-level decision. Do not claim purchase intent.

Every continuation records the E that caused it, the prior and revised reasoning, the next evidence need, additional Data Credits and Clay Actions, and why another action can change the decision. Preserve current state and append-only history. The LLM proposes bounded semantic judgments; deterministic code validates structure, identity, budgets, state transitions, and persistence.

## Exploration and composition rules

1. A fresh campaign-selection run compares at least 10 materially distinct company-level campaigns before owner selection.
2. A selected campaign explores at least 15 distinct evidence pathways after Steps 0–5 and before route composition.
3. A pathway is a possible way to establish one or more requirements. A route plan is a complete executable system. Never use the terms or IDs interchangeably.
4. Use AND across material Y questions or necessary requirements. Use OR across valid alternative pathways to the same requirement.
5. Share the same evidence action across pathways when one factual result genuinely answers them. Run conditional fallbacks only while an unresolved fact can still change the decision.
6. Compare the independent-pathway baseline with the composite route and verify both Data Credit and Clay Action savings. Reject dominated alternatives explicitly.
7. Fifteen is an exploration floor. It does not justify semantic duplicates, fake distinctions, or fifteen repeated purchases.

## Lifecycle and representation rules

Every run declares `fresh`, `resume_exact_version`, or `audit_only`. Campaign identity is hashed across the campaign ID/version and immutable offer, target, objective, company decision, prediction, name, and hypothesis. A mismatch blocks selection, preview, or freeze.

Operational specificity is required in addition to schema completeness. Find Companies filters need literal values. Each evidence action needs exact inputs, provider parameters, freshness, result limit, and output fields; search actions also need search terms and title/description filters. Assumptions that say configuration will happen “after selection” are stale once selection occurs.

The human Clay guide and machine JSON are two representations of one contract. The human guide uses numbered plain language, contains every Y, requirement, action, cost, QA rule, stop rule, and status boundary, and contains no raw JSON blocks. `system-preview` and human approval precede the immutable `system-build` freeze.

## Implemented post-E path

`evidence-review` imports factual returned E and requires exact identity, provenance, time, status, cost, limitations, and affected-node links. Separate assessments must cover every declared affected C/Y pair. The chosen assurance action is appended to history. `pilot-report` turns accumulated E into observed performance and route-optimizer inputs. Semantic reassessment remains supplied judgment, not an automatic claim by deterministic code.
