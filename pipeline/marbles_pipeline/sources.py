"""Source registry: every dataset the pipeline reads, with citation and license.

Entries here are copied into the shipped manifest so every number can cite its source.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

_WPP_CSV = "https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/"


@dataclass(frozen=True)
class RemoteFile:
    name: str
    url: str


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    publisher: str
    edition: str
    url: str
    license: str
    citation: str
    files: tuple[RemoteFile, ...] = field(default=())

    def manifest_entry(self) -> dict[str, str]:
        d = asdict(self)
        d.pop("files")
        return d


WPP_CITATION = (
    "United Nations, Department of Economic and Social Affairs, Population Division (2024). "
    "World Population Prospects 2024."
)

SOURCES: dict[str, Source] = {
    s.id: s
    for s in [
        Source(
            id="wpp2024-indicators",
            title="World Population Prospects 2024: Demographic Indicators (medium variant)",
            publisher="UN DESA Population Division",
            edition="2024",
            url="https://population.un.org/wpp/",
            license="CC BY 3.0 IGO",
            citation=WPP_CITATION,
            files=(
                RemoteFile(
                    "WPP2024_Demographic_Indicators_Medium.csv.gz",
                    _WPP_CSV + "WPP2024_Demographic_Indicators_Medium.csv.gz",
                ),
            ),
        ),
        Source(
            id="wpp2024-lifetables",
            title="World Population Prospects 2024: Complete life tables by sex "
            "(estimates 1950-2023, medium-variant projections 2024-2100)",
            publisher="UN DESA Population Division",
            edition="2024",
            url="https://population.un.org/wpp/",
            license="CC BY 3.0 IGO",
            citation=WPP_CITATION,
            files=tuple(
                RemoteFile(
                    f"WPP2024_Life_Table_Complete_Medium_{sex}_{span}.csv.gz",
                    _WPP_CSV + f"WPP2024_Life_Table_Complete_Medium_{sex}_{span}.csv.gz",
                )
                for sex in ("Female", "Male")
                for span in ("1950-2023", "2024-2100")
            ),
        ),
        Source(
            id="geoboundaries-adm1",
            title="geoBoundaries: first-level administrative boundaries (gbOpen ADM1)",
            publisher="William & Mary geoLab",
            edition="current release",
            url="https://www.geoboundaries.org/",
            # Each country's boundaries carry their own license, recorded per country in the
            # admin-1 table; about half are share-alike (ODbL, CC BY-SA).
            license="per country (see admin-1 table)",
            citation=(
                "Runfola, D. et al. (2020) geoBoundaries: A global database of political "
                "administrative boundaries. PLoS ONE 15(4): e0231866."
            ),
        ),
        Source(
            id="dhs-api",
            title="The DHS Program API and Spatial Data Repository: survey list and "
            "subnational survey region boundaries",
            publisher="ICF, The DHS Program",
            edition="retrieved at fetch time (checksums in sources.lock.json)",
            url="https://api.dhsprogram.com/",
            license="The DHS Program terms of use (free, with citation)",
            citation=(
                "ICF. The DHS Program STATcompiler API and Spatial Data Repository. "
                "Funded by USAID. https://api.dhsprogram.com/"
            ),
        ),
    ]
}
