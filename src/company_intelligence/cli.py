"""Small command-line entry point for the controlled end-to-end demonstration."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .benchmarks import run_assurance_benchmarks
from .campaign_framework import approve_campaign_frame_file, review_campaign_frame_file, start_company_case_file
from .clay_system_design import approve_system_preview, build_clay_system, preview_clay_system
from .catalogue.audit import audit_template
from .catalogue.loader import load_bundled_canonical_catalogue
from .demo import run_demo
from .discovery import create_company_discovery_plan
from .framework_workflow import create_framework_review, create_operator_plan
from .plan_portfolio import create_execution_plan_portfolio, select_execution_plan
from .strategy import (
    create_strategy_review, register_direct_selected_campaign, resume_exact_campaign, select_strategy,
)
from .governance import create_run_manifest
from .evidence_loop import review_returned_evidence
from .pilot_performance import create_pilot_performance_report


def main() -> None:
    parser = argparse.ArgumentParser(description="GTM Outbound Intelligence v1 demo")
    subcommands = parser.add_subparsers(dest="command", required=True)
    demo = subcommands.add_parser("demo", help="run a controlled Company Intelligence demo")
    demo.add_argument("--output-dir", type=Path, default=Path("outputs/company_intelligence_demo"))
    benchmarks = subcommands.add_parser("benchmarks", help="run controlled assurance-outcome benchmarks")
    benchmarks.add_argument("--output-dir", type=Path, default=Path("outputs/company_intelligence_benchmarks"))
    run_declare = subcommands.add_parser("run-declare", help="create an immutable fresh, resume, or audit-only run manifest")
    run_declare.add_argument("--input", type=Path, required=True)
    run_declare.add_argument("--output", type=Path, required=True)
    strategy = subcommands.add_parser("strategy-review", help="create an API-free campaign strategy review")
    strategy.add_argument("--input", type=Path, required=True)
    strategy.add_argument("--run-manifest", type=Path)
    strategy.add_argument("--output-dir", type=Path, default=Path("outputs/strategy_review"))
    select = subcommands.add_parser("strategy-select", help="freeze one stored campaign option")
    select.add_argument("--database", type=Path, required=True)
    select.add_argument("--selection-id", required=True)
    select.add_argument("--campaign-name", required=True)
    select.add_argument("--output", type=Path, default=Path("outputs/strategy_review/selected_campaign.json"))
    direct = subcommands.add_parser("campaign-register", help="save a campaign already chosen by the owner")
    direct.add_argument("--input", type=Path, required=True)
    direct.add_argument("--run-manifest", type=Path)
    direct.add_argument("--output-dir", type=Path, required=True)
    resume = subcommands.add_parser("campaign-resume", help="resume one exact stored campaign version")
    resume.add_argument("--database", type=Path, required=True)
    resume.add_argument("--run-manifest", type=Path, required=True)
    resume.add_argument("--output-dir", type=Path, required=True)
    discovery = subcommands.add_parser(
        "discovery-plan", help="retired: legacy route skipped canonical steps 2–9",
    )
    discovery.add_argument("--campaign", type=Path, required=True)
    discovery.add_argument("--input", type=Path, required=True)
    discovery.add_argument("--output-dir", type=Path, default=Path("outputs/company_discovery"))
    portfolio = subcommands.add_parser(
        "plan-review", help="create a holistic campaign brief and execution-plan portfolio",
    )
    portfolio.add_argument("--campaign", type=Path, required=True)
    portfolio.add_argument("--input", type=Path, required=True)
    portfolio.add_argument("--output-dir", type=Path, default=Path("outputs/plan_review"))
    catalogue_audit = subcommands.add_parser("catalogue-audit-init", help="create an unreviewed full Company/Both catalogue audit scaffold")
    catalogue_audit.add_argument("--output", type=Path, required=True)
    plan_select = subcommands.add_parser("plan-select", help="freeze one reviewed execution plan")
    plan_select.add_argument("--portfolio", type=Path, required=True)
    plan_select.add_argument("--plan-id", required=True)
    plan_select.add_argument("--database", type=Path, required=True)
    plan_select.add_argument("--selected-by", required=True)
    plan_select.add_argument("--output", type=Path, default=Path("outputs/plan_review/selected_plan.json"))
    system_build = subcommands.add_parser("system-build", help="freeze and render the selected complete pre-execution Clay strategy")
    system_build.add_argument("--database", type=Path, required=True)
    system_build.add_argument("--campaign", type=Path, required=True)
    system_build.add_argument("--selected-plan", type=Path, required=True)
    system_build.add_argument("--semantic-review", type=Path, required=True)
    system_build.add_argument("--output-dir", type=Path, required=True)
    system_preview = subcommands.add_parser("system-preview", help="render selected design for semantic review without freezing it")
    system_preview.add_argument("--database", type=Path, required=True)
    system_preview.add_argument("--campaign", type=Path, required=True)
    system_preview.add_argument("--selected-plan", type=Path, required=True)
    system_preview.add_argument("--output-dir", type=Path, required=True)
    preview_approve = subcommands.add_parser("system-preview-approve", help="approve an exact semantic preview for immutable freeze")
    preview_approve.add_argument("--review", type=Path, required=True)
    preview_approve.add_argument("--approved-by", required=True)
    preview_approve.add_argument("--output", type=Path, required=True)
    evidence_review = subcommands.add_parser("evidence-review", help="import returned E, reassess affected C/Y, and record one loop branch")
    evidence_review.add_argument("--database", type=Path, required=True)
    evidence_review.add_argument("--input", type=Path, required=True)
    evidence_review.add_argument("--output-dir", type=Path, required=True)
    pilot_report = subcommands.add_parser("pilot-report", help="calculate empirical pilot performance and route-optimizer inputs")
    pilot_report.add_argument("--database", type=Path, required=True)
    pilot_report.add_argument("--output-dir", type=Path, required=True)
    pilot_report.add_argument("--outcome-labels", type=Path)
    frame_review = subcommands.add_parser("campaign-frame-review", help="validate campaign Steps 0–5 without approval")
    frame_review.add_argument("--database", type=Path, required=True)
    frame_review.add_argument("--campaign-id", required=True)
    frame_review.add_argument("--input", type=Path, required=True)
    frame_approve = subcommands.add_parser("campaign-frame-approve", help="explicitly freeze reviewed campaign Steps 0–5")
    frame_approve.add_argument("--database", type=Path, required=True)
    frame_approve.add_argument("--campaign-id", required=True)
    frame_approve.add_argument("--input", type=Path, required=True)
    frame_approve.add_argument("--approved-by", required=True)
    company_start = subcommands.add_parser("company-start", help="start a named-company case from an approved campaign frame")
    company_start.add_argument("--database", type=Path, required=True)
    company_start.add_argument("--campaign-id", required=True)
    company_start.add_argument("--framework-id", required=True)
    company_start.add_argument("--plan-selection-id", required=True)
    company_start.add_argument("--company-name", required=True)
    company_start.add_argument("--company-url", required=True)
    company_start.add_argument("--budget", type=float, required=True)
    company_start.add_argument("--output", type=Path, required=True)
    framework = subcommands.add_parser("framework-review", help="audit canonical Company Intelligence steps 0–11")
    framework.add_argument("--database", type=Path, required=True)
    framework.add_argument("--campaign", type=Path, required=True)
    framework.add_argument("--case", type=Path, required=True)
    framework.add_argument("--selected-plan", type=Path)
    framework.add_argument("--output-dir", type=Path, default=Path("outputs/framework_review"))
    operator = subcommands.add_parser("operator-plan", help="render a Clay plan only after steps 0–10 pass")
    operator.add_argument("--database", type=Path, required=True)
    operator.add_argument("--campaign", type=Path, required=True)
    operator.add_argument("--case", type=Path, required=True)
    operator.add_argument("--selected-plan", type=Path, required=True)
    operator.add_argument("--output", type=Path, default=Path("outputs/framework_review/operator_plan.md"))
    arguments = parser.parse_args()
    if arguments.command == "demo":
        outputs = run_demo(arguments.output_dir)
        print("Created demo outputs:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "benchmarks":
        outputs = run_assurance_benchmarks(arguments.output_dir)
        print("Created benchmark outputs:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "run-declare":
        path = create_run_manifest(arguments.input, arguments.output)
        print("Created run manifest: {}".format(path))
    if arguments.command == "strategy-review":
        outputs = create_strategy_review(arguments.input, arguments.output_dir, arguments.run_manifest)
        print("Created strategy review:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "strategy-select":
        path = select_strategy(arguments.database, arguments.selection_id, arguments.campaign_name, arguments.output)
        print("Selected campaign: {}".format(path))
    if arguments.command == "campaign-register":
        outputs = register_direct_selected_campaign(
            arguments.input, arguments.output_dir, arguments.run_manifest,
        )
        print("Saved directly selected campaign:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "campaign-resume":
        outputs = resume_exact_campaign(
            arguments.database, arguments.run_manifest, arguments.output_dir,
        )
        print("Resumed exact stored campaign without creating a new version:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "discovery-plan":
        outputs = create_company_discovery_plan(arguments.campaign, arguments.input, arguments.output_dir)
        print("Created company discovery plan:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "plan-review":
        outputs = create_execution_plan_portfolio(arguments.campaign, arguments.input, arguments.output_dir)
        print("Created holistic campaign brief and execution-plan review:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "catalogue-audit-init":
        target = arguments.output
        if target.exists():
            raise ValueError("Catalogue audit output exists; do not overwrite a review")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x") as handle:
            handle.write(json.dumps(audit_template(load_bundled_canonical_catalogue()), indent=2) + "\n")
        print("Created unreviewed catalogue audit scaffold: {}".format(target))
    if arguments.command == "plan-select":
        path = select_execution_plan(arguments.portfolio, arguments.plan_id, arguments.output,
                                     arguments.database, arguments.selected_by)
        print("Selected execution plan: {}".format(path))
    if arguments.command == "system-build":
        outputs = build_clay_system(arguments.database, arguments.campaign, arguments.selected_plan,
                                    arguments.semantic_review, arguments.output_dir)
        print("Created a Clay system design without running Clay:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "system-preview":
        outputs = preview_clay_system(
            arguments.database, arguments.campaign, arguments.selected_plan, arguments.output_dir,
        )
        print("Created a semantic preview without freezing the design:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "system-preview-approve":
        path = approve_system_preview(arguments.review, arguments.approved_by, arguments.output)
        print("Approved semantic preview: {}".format(path))
    if arguments.command == "evidence-review":
        outputs = review_returned_evidence(arguments.database, arguments.input, arguments.output_dir)
        print("Recorded returned E and one assurance-loop branch:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "pilot-report":
        outputs = create_pilot_performance_report(
            arguments.database, arguments.output_dir, arguments.outcome_labels,
        )
        print("Created empirical pilot performance outputs:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "campaign-frame-review":
        result = review_campaign_frame_file(arguments.database, arguments.campaign_id, arguments.input)
        print(json.dumps(result, indent=2))
    if arguments.command == "campaign-frame-approve":
        frame = approve_campaign_frame_file(arguments.database, arguments.campaign_id, arguments.input,
                                            arguments.approved_by)
        print("Approved campaign frame: {} (SHA-256: {})".format(frame.framework_id, frame.content_sha256))
    if arguments.command == "company-start":
        path = start_company_case_file(arguments.database, arguments.campaign_id, arguments.framework_id,
                                       arguments.plan_selection_id,
                                       arguments.company_name, arguments.company_url, arguments.budget, arguments.output)
        print("Started company case: {}".format(path))
    if arguments.command == "framework-review":
        outputs = create_framework_review(arguments.case, arguments.campaign, arguments.output_dir,
                                          arguments.selected_plan, database_path=arguments.database)
        print("Created Company Intelligence step review: {}".format(outputs["review"]))
    if arguments.command == "operator-plan":
        path = create_operator_plan(arguments.case, arguments.campaign, arguments.selected_plan,
                                    arguments.output, database_path=arguments.database)
        print("Created gated operator plan (not credit approval): {}".format(path))


if __name__ == "__main__":
    main()
