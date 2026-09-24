import json
import tempfile
import unittest
from pathlib import Path

from company_intelligence.plan_portfolio import create_execution_plan_portfolio, select_execution_plan
from company_intelligence.catalogue.audit import audit_template
from company_intelligence.catalogue.audit import validate_catalogue_audit
from company_intelligence.catalogue.loader import load_bundled_canonical_catalogue
from company_intelligence.schemas import CampaignBrief, CampaignPlanSelection, CampaignSelection, CampaignVersion, ClientProfile
from company_intelligence.storage import CompanyIntelligenceStore


def brief():
    return {
        "product_offer": "Executive search",
        "target_company_context": "Growth companies",
        "objective": "Prioritize companies",
        "company_decision": "Whether to advance",
        "prediction_target": "Leadership-search need",
        "target_company_filters": [{"field": "Location", "operator": "is", "value": "India", "reason": "Market"}],
        "target_designations": ["Founder", "CEO"],
        "evidence_requirements": [{"id": "r1", "requirement": "Published current senior role listing with employer and posting date"}],
        "freshness_rules": {"minimum_days_since_posted": 0, "maximum_days_since_posted": 14},
        "qualification_rules": ["Two distinct senior functions"],
        "rejection_rules": ["No fresh senior role"],
        "review_rules": ["Ambiguous title"],
        "downstream_intent": ["Support later buyer selection"],
        "volume_and_budget": {"pilot_rows": 10, "maximum_credits_per_row": 4,
                              "maximum_data_credits": 40, "maximum_clay_actions": 40},
        "quality_assurance": ["Review every pilot row"],
    }


def system_design(mode="formula", action_id="jobs-lookup", x_id="X-95D4EAD80A", requirement_ids=None):
    requirement_ids = requirement_ids or ["r1"]
    decision = {
        "column_name": "Decision", "mode": mode, "run_condition": "Evidence exists",
        "input_columns": "Evidence",
    }
    if mode == "formula":
        decision["clay_formula"] = "IF({{Evidence}}, 'review', 'unknown')"
    else:
        decision.update({
            "model": "Helium", "prompt": "Classify only the supplied evidence against the stated requirement.",
            "output_schema": "status, rationale, source", "human_review_rule": "Review ambiguous or conflicting evidence",
        })
    rules = [{
        "requirement_id": requirement_id, "source_columns": "Company Domain",
        "clay_formula": "IF({{Company Domain}}, 'unknown', 'unknown')",
        "unknown_when": "Required source evidence is missing or inconclusive",
    } for requirement_id in requirement_ids]
    criteria = [{"requirement_id": requirement_id, "criterion": "Testable evidence criterion", "role": "required"}
                for requirement_id in requirement_ids]
    return {
        "steps": {
            "6": {"source_setup": "Create the Clay table with Find Companies and map the company domain",
                  "source_limitations": "Coverage varies by company and source recency",
                  "find_companies": {"max_rows": 10,
                                     "filters": [{"field": "Location", "operator": "is", "value": "India", "reason": "Campaign geography"}],
                                     "baseline_columns": [{"name": "Company Domain", "clay_source": "Find Companies domain", "purpose": "Identity and action input"}]}},
            "7": {"requirement_rules": rules},
            "8": {"checks": [{"name": "Company identity", "clay_rule": "Validate domain and duplicate status", "on_failure": "Hold row; run no paid action"}]},
            "9": {"questions": [{"id": "y-1", "question": "Does the evidence support campaign fit?", "why_it_matters": "Changes advance or reject decision",
                                   "pathways": [{"id": "path-1", "name": "Direct evidence", "reason": "Tests the defined requirements", "criteria": criteria}]}]},
            "10": {"table_name": "Campaign pilot", "run_order": "Run baseline and identity checks before conditional evidence actions",
                   "evidence_columns": [{"action_id": action_id, "x_id": x_id, "column_name": "Evidence", "input_columns": "Company Domain",
                                         "run_condition": "Eligible and still unknown", "setup": "Configure the exact canonical action inputs",
                                         "requirement_ids": requirement_ids, "output_field": "Factual result",
                                         "operational_spec": {"operation_type": "lookup",
                                                              "input_mapping": {"company_domain": "Company Domain"},
                                                              "provider_parameters": {"record_type": "current company job listings"},
                                                              "freshness_rule": "Return roles posted within the campaign evidence window",
                                                              "result_limit": 20,
                                                              "output_fields": ["title", "employer", "posting_date", "source_url", "provider_status"]}}],
                   "decision_columns": [decision],
                   "qa_cases": [{"case_type": "positive", "scenario": "Source supports the requirement", "expected_behavior": "Support with provenance"},
                                {"case_type": "negative", "scenario": "Usable source contradicts it", "expected_behavior": "Contradiction, not error"},
                                {"case_type": "missing", "scenario": "Missing or failed source", "expected_behavior": "Unknown, not negative"},
                                {"case_type": "boundary", "scenario": "Value equals the stated boundary", "expected_behavior": "Apply boundary consistently"}],
                   "stop_rules": ["Stop if evidence cannot be mapped to a requirement"],
                   "return_instructions": "Return row ID, facts, source, observed date, status, credits, actions, and limitations"},
        },
        "pre_execution_assumptions": [
            "No Clay evidence exists yet, so no assurance conclusion is claimed.",
            "Future screenshots or exports will be assessed against all affected criteria.",
            "Missing data and provider errors remain unknown rather than negative.",
        ],
        "assurance_loop": {
            "mode": "pre_execution_policy_without_evidence",
            "reasonable_assurance": "Stop when active questions are sufficiently supported and more evidence is unlikely to change the decision.",
            "more_x": "Compare another Clay X when the same material criterion remains unresolved.",
            "revise_pathway": "Revise or switch the pathway when returned evidence changes the appropriate route.",
            "add_c": "Add or revise C and its evidence requirement when evidence reveals a missing material condition.",
            "add_y": "Add a new Y only when evidence reveals a new material business question.",
            "stop_unresolved": "Stop unresolved when no feasible or affordable evidence route remains.",
            "stop_negative": "Stop negative only when usable evidence establishes contradiction or a disqualifier.",
        },
    }


