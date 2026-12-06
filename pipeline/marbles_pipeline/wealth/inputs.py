"""Readers for the public sources behind the global wealth scale.

All welfare levels are per person per day in 2021 PPP dollars, as PIP reports them. PIP mixes
consumption and income surveys (requirements §10.2); which one each country-year uses is kept.
"""

from __future__ import annotations

import io
import zipfile

import polars as pl

from ..fetch import source_dir

# PIP reports the Channel Islands together; WPP splits them.
PIP_ALIASES = {"CHI": ["JEY", "GGY"]}


def load_population(start: int, end: int) -> pl.DataFrame:
    """WPP total population (1 July) by country and year, plus ISO2 codes for WID."""
    path = source_dir("wpp2024-indicators") / "WPP2024_Demographic_Indicators_Medium.csv.gz"
    df = (
        pl.scan_csv(path, infer_schema_length=20000)
        .filter((pl.col("LocTypeName") == "Country/Area") & pl.col("Time").is_between(start, end))
        .select(
            pl.col("ISO3_code").alias("iso3"),
            pl.col("ISO2_code").alias("iso2"),
            pl.col("Time").alias("year"),
            (pl.col("TPopulation1July") * 1000).alias("pop"),
        )
        .collect()
    )
    return df.sort("iso3", "year")


def load_lineup() -> pl.DataFrame:
    """PIP's estimate for every country and year (1981 → projections), one row per country-year.

    National rows are used; where a country has only an urban series (Argentina) that is used and
    marked, since the urban mean overstates the national one.
    """
    path = source_dir("pip-lineup") / "pip_lineup_2021ppp.csv"
    df = pl.read_csv(path, infer_schema_length=0).select(
        pl.col("country_code").alias("iso3"),
        pl.col("region_code").alias("region"),
        pl.col("reporting_year").cast(pl.Int32).alias("year"),
        pl.col("reporting_level").alias("level"),
        pl.col("welfare_type"),
        pl.col("estimation_type"),
        pl.col("mean").cast(pl.Float64),
        pl.col("median").cast(pl.Float64, strict=False),
        pl.col("headcount").cast(pl.Float64, strict=False),  # share below $3/day (PIP's line)
        pl.col("survey_year").cast(pl.Float64, strict=False),
    )
    national = df.filter(pl.col("level") == "national")
    urban_only = df.filter(
        (pl.col("level") == "urban") & ~pl.col("iso3").is_in(national["iso3"].unique().to_list())
    )
    out = pl.concat([national, urban_only])
    for code, parts in PIP_ALIASES.items():
        src = out.filter(pl.col("iso3") == code)
        out = pl.concat(
            [out.filter(pl.col("iso3") != code)]
            + [src.with_columns(pl.lit(p).alias("iso3")) for p in parts]
        )
    return out.sort("iso3", "year")


def load_shapes() -> pl.DataFrame:
    """Each survey's distribution as 100 percentile means relative to the survey mean.

    One row per country × survey year × welfare type, with ``rel`` a list of 100 floats whose
    mean is 1 (percentile 1 = poorest hundredth of people).
    """
    path = source_dir("pip-percentiles") / "world_100bin_2021ppp.csv"
    df = pl.read_csv(path, infer_schema_length=10000).select(
        pl.col("country_code").alias("iso3"),
        pl.col("year").cast(pl.Int32).alias("survey_year"),
        pl.col("reporting_level").alias("level"),
        "welfare_type",
        pl.col("percentile").cast(pl.Int32),
        pl.col("avg_welfare").cast(pl.Float64),
    )
    has_national = df.filter(pl.col("level") == "national")["iso3"].unique().to_list()
    df = df.filter(
        (pl.col("level") == "national")
        | ((pl.col("level") == "urban") & ~pl.col("iso3").is_in(has_national))
    )
    shapes = (
        df.sort("percentile")
        .group_by("iso3", "survey_year", "welfare_type", "level", maintain_order=True)
        .agg(pl.col("avg_welfare").alias("levels"), pl.len().alias("n"))
        .filter(pl.col("n") == 100)
        .with_columns(
            (pl.col("levels") / pl.col("levels").list.mean()).alias("rel"),
            pl.col("levels").list.mean().alias("survey_mean"),
        )
        .drop("levels", "n")
    )
    for code, parts in PIP_ALIASES.items():
        src = shapes.filter(pl.col("iso3") == code)
        shapes = pl.concat(
            [shapes.filter(pl.col("iso3") != code)]
            + [src.with_columns(pl.lit(p).alias("iso3")) for p in parts]
        )
    return shapes.sort("iso3", "survey_year")


def load_maddison() -> pl.DataFrame:
    """Maddison Project GDP per capita (2011 international dollars) by country and year."""
    path = source_dir("maddison-2023") / "mpd2023_web.xlsx"
    df = pl.read_excel(path, sheet_name="Full data", infer_schema_length=None)
    return (
        df.select(
            pl.col("countrycode").alias("iso3"),
            pl.col("year").cast(pl.Int32),
            pl.col("gdppc").cast(pl.Float64, strict=False),
            pl.col("pop").cast(pl.Float64, strict=False).alias("mpd_pop"),
        )
        .filter(pl.col("gdppc").is_not_null() & (pl.col("year") >= 1900))
        .sort("iso3", "year")
    )


def load_wid_top1(iso2_to_iso3: dict[str, str]) -> pl.DataFrame:
    """Top 1% share of pre-tax national income (WID ``sptinc992j``, ``p99p100``)."""
    path = source_dir("wid") / "wid_all_data.zip"
    frames: list[pl.DataFrame] = []
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            if not (name.startswith("WID_data_") and name.endswith(".csv")):
                continue
            iso2 = name.removeprefix("WID_data_").removesuffix(".csv")
            iso3 = iso2_to_iso3.get(iso2)
            if not iso3:
                continue  # WID regions and aggregates
            raw = zf.read(name)
            df = pl.read_csv(io.BytesIO(raw), separator=";", infer_schema_length=0)
            df = df.filter(
                (pl.col("variable") == "sptinc992j") & (pl.col("percentile") == "p99p100")
            )
            if df.height:
                frames.append(
                    df.select(
                        pl.lit(iso3).alias("iso3"),
                        pl.col("year").cast(pl.Int32),
                        pl.col("value").cast(pl.Float64).alias("top1"),
                    )
                )
    return pl.concat(frames).sort("iso3", "year") if frames else pl.DataFrame()
