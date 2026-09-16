"""Small command-line entry point for the controlled end-to-end demonstration."""

from __future__ import annotations

import argparse
from pathlib import Path

from .benchmarks import run_assurance_benchmarks
from .demo import run_demo


def main() -> None:
    parser = argparse.ArgumentParser(description="System Intelligence v1 demo")
    subcommands = parser.add_subparsers(dest="command", required=True)
    demo = subcommands.add_parser("demo", help="run a controlled Company Intelligence demo")
    demo.add_argument("--output-dir", type=Path, default=Path("outputs/company_intelligence_demo"))
    benchmarks = subcommands.add_parser("benchmarks", help="run controlled assurance-outcome benchmarks")
    benchmarks.add_argument("--output-dir", type=Path, default=Path("outputs/company_intelligence_benchmarks"))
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


if __name__ == "__main__":
    main()