def plan(plan_id, mode="formula", cost=0):
    step = {
        "mode": mode, "purpose": "Classify supplied jobs", "run_condition": "Jobs is not empty",
        "credits_per_processed_row": cost,
    }
    if mode == "formula":
        step["deterministic_rule"] = "Count distinct mapped functions"
    else:
        step["why_formula_is_insufficient"] = "Ambiguous titles require semantic interpretation"
        step["model"] = "Helium"
    return {
        "plan_id": plan_id, "name": plan_id, "summary": "Complete option", "approach": "Native job search",
        "evidence_steps": [{"action_id": "jobs-lookup", "x_id": "X-95D4EAD80A", "purpose": "Find active jobs", "run_when": "Every candidate",
                            "requirement_ids": ["r1"], "why_this_x_answers_requirement": "Returns current role listings and posting dates"}],
        "decision_steps": [step], "expected_coverage": "Structured current jobs",
        "strengths": ["Low cost"], "limitations": ["Source coverage"], "risks": ["Missing data"],
        "qa_steps": ["Test ten rows"], "stop_rules": ["Stop on source error"], "pilot_rows": 10,
        "clay_actions_per_row": 2, "action_estimate_basis": "One job lookup and one conditional classification action",
        "source_cost": {"verification_status": "verified", "data_credits_per_row": 0,
                        "fixed_data_credits": 0, "clay_actions_per_row": 1,
                        "basis": "Synthetic fixture treats candidate sourcing as zero credits",
                        "verification_source": "Synthetic test pricing fixture",
                        "verified_at": "2026-09-21"},
        "system_design": system_design(mode=mode),
    }


