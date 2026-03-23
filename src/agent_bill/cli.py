from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent-bill")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("demo", help="Run a simulated agent billing demo.")
    subparsers.add_parser("prices", help="List all bundled model prices.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "demo":
        from .demo import run_demo

        run_demo()
        return 0

    if args.command == "prices":
        from .prices import PRICES

        print(f"{'Model':<28} {'Provider':<12} {'Input/1K':>10} {'Output/1K':>10}")
        print("-" * 64)
        for key in sorted(PRICES):
            p = PRICES[key]
            print(f"{p.model:<28} {p.provider:<12} ${p.input_per_1k:>8.5f} ${p.output_per_1k:>8.5f}")
        print(f"\n{len(PRICES)} models available.")
        return 0

    parser.print_help(sys.stderr)  # unreachable with required=True, defensive only
    return 1
