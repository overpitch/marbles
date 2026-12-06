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

    p_geo = sub.add_parser("geo", help="admin-1 boundaries and survey-region crosswalks")
    p_geo.add_argument("action", choices=["fetch", "build"])
    p_geo.add_argument("--countries", nargs="*", help="ISO3 subset")

    p_ing = sub.add_parser("ingest", help="read restricted microdata into harmonized parquet")
    ing = p_ing.add_subparsers(dest="kind", required=True)
    i_dhs = ing.add_parser("dhs", help="data/restricted/dhs/<SurveyId>/")
    i_dhs.add_argument("surveys", nargs="*", help="SurveyIds (default: every folder)")
    i_mics = ing.add_parser("mics", help="data/restricted/mics/<SurveyId>/ (MICS6)")
    i_mics.add_argument("survey")
    i_mics.add_argument("--iso3", required=True)
    i_mics.add_argument("--fieldwork", nargs=2, type=int, required=True, metavar=("FROM", "TO"))
    i_ipums = ing.add_parser("ipums", help="data/restricted/ipums/<extract>/ (CSV extract)")
    i_ipums.add_argument("extract")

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
    elif args.stage == "geo":
        from .geo import run as geo

        (geo.fetch if args.action == "fetch" else geo.build)(args.countries or None)
    elif args.stage == "ingest":
        from .ingest import run as ingest

        if args.kind == "dhs":
            ingest.ingest_dhs(args.surveys or None)
        elif args.kind == "mics":
            ingest.ingest_mics(args.survey, args.iso3, tuple(args.fieldwork))
        else:
            ingest.ingest_ipums(args.extract)


if __name__ == "__main__":
    main()