def campaign_steps(campaign, campaign_brief):
    return {
        "0": {"campaign_id": campaign.campaign_id, "selection_reason": "Owner chose this bounded campaign"},
        "1": {"offer": campaign_brief["product_offer"],
              "target_context": campaign_brief["target_company_context"],
              "objective": campaign_brief["objective"],
              "company_decision": campaign_brief["company_decision"],
              "prediction": campaign_brief["prediction_target"],
              "exclusions_note": "Company intelligence only"},
        "2": {"customer_outcome": "Reduce time spent finding leadership talent",
              "why_the_offer_creates_it": "Specialist search expands candidate coverage"},
        "3": {"conditions": [{"id": "c1", "condition": "A consequential search is needed",
                              "why_value_depends_on_it": "Routine roles do not warrant specialist search"}]},
        "4": {"observables": [{"id": "o1", "condition_id": "c1", "measure": "Active leadership vacancy",
                               "limitations": "A job title alone does not prove difficulty"}]},
        "5": {"requirements": [{"id": "r1", "observable_id": "o1", "fact_needed": "Published current senior role listing with employer and posting date",
                                "source_type": "Employer careers page", "decision_impact": "A current consequential role supports further review",
                                "scope": "Company", "freshness": "Current", "supports": "Active role",
                                "challenges": "Ambiguous date", "rules_out": "Closed role"}]},
    }


def causal_review():
    return [{"condition_id": "c1", "counterfactual": "Without a consequential search the outcome has little value",
             "outcome_dependency": "The offer solves a difficult leadership search, not routine hiring",
             "proxy_risk": "An open role alone does not establish search difficulty",
             "verdict": "necessary"}]


def route_space(*route_ids):
    assessment = {
        "evidence_coverage": "Covers the named Step Five requirement",
        "source_quality": "Public company source with reviewable provenance",
        "cost": "Exact catalogue X and estimated action cost",
        "manual_effort": "Human reviews any ambiguous company evidence",
        "failure_modes": "Missing source text leaves fit unresolved",
    }
    audit = audit_template(load_bundled_canonical_catalogue())
    for item in audit["assessments"]:
        item.update(disposition="not_relevant", reason="Synthetic fixture excludes this capability from the sole job-listing requirement")
        if item["x_id"] == "X-95D4EAD80A":
            item.update(disposition="candidate", requirement_ids=["r1"],
                        reason="Synthetic fixture maps this current jobs capability to the published role requirement",
                        input_review="Company identifier is available in the synthetic test fixture",
                        output_review="Returns current role listings suitable for this synthetic requirement",
                        limitations_review="Provider coverage gaps leave the answer unresolved in tests",
                        source_review="Provider source status is inspected in the test fixture",
                        constraints_review="Geography and company type constraints require operator review")
    pathway_candidates = [
        {"pathway_id": "path-{:02d}".format(index), "name": "Evidence pathway {}".format(index),
         "y_ids": ["y-1"], "requirement_ids": ["r1"], "evidence_family": "Public evidence family {}".format(index),
         "distinctive_axis": "Distinct source or verification method {}".format(index),
         "source_quality": "Source provenance is reviewable for pathway {}".format(index),
         "failure_mode": "Missing provider coverage leaves pathway {} unresolved".format(index),
         "disposition": "included" if index <= len(route_ids) else "redundant"}
        for index in range(1, 16)
    ]
    return {
        "generation_basis": "Compared distinct Clay evidence sources after defining the factual requirement",
        "comparison_dimensions": ["evidence_coverage", "source_quality", "cost", "manual_effort", "failure_modes"],
        "closure_reason": "No other distinct feasible route was identified after reviewing the catalogue",
        "unassessed_candidates": [],
        "catalogue_audit": audit,
        "pathway_candidates": pathway_candidates,
        "composition_review": {
            "logic": "AND_across_material_Y_OR_within_alternative_pathways",
            "shared_action_policy": "Reuse one factual action whenever it answers the same requirement across pathways.",
            "fallback_policy": "Run a fallback only when the linked requirement remains unresolved and decision relevant.",
            "dominance_policy": "Exclude a higher-cost pathway when it adds no evidence coverage or source-quality advantage.",
            "recommended_plan_id": route_ids[0] if route_ids else None,
            "composites": [
                {"plan_id": route_id, "pathway_ids": [item["pathway_id"] for item in pathway_candidates],
                 "shared_action_ids": ["jobs-lookup"], "conditional_fallback_action_ids": [],
                 "dominance_decisions": ["Synthetic fixture retains this plan for comparison."],
                 "independent_worst_case_credits_per_row": 100,
                 "independent_actions_per_row": 100}
                for route_id in route_ids
            ],
        },
        "candidates": [
            {"route_id": route_id, "requirement_ids": ["r1"], "disposition": "included",
             "distinctive_axis": "Different source and verification route for the requirement",
             "assessment_reason": "Feasible option requiring a full cost and coverage comparison",
             "dimension_assessment": assessment}
            for route_id in route_ids
        ],
    }


