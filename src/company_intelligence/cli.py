"""Small command-line entry point for the controlled end-to-end demonstration."""

from __future__ import annotations

import argparse
from pathlib import Path

from .benchmarks import run_assurance_benchmarks
from .demo import run_demo
from .discovery import create_company_discovery_plan
from .framework_workflow import create_framework_review, create_operator_plan
from .plan_portfolio import create_execution_plan_portfolio, select_execution_plan
from .strategy import create_strategy_review, select_strategy


def main() -> None:
    parser = argparse.ArgumentParser(description="System Intelligence v1 demo")
    subcommands = parser.add_subparsers(dest="command", required=True)
    demo = subcommands.add_parser("demo", help="run a controlled Company Intelligence demo")
    demo.add_argument("--output-dir", type=Path, default=Path("outputs/company_intelligence_demo"))
    benchmarks = subcommands.add_parser("benchmarks", help="run controlled assurance-outcome benchmarks")
    benchmarks.add_argument("--output-dir", type=Path, default=Path("outputs/company_intelligence_benchmarks"))
    strategy = subcommands.add_parser("strategy-review", help="create an API-free campaign strategy review")
    strategy.add_argument("--input", type=Path, required=True)
    strategy.add_argument("--output-dir", type=Path, default=Path("outputs/strategy_review"))
    select = subcommands.add_parser("strategy-select", help="freeze one stored campaign option")
    select.add_argument("--database", type=Path, required=True)
    select.add_argument("--selection-id", required=True)
    select.add_argument("--campaign-name", required=True)
    select.add_argument("--output", type=Path, default=Path("outputs/strategy_review/selected_campaign.json"))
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
    plan_select = subcommands.add_parser("plan-select", help="freeze one reviewed execution plan")
    plan_select.add_argument("--portfolio", type=Path, required=True)
    plan_select.add_argument("--plan-id", required=True)
    plan_select.add_argument("--output", type=Path, default=Path("outputs/plan_review/selected_plan.json"))
    framework = subcommands.add_parser("framework-review", help="audit canonical Company Intelligence steps 0–11")
    framework.add_argument("--campaign", type=Path, required=True)
    framework.add_argument("--case", type=Path, required=True)
    framework.add_argument("--selected-plan", type=Path)
    framework.add_argument("--output-dir", type=Path, default=Path("outputs/framework_review"))
    operator = subcommands.add_parser("operator-plan", help="render a Clay plan only after steps 0–10 pass")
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
    if arguments.command == "strategy-review":
        outputs = create_strategy_review(arguments.input, arguments.output_dir)
        print("Created strategy review:")
        for label, path in outputs.items():
            print("{}: {}".format(label, path))
    if arguments.command == "strategy-select":
        path = select_strategy(arguments.database, arguments.selection_id, arguments.campaign_name, arguments.output)
        print("Selected campaign: {}".format(path))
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
    if arguments.command == "plan-select":
        path = select_execution_plan(arguments.portfolio, arguments.plan_id, arguments.output)
        print("Selected execution plan: {}".format(path))
    if arguments.command == "framework-review":
        outputs = create_framework_review(arguments.case, arguments.campaign, arguments.output_dir, arguments.selected_plan)
        print("Created Company Intelligence step review: {}".format(outputs["review"]))
    if arguments.command == "operator-plan":
        path = create_operator_plan(arguments.case, arguments.campaign, arguments.selected_plan, arguments.output)
        print("Created gated operator plan (not credit approval): {}".format(path))


if __name__ == "__main__":
    main()
