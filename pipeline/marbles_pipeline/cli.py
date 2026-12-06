"""Command-line entry point: `uv run marbles-pipeline <stage>`."""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="marbles-pipeline")
    sub = parser.add_subparsers(dest="stage", required=True)

    p_fetch = sub.add_parser("fetch", help="download public sources")
    p_fetch.add_argument("sources", nargs="*", help="source ids (default: all)")

    p_build = sub.add_parser("build", help="build data shards")
    p_build.add_argument("--build", default="2026.0", help="data build id")
    p_build.add_argument("--reference-year", type=int, default=2026)
    p_build.add_argument("--countries", nargs="*", help="ISO3 subset (fixture builds)")
    p_build.add_argument("--out", help="output directory (default: data/build/<build>)")

    args = parser.parse_args()
    if args.stage == "fetch":
        from .fetch import fetch_all

        fetch_all(args.sources or None)
    elif args.stage == "build":
        from .build import build

        build(
            build_id=args.build,
            reference_year=args.reference_year,
            countries=args.countries,
            out=args.out,
        )


if __name__ == "__main__":
    main()