class PlanPortfolioTests(unittest.TestCase):
    def test_catalogue_audit_rejects_omissions_unreviewed_and_keyword_subsets(self):
        catalogue = load_bundled_canonical_catalogue()
        audit = route_space("a", "b")["catalogue_audit"]
        planned = [plan("a"), plan("b")]
        validate_catalogue_audit(audit, catalogue, {"r1"}, planned)
        audit["assessments"].pop()
        with self.assertRaisesRegex(ValueError, "every Company/Both capability"):
            validate_catalogue_audit(audit, catalogue, {"r1"}, planned)
        audit = audit_template(catalogue)
        with self.assertRaisesRegex(ValueError, "Unreviewed catalogue capability"):
            validate_catalogue_audit(audit, catalogue, {"r1"}, planned)
        audit = route_space("a", "b")["catalogue_audit"]
        audit["scope"] = "keyword_matches_only"
        with self.assertRaisesRegex(ValueError, "priced or keyword subset"):
            validate_catalogue_audit(audit, catalogue, {"r1"}, planned)

    def test_catalogue_audit_cannot_silently_discard_unpriced_relevant_x(self):
        catalogue = load_bundled_canonical_catalogue()
        audit = route_space("a", "b")["catalogue_audit"]
        unpriced = next(item for item in catalogue if item.applies_to in {"Company", "Both"}
                        and (item.estimated_cost is None or item.cost_unit != "credits_per_row"))
        row = next(item for item in audit["assessments"] if item["x_id"] == unpriced.x_id)
        row.update(disposition="candidate", requirement_ids=["r1"],
                   reason="Potential evidence source requires a separate feasibility and pricing check",
                   input_review="Required inputs must be checked against campaign fields",
                   output_review="Potential output must be tested against the factual requirement",
                   limitations_review="Provider limitations need a specific operator review before inclusion",
                   source_review="Source match status is not assumed from catalogue name",
                   constraints_review="Geographic and industry constraints need an explicit check")
        validate_catalogue_audit(audit, catalogue, {"r1"}, [plan("a"), plan("b")])
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            unresolved = plan("unresolved")
            unresolved["evidence_steps"][0]["x_id"] = unpriced.x_id
            unresolved["system_design"]["steps"]["10"]["evidence_columns"][0]["x_id"] = unpriced.x_id
            review = route_space("unresolved", "good")
            review["catalogue_audit"] = audit
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": review,
                "execution_plans": [unresolved, plan("good")],
            }))
            with self.assertRaisesRegex(ValueError, "verified normalized cost"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            unresolved["evidence_steps"][0]["cost_assumption"] = {
                "pricing_status": "verified_normalized_cost", "data_credits_per_row": 1.25,
                "fixed_data_credits": 0, "basis": "One verified provider run per candidate row",
                "verification_source": "Synthetic provider pricing snapshot", "verified_at": "2026-09-23",
            }
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": review,
                "execution_plans": [unresolved, plan("good")],
            }))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "costed")
            portfolio = json.loads(outputs["portfolio_json"].read_text())
            self.assertEqual(portfolio["execution_plans"][0]["evidence_steps"][0]["credits_per_row"], 1.25)

    def test_plan_uses_action_instances_and_requires_verified_source_cost(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            duplicate = plan("duplicate")
            duplicate["evidence_steps"].append(dict(duplicate["evidence_steps"][0]))
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": route_space("duplicate", "good"),
                "execution_plans": [duplicate, plan("good")],
            }))
            with self.assertRaisesRegex(ValueError, "unique action_id"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "duplicate")
            unknown_cost = plan("unknown-cost")
            unknown_cost["source_cost"]["verification_status"] = "unknown"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": route_space("unknown-cost", "good"),
                "execution_plans": [unknown_cost, plan("good")],
            }))
            with self.assertRaisesRegex(ValueError, "source pricing must be verified"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "cost")

    def test_plan_review_rejects_any_route_without_complete_steps_six_to_eleven(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            incomplete = plan("incomplete")
            del incomplete["system_design"]["steps"]["10"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": route_space("incomplete", "good"),
                "execution_plans": [incomplete, plan("good")],
            }))
            with self.assertRaisesRegex(ValueError, "conditional Steps 6–10"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "missing-step")
            incomplete = plan("incomplete")
            del incomplete["system_design"]["assurance_loop"]["add_c"]
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": route_space("incomplete", "good"),
                "execution_plans": [incomplete, plan("good")],
            }))
            with self.assertRaisesRegex(ValueError, "add_c"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "missing-assurance")

    def test_plan_review_cannot_close_with_unassessed_routes(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            review = route_space("route-a", "route-b")
            review["unassessed_candidates"] = ["Potential third route"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": review,
                "execution_plans": [plan("route-a"), plan("route-b")],
            }))
            with self.assertRaisesRegex(ValueError, "Resolve all known candidate routes"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_known_viable_third_route_cannot_be_left_as_optional_idea(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(),
                "route_space_review": route_space("route-a", "route-b", "route-c"),
                "execution_plans": [plan("route-a"), plan("route-b")],
            }))
            with self.assertRaisesRegex(ValueError, "Every included viable route needs one full costed plan"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_excluded_route_needs_an_explicit_nonviable_disposition(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            review = route_space("route-a", "route-b")
            review["candidates"].append({
                "route_id": "route-c", "requirement_ids": ["r1"], "disposition": "redundant",
                "distinctive_axis": "Same evidence source and workflow as route-a",
                "assessment_reason": "Adds no decision-relevant coverage beyond the fully costed route-a",
                "dimension_assessment": route_space("unused")["candidates"][0]["dimension_assessment"],
            })
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": review,
                "execution_plans": [plan("route-a"), plan("route-b")],
            }))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            self.assertIn("route-c", outputs["portfolio"].read_text())
            review["candidates"][2]["disposition"] = "other_valid_variant"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()),
                "causal_review": causal_review(), "route_space_review": review,
                "execution_plans": [plan("route-a"), plan("route-b")],
            }))
            with self.assertRaisesRegex(ValueError, "feasible distinct route must be included"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "other")

    def test_regulated_evidence_campaign_can_be_fully_planned_without_job_signal_or_spend_cap(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Regulated evidence governance", "Traceable literature decisions", "v1",
                                       selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            business_brief = brief()
            business_brief.update({
                "product_offer": "Evidence synthesis workflow platform",
                "target_company_context": "Biotech and pharmaceutical organizations",
                "prediction_target": "Material governed literature-evidence work",
                "evidence_requirements": [{"id": "r1", "requirement": "Company website explicitly names systematic literature review work for medical decisions"}],
                "freshness_rules": {"company_evidence": "Current public source"},
                "qualification_rules": ["Named literature-evidence workflow with decision use"],
                "rejection_rules": ["Only a generic life-sciences label"],
                "review_rules": ["Unclear whether the workflow is company-operated"],
            })
            business_brief["volume_and_budget"].update({
                "maximum_credits_per_row": "no_limit", "maximum_data_credits": "no_limit",
                "maximum_clay_actions": "no_limit",
            })
            steps = campaign_steps(campaign, business_brief)
            steps["2"] = {"customer_outcome": "Produce traceable and defensible literature evidence for regulated decisions",
                          "why_the_offer_creates_it": "The workflow preserves protocols, human review, and source trails"}
            steps["3"] = {"conditions": [{"id": "c1", "condition": "Literature evidence informs a material scientific decision",
                                          "why_value_depends_on_it": "Without such decisions the audit workflow has little value"}]}
            steps["4"] = {"observables": [{"id": "o1", "condition_id": "c1",
                                          "measure": "Public description of systematic literature review in medical work",
                                          "limitations": "A service description does not establish current workload"}]}
            steps["5"] = {"requirements": [{"id": "r1", "observable_id": "o1",
                                           "fact_needed": "Company website explicitly names systematic literature review work for medical decisions",
                                           "source_type": "Company-owned website", "decision_impact": "Supports further evidence-governance review",
                                           "scope": "Company", "freshness": "Current public source",
                                           "supports": "Named workflow", "challenges": "Stale or vague claim",
                                           "rules_out": "No such workflow after source review"}]}
            review = [{"condition_id": "c1", "counterfactual": "Without literature-based decisions the workflow has no clear buyer outcome",
                       "outcome_dependency": "Governance value attaches to decisions requiring defensible published evidence",
                       "proxy_risk": "A life-sciences label alone does not prove evidence work",
                       "verdict": "necessary"}]
            routes = [plan("website-keywords"), plan("company-description")]
            for route, x_id in zip(routes, ("X-D637DE4841", "X-0A283ED7E5")):
                route["evidence_steps"][0].update({"x_id": x_id, "purpose": "Find public evidence-work description",
                                                   "why_this_x_answers_requirement": "Examines public company text for the named workflow"})
                route["system_design"]["steps"]["10"]["evidence_columns"][0]["x_id"] = x_id
                route["decision_steps"][0].update({"purpose": "Classify supplied evidence-work text",
                                                   "run_condition": "Evidence-work text is present",
                                                   "deterministic_rule": "Flag explicit named workflow terms"})
            route_review = route_space("website-keywords", "company-description")
            for item in route_review["catalogue_audit"]["assessments"]:
                if item["x_id"] in {"X-D637DE4841", "X-0A283ED7E5"}:
                    item.update(disposition="candidate", requirement_ids=["r1"],
                                reason="Synthetic fixture maps public company text to the named workflow requirement",
                                input_review="Company domain is supplied in the synthetic test fixture",
                                output_review="Public company text can state the relevant evidence workflow",
                                limitations_review="A generic mention cannot confirm actual present workload",
                                source_review="Company owned text is assessed as the source type",
                                constraints_review="Geography and industry constraints require operator review")
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": business_brief, "campaign_steps": steps,
                                              "causal_review": review, "route_space_review": route_review,
                                              "execution_plans": routes}))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            self.assertIn("Causal review", outputs["brief"].read_text())
            self.assertNotIn("active jobs", outputs["portfolio"].read_text().lower())
            self.assertEqual(len(json.loads(outputs["portfolio_json"].read_text())["execution_plans"]), 2)

    def test_no_limit_allows_comparison_but_keeps_cost_estimates(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Regulated evidence workflow", "Evidence governance", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            business_brief = brief()
            business_brief["volume_and_budget"].update({
                "maximum_credits_per_row": "no_limit", "maximum_data_credits": "no_limit",
                "maximum_clay_actions": "no_limit",
            })
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": business_brief,
                                              "campaign_steps": campaign_steps(campaign, business_brief),
                                              "causal_review": causal_review(), "route_space_review": route_space("route-a", "route-b"),
                                              "execution_plans": [plan("route-a"), plan("route-b")]}))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            portfolio = json.loads(outputs["portfolio_json"].read_text())
            self.assertEqual(portfolio["campaign_brief"]["volume_and_budget"]["maximum_data_credits"], "no_limit")
            self.assertEqual(portfolio["execution_plans"][0]["cost_model"]["worst_case_pilot_credits"], 5)
            self.assertEqual(portfolio["execution_plans"][0]["cost_model"]["worst_case_pilot_actions"], 20)

    def test_placeholder_evidence_and_unaudited_conditions_cannot_be_reviewed(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Regulated evidence workflow", "Evidence governance", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            steps = campaign_steps(campaign, brief())
            steps["5"]["requirements"][0]["fact_needed"] = "source-backed proof of the relevant workflow"
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": brief(), "campaign_steps": steps,
                                              "causal_review": causal_review(), "route_space_review": route_space("route-a", "route-b"),
                                              "execution_plans": [plan("route-a"), plan("route-b")]}))
            with self.assertRaisesRegex(ValueError, "specific fact, not a placeholder"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            steps = campaign_steps(campaign, brief())
            input_path.write_text(json.dumps({"campaign_brief": brief(), "campaign_steps": steps,
                                              "execution_plans": [plan("route-a"), plan("route-b")]}))
            with self.assertRaisesRegex(ValueError, "Causal review must examine"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_clay_x_cannot_be_planned_without_a_step_five_link(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Regulated evidence workflow", "Evidence governance", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            unlinked = plan("unlinked")
            unlinked["evidence_steps"][0]["requirement_ids"] = ["unrelated-requirement"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": brief(),
                                              "campaign_steps": campaign_steps(campaign, brief()),
                                              "causal_review": causal_review(), "route_space_review": route_space("unlinked", "linked"),
                                              "execution_plans": [unlinked, plan("linked")]}))
            with self.assertRaisesRegex(ValueError, "exact Step 5 requirement IDs"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_plan_comparison_requires_complete_causal_steps_and_action_ceiling(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path = root / "campaign.json"
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            steps = campaign_steps(campaign, brief())
            del steps["5"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": brief(), "campaign_steps": steps, "causal_review": causal_review(), "route_space_review": route_space("a", "b"),
                                              "execution_plans": [plan("a"), plan("b")]}))
            with self.assertRaisesRegex(ValueError, "campaign Steps 0–5"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            budgetless = brief()
            del budgetless["volume_and_budget"]["maximum_clay_actions"]
            input_path.write_text(json.dumps({"campaign_brief": budgetless,
                                              "campaign_steps": campaign_steps(campaign, brief()), "causal_review": causal_review(), "route_space_review": route_space("a", "b"),
                                              "execution_plans": [plan("a"), plan("b")]}))
            with self.assertRaisesRegex(ValueError, "Budget fields must be explicit"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_complete_portfolio_requires_human_selection(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            store = CompanyIntelligenceStore(root / "strategy.sqlite")
            client = store.save(ClientProfile("Test seller", "https://seller.example", "Executive search"))
            human_selection = store.save(CampaignSelection(client.client_id, [{"name": "Campaign"}],
                                                           selected_campaign_name="Campaign", status="selected"))
            campaign = store.save(CampaignVersion("Campaign", "Hypothesis", "v1", client_id=client.client_id,
                                                  selection_id=human_selection.selection_id))
            campaign_brief = brief()
            store.save(CampaignBrief(campaign.campaign_id, campaign_brief["product_offer"],
                                     campaign_brief["target_company_context"], campaign_brief["objective"],
                                     campaign_brief["company_decision"], campaign_brief["prediction_target"]))
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            input_path = root / "input.json"
            input_path.write_text(json.dumps({
                "campaign_brief": brief(),
                "campaign_steps": campaign_steps(campaign, campaign_brief), "causal_review": causal_review(), "route_space_review": route_space("formula-first", "semantic-ai"),
                "execution_plans": [plan("formula-first"), plan("semantic-ai", "ai", 1)],
            }))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            portfolio = json.loads(outputs["portfolio_json"].read_text())
            self.assertEqual(portfolio["selection"]["status"], "pending_human_selection")
            self.assertEqual(portfolio["workflow_status"]["stage"], "route_selection_pending")
            self.assertIn("all_candidate_steps_6_10", portfolio["workflow_status"]["validated"])
            self.assertNotIn("steps_6_10_clay_system_design", portfolio["workflow_status"]["not_yet_complete"])
            self.assertEqual(portfolio["execution_plans"][0]["cost_model"]["scenario_credits"]["1000"], 500)
            self.assertEqual(portfolio["execution_plans"][1]["cost_model"]["scenario_credits"]["1000"], 1500)
            self.assertIn("Eventual target designations", outputs["brief"].read_text())
            self.assertIn("Shared causal design — Steps 0–5", outputs["portfolio"].read_text())
            self.assertIn("### Step 5", outputs["portfolio"].read_text())
            self.assertIn("Complete conditional Steps 6–10", outputs["portfolio"].read_text())
            self.assertIn("Step 11 — assumed assurance policy", outputs["portfolio"].read_text())
            rendered_portfolio = outputs["portfolio"].read_text()
            self.assertIn("Selection does not authorize Clay credits", rendered_portfolio)
            self.assertNotIn("```json", rendered_portfolio)

            selected = select_execution_plan(outputs["portfolio_json"], "formula-first", root / "selected.json",
                                             store.database_path, "Test CEO")
            selected_data = json.loads(selected.read_text())
            self.assertEqual(selected_data["plan_selection"]["status"], "selected")
            self.assertEqual(selected_data["workflow_status"]["stage"], "selected_design_ready_to_freeze")
            saved = store.get(CampaignPlanSelection, selected_data["plan_selection_id"])
            self.assertEqual(saved.selected_plan_id, "formula-first")
            with self.assertRaisesRegex(ValueError, "already has a selected plan"):
                select_execution_plan(outputs["portfolio_json"], "semantic-ai", root / "other.json",
                                      store.database_path, "Test CEO")

    def test_ai_must_explain_why_formula_is_insufficient(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            bad = plan("bad", "ai", 1)
            del bad["decision_steps"][0]["why_formula_is_insufficient"]
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": brief(), "campaign_steps": campaign_steps(campaign, brief()), "causal_review": causal_review(), "route_space_review": route_space("bad", "good"),
                                              "execution_plans": [bad, plan("good")]}))
            with self.assertRaisesRegex(ValueError, "formula is insufficient"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_brief_requires_target_designations_and_freshness(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign = CampaignVersion("Campaign", "Hypothesis", "v1", selection_id="selected")
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            incomplete = brief()
            incomplete["target_designations"] = []
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": incomplete, "campaign_steps": campaign_steps(campaign, brief()), "causal_review": causal_review(), "route_space_review": route_space("a", "b"),
                                              "execution_plans": [plan("a"), plan("b")]}))
            with self.assertRaisesRegex(ValueError, "target_designations"):
                create_execution_plan_portfolio(campaign_path, input_path, root / "review")

    def test_open_ended_45_day_campaign_is_allowed_without_invented_upper_bound(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            campaign_path = root / "campaign.json"
            campaign = CampaignVersion("Persistent vacancy", "Hypothesis", "v1", selection_id="selected")
            campaign_path.write_text(json.dumps(campaign.to_dict()))
            campaign_brief = brief()
            campaign_brief["freshness_rules"] = {"minimum_days_since_posted": 45,
                                                   "maximum_days_since_posted": None}
            input_path = root / "input.json"
            input_path.write_text(json.dumps({"campaign_brief": campaign_brief,
                                              "campaign_steps": campaign_steps(campaign, campaign_brief), "causal_review": causal_review(), "route_space_review": route_space("formula-first", "conditional-ai"),
                                              "execution_plans": [plan("formula-first"), plan("conditional-ai", "ai", 1)]}))
            outputs = create_execution_plan_portfolio(campaign_path, input_path, root / "review")
            self.assertIn("45+ days since posted (no upper limit)", outputs["brief"].read_text())
            self.assertIsNone(json.loads(outputs["brief_json"].read_text())["freshness_rules"]["maximum_days_since_posted"])
