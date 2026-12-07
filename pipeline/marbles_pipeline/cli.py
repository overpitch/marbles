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
    p_build.add_argument(
        "--public",
        action="store_true",
        help="leave out tables from registered microdata (MICS, DHS, IPUMS): for releases",
    )

    p_geo = sub.add_parser("geo", help="admin-1 boundaries and survey-region crosswalks")
    p_geo.add_argument("action", choices=["fetch", "build"])
    p_geo.add_argument("--countries", nargs="*", help="ISO3 subset")

    p_h = sub.add_parser("hands", help="birth hands from harmonized microdata (disclosed)")
    p_h.add_argument("surveys", nargs="*", help="survey ids or ISO3 codes (default: all)")

    p_w = sub.add_parser("wealth", help="global wealth scale (PIP, WID, Maddison)")
    p_w.add_argument("--reference-year", type=int, default=2026)

    sub.add_parser("migration", help="share living abroad by birth country (UN migrant stock)")
    sub.add_parser("schooling", help="schooling attained by cohort (WCDE) and persistence (GDIM)")
    sub.add_parser("fertility", help="children ever born by cohort (WPP, WIC2023, DHS)")
    sub.add_parser("family", help="urban or rural birth and parents' schooling (WUP, WCDE, DHS)")
    p_world = sub.add_parser("world", help="add globe outlines (Natural Earth) to a data build")
    p_world.add_argument("--build", required=True, help="data build id or directory")
    p_v = sub.add_parser("validate", help="calibration report from tools/calibrate.ts tallies")
    p_v.add_argument("--build", required=True, help="data build id")
    sub.add_parser("mortality", help="mortality gradients (DHS published rates, MICS, literature)")

    p_ing = sub.add_parser("ingest", help="read restricted microdata into harmonized parquet")
    ing = p_ing.add_subparsers(dest="kind", required=True)
    i_dhs = ing.add_parser("dhs", help="data/restricted/dhs/<SurveyId>/")
    i_dhs.add_argument("surveys", nargs="*", help="SurveyIds (default: every folder)")
    i_mics = ing.add_parser("mics", help="data/restricted/mics/<folder>/ (MICS6)")
    i_mics.add_argument("folders", nargs="*", help="folder names (default: every folder)")
    i_mics.add_argument("--iso3", help="override for folders not named as UNICEF names them")
    i_mics.add_argument("--fieldwork", nargs=2, type=int, metavar=("FROM", "TO"))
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
            public=args.public,
        )
    elif args.stage == "geo":
        from .geo import run as geo

        (geo.fetch if args.action == "fetch" else geo.build)(args.countries or None)
    elif args.stage == "hands":
        from .hands import run as hands

        hands.build(args.surveys or None)
    elif args.stage == "wealth":
        from .wealth import run as wealth

        wealth.build(args.reference_year)
    elif args.stage == "migration":
        from .migration import run as migration

        migration.build()
    elif args.stage == "world":
        from pathlib import Path

        from . import world
        from .paths import BUILD_DIR

        d = Path(args.build) if "/" in args.build else BUILD_DIR / args.build
        print(world.add_to_build(d))
    elif args.stage == "validate":
        from . import validate

        for path in validate.run(args.build):
            print(path)
    elif args.stage == "fertility":
        from .fertility import run as fertility

        for path in fertility.build():
            print(path)
    elif args.stage == "family":
        from .family import run as family

        for path in family.build():
            print(path)
    elif args.stage == "schooling":
        from .schooling import run as schooling

        for path in schooling.build():
            print(path)
    elif args.stage == "mortality":
        from .mortality import run as mortality

        mortality.build()
    elif args.stage == "ingest":
        from .ingest import run as ingest

        if args.kind == "dhs":
            ingest.ingest_dhs(args.surveys or None)
        elif args.kind == "mics":
            fw = tuple(args.fieldwork) if args.fieldwork else None
            ingest.ingest_mics(args.folders or None, args.iso3, fw)
        else:
            ingest.ingest_ipums(args.extract)


if __name__ == "__main__":
    main()
