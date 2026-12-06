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
    ]
}
