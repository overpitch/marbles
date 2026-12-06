"""Display names for narrative text (English).

WPP uses formal UN names ("Iran (Islamic Republic of)"). Stories need everyday short names and
the definite article where English uses one ("born in the Philippines"). Names stay neutral
common English short forms; edit here, not in the app.

Later languages will localize by ISO code in the content package; this table is English only.
"""

from __future__ import annotations

SHORT_NAMES: dict[str, str] = {
    "BES": "Bonaire, Sint Eustatius and Saba",
    "BOL": "Bolivia",
    "BRN": "Brunei",
    "COD": "Democratic Republic of the Congo",
    "COG": "Republic of the Congo",
    "FLK": "Falkland Islands",
    "FSM": "Micronesia",
    "HKG": "Hong Kong",
    "IRN": "Iran",
    "KOR": "South Korea",
    "LAO": "Laos",
    "MAC": "Macao",
    "MAF": "Saint Martin",
    "MDA": "Moldova",
    "PRK": "North Korea",
    "PSE": "Palestine",
    "RUS": "Russia",
    "SXM": "Sint Maarten",
    "SYR": "Syria",
    "TWN": "Taiwan",
    "TZA": "Tanzania",
    "USA": "United States",
    "VAT": "Holy See",
    "VEN": "Venezuela",
    "VNM": "Vietnam",
    "WLF": "Wallis and Futuna",
    "XKX": "Kosovo",
}

# Places English names with "the" ("in the Netherlands").
WITH_ARTICLE: frozenset[str] = frozenset(
    {
        "ARE",
        "BHS",
        "CAF",
        "COD",
        "COG",
        "COM",
        "CYM",
        "DOM",
        "FLK",
        "FRO",
        "GBR",
        "GMB",
        "IMN",
        "MDV",
        "MHL",
        "MNP",
        "NLD",
        "PHL",
        "SLB",
        "TCA",
        "USA",
        "VAT",
        "VGB",
        "VIR",
        "COK",
    }
)


def display_name(iso3: str, wpp_name: str) -> dict[str, str]:
    """Returns {"name": short name, "nameIn": name as used after "in"}."""
    name = SHORT_NAMES.get(iso3, wpp_name)
    return {"name": name, "nameIn": f"the {name}" if iso3 in WITH_ARTICLE else name}
