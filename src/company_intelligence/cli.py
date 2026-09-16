"""Small command-line entry point for the controlled end-to-end demonstration."""

from __future__ import annotations

import argparse
from pathlib import Path

from .benchmarks import run_assurance_benchmarks
from .demo import run_demo
from .discovery import create_company_discovery_plan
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
        "discovery-plan", help="create a validated manual Clay company-discovery plan",
    )
    discovery.add_argument("--campaign", type=Path, required=True)
    discovery.add_argument("--input", type=Path, required=True)
    discovery.add_argument("--output-dir", type=Path, default=Path("outputs/company_discovery"))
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


if __name__ == "__main__":
    main()
