"""Source registry: every dataset the pipeline reads, with citation and license.

Entries here are copied into the shipped manifest so every number can cite its source.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

_WPP_CSV = "https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/"
_ZENODO = "https://zenodo.org/api/records/"
_IMS = "https://www.un.org/development/desa/pd/sites/www.un.org.development.desa.pd/files/"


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
            id="wpp2024-population",
            title="World Population Prospects 2024: Population by 5-year age group and sex "
            "(estimates 1950-2023, medium-variant projections 2024-2100)",
            publisher="UN DESA Population Division",
            edition="2024",
            url="https://population.un.org/wpp/",
            license="CC BY 3.0 IGO",
            citation=WPP_CITATION,
            files=(
                RemoteFile(
                    "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz",
                    _WPP_CSV + "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz",
                ),
            ),
        ),
        Source(
            id="wpp2024-fertility",
            title="World Population Prospects 2024: Fertility by 5-year age group of mother "
            "(estimates 1950-2023, medium-variant projections 2024-2100)",
            publisher="UN DESA Population Division",
            edition="2024",
            url="https://population.un.org/wpp/",
            license="CC BY 3.0 IGO",
            citation=WPP_CITATION,
            files=(
                RemoteFile(
                    "WPP2024_Fertility_by_Age5.csv.gz",
                    _WPP_CSV + "WPP2024_Fertility_by_Age5.csv.gz",
                ),
            ),
        ),
        Source(
            id="un-ims2024",
            title="International Migrant Stock 2024: migrants by destination, origin and sex "
            "(1990-2024)",
            publisher="UN DESA Population Division",
            edition="2024",
            url="https://www.un.org/development/desa/pd/content/international-migrant-stock",
            license="CC BY 3.0 IGO",
            citation=(
                "United Nations, Department of Economic and Social Affairs, Population Division "
                "(2024). International Migrant Stock 2024."
            ),
            files=(
                RemoteFile(
                    "undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx",
                    _IMS + "undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx",
                ),
            ),
        ),
        Source(
            id="un-ims2020-age",
            title="International Migrant Stock 2020: migrants by age, sex and destination "
            "(1990-2020)",
            publisher="UN DESA Population Division",
            edition="2020",
            url="https://www.un.org/development/desa/pd/content/international-migrant-stock",
            license="CC BY 3.0 IGO",
            citation=(
                "United Nations, Department of Economic and Social Affairs, Population Division "
                "(2020). International Migrant Stock 2020."
            ),
            files=(
                RemoteFile(
                    "undesa_pd_2020_ims_stock_by_age_sex_and_destination.xlsx",
                    _IMS + "undesa_pd_2020_ims_stock_by_age_sex_and_destination.xlsx",
                ),
            ),
        ),
        Source(
            id="wic2023-backprojection",
            title="Reconstructed population by age, sex and educational attainment for 185 "
            "countries and areas, 1950-2020 (WIC2023 back-projection), version 2",
            publisher="Wittgenstein Centre for Demography and Global Human Capital (IIASA, "
            "OeAW, University of Vienna)",
            edition="V02 (2026-11-06)",
            url="https://doi.org/10.5281/zenodo.24003895",
            license="CC BY 4.0",
            citation=(
                "KC, S., Mamolo, M., Durowaa-Boateng, A., Potančoková, M. and Goujon, A. (2026). "
                "Reconstructed population by age, sex and educational attainment for 185 "
                "countries and areas, 1950-2020 (WIC2023 back-projection), version 2 [Data set]. "
                "Zenodo. https://doi.org/10.5281/zenodo.24003895. Methods: IIASA Working Paper "
                "WP-26-006."
            ),
            files=(
                RemoteFile(
                    "BPJresult_AGE_V02.csv",
                    _ZENODO + "24003895/files/BPJresult_AGE_V02.csv/content",
                ),
            ),
        ),
        Source(
            id="wic2023-projections",
            title="Wittgenstein Center (WIC) Population and Human Capital Projections - 2023, "
            "version V15: SSP2 (medium) projection by age, sex and education, 2020-2100",
            publisher="Wittgenstein Centre for Demography and Global Human Capital (IIASA, "
            "OeAW, University of Vienna)",
            edition="V15 (WIC3.005)",
            url="https://doi.org/10.5281/zenodo.20447835",
            license="CC BY 4.0",
            citation=(
                "KC, S., Moradhvaj, Potančoková, M., Adhikari, S., Yildiz, D., Mamolo, M., "
                "Sobotka, T., Zeman, K., Abel, G., Lutz, W. & Goujon, A. (2024). Wittgenstein "
                "Center (WIC) Population and Human Capital Projections - 2023 (V15) [Data set]. "
                "Zenodo. https://doi.org/10.5281/zenodo.14718294"
            ),
            files=(
                RemoteFile(
                    "PROJresult_AGE_SSP2_V15.csv",
                    _ZENODO + "20447835/files/PROJresult_AGE_SSP2_V15.csv/content",
                ),
                RemoteFile(
                    "Recode dictionary.csv",
                    _ZENODO + "20447835/files/Recode%20dictionary.csv/content",
                ),
                RemoteFile(
                    "ASFR_AE_SSPs_V15.csv",
                    _ZENODO + "20447835/files/ASFR_AE_SSPs_V15.csv/content",
                ),
            ),
        ),
        Source(
            id="gdim-2023",
            title="Global Database on Intergenerational Mobility (GDIM), version 3",
            publisher="World Bank",
            edition="2023-03",
            url="https://datacatalog.worldbank.org/search/dataset/0050771",
            license="CC BY 4.0",
            citation=(
                "GDIM. 2023. Global Database on Intergenerational Mobility. Development Research "
                "Group, World Bank. Washington, D.C.: World Bank Group. (van der Weide, R., "
                "Lakner, C., Mahler, D. G., Narayan, A., and Gupta, R. (2024). "
                "Intergenerational mobility around the world: A new database. Journal of "
                "Development Economics 166.)"
            ),
            files=(
                RemoteFile(
                    "GDIM_2023_03.csv",
                    "https://datacatalogfiles.worldbank.org/ddh-published/0050771/3/DR0065670/"
                    "GDIM_2023_03.csv",
                ),
            ),
        ),
        Source(
            id="gdim-income-2025",
            title="Global Database on Intergenerational Income Mobility",
            publisher="World Bank",
            edition="2025-06",
            url="https://datacatalog.worldbank.org/search/dataset/0066878",
            license="CC BY 4.0",
            citation=(
                "Munoz, E. and van der Weide, R. (2025). Intergenerational Income Mobility around "
                "the World: A New Database. Policy Research Working Paper 11166, World Bank, "
                "Washington, D.C."
            ),
            files=(
                RemoteFile(
                    "IGE_Munoz_VanderWeide_June2025.dta",
                    "https://datacatalogfiles.worldbank.org/ddh-published/0066878/DR0095414/"
                    "IGE_Munoz_VanderWeide_June2025.dta",
                ),
            ),
        ),
        Source(
            id="natural-earth-admin0",
            title="Natural Earth: Admin 0 countries, 1:50m",
            publisher="Natural Earth",
            edition="5.1.2",
            url="https://www.naturalearthdata.com/",
            license="public domain",
            citation=(
                "Made with Natural Earth. Free vector and raster map data @ naturalearthdata.com."
            ),
            files=(
                RemoteFile(
                    "ne_50m_admin_0_countries.geojson",
                    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/"
                    "geojson/ne_50m_admin_0_countries.geojson",
                ),
            ),
        ),
        Source(
            id="natural-earth-admin1",
            title="Natural Earth: Admin 1 states and provinces, 1:10m",
            publisher="Natural Earth",
            edition="5.1.2",
            url="https://www.naturalearthdata.com/",
            license="public domain",
            citation=(
                "Made with Natural Earth. Free vector and raster map data @ naturalearthdata.com."
            ),
            files=(
                RemoteFile(
                    "ne_10m_admin_1_states_provinces.geojson",
                    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/"
                    "geojson/ne_10m_admin_1_states_provinces.geojson",
                ),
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
        Source(
            id="dhs-statcompiler-ceb",
            title="The DHS Program STATcompiler: women aged 45-49 by number of children ever "
            "born, all surveys",
            publisher="ICF, The DHS Program",
            edition="retrieved at fetch time (checksums in sources.lock.json)",
            url="https://www.statcompiler.com/",
            license="The DHS Program terms of use (free, with citation)",
            citation=(
                "ICF, 2026. The DHS Program STATcompiler. Funded by USAID. "
                "http://www.statcompiler.com. Indicators FE_CEBA_W_CH0 to FE_CEBA_W_C10 and "
                "FE_CEBA_W_MNC, women aged 45-49, all surveys."
            ),
        ),
        Source(
            id="dhs-statcompiler",
            title="The DHS Program STATcompiler: infant and child mortality by household wealth "
            "quintile and by urban or rural residence (ten years before each survey)",
            publisher="ICF, The DHS Program",
            edition="retrieved at fetch time (checksum in sources.lock.json)",
            url="https://www.statcompiler.com/",
            license="The DHS Program terms of use (free, with citation)",
            citation=(
                "ICF, 2026. The DHS Program STATcompiler. Funded by USAID. "
                "http://www.statcompiler.com. Indicators CM_ECMR_C_IMR and CM_ECMR_C_CMR by "
                "wealth quintile and by residence, all surveys."
            ),
        ),
        Source(
            id="dhs-statcompiler-family",
            title="The DHS Program STATcompiler: household population by wealth quintile and "
            "residence, and women's and men's schooling by wealth quintile, all surveys",
            publisher="ICF, The DHS Program",
            edition="retrieved at fetch time (checksums in sources.lock.json)",
            url="https://www.statcompiler.com/",
            license="The DHS Program terms of use (free, with citation)",
            citation=(
                "ICF, 2026. The DHS Program STATcompiler. Funded by USAID. "
                "http://www.statcompiler.com. Indicators HC_WIXQ_P_LOW to HC_WIXQ_P_HGH by "
                "residence, ED_EDUC_W_* and ED_EDUC_M_* by wealth quintile, all surveys."
            ),
        ),
        Source(
            id="dhs-statcompiler-tfr",
            title="The DHS Program STATcompiler: total fertility rate by household wealth "
            "quintile (three years before each survey)",
            publisher="ICF, The DHS Program",
            edition="retrieved at fetch time (checksum in sources.lock.json)",
            url="https://www.statcompiler.com/",
            license="The DHS Program terms of use (free, with citation)",
            citation=(
                "ICF, 2026. The DHS Program STATcompiler. Funded by USAID. "
                "http://www.statcompiler.com. Indicator FE_FRTR_W_TFR by wealth quintile, "
                "all surveys."
            ),
        ),
        Source(
            id="wup2025-urban",
            title="World Urbanization Prospects 2025: urban and rural population by national "
            "definitions, 1950-2050",
            publisher="UN DESA Population Division",
            edition="2025",
            url="https://population.un.org/wup/",
            license="CC BY 3.0 IGO",
            citation=(
                "United Nations, Department of Economic and Social Affairs, Population Division "
                "(2025). World Urbanization Prospects: The 2025 Revision, Online Edition."
            ),
            files=(
                RemoteFile(
                    "WUP2025-DB-National-Definitions-Population-Data.csv.gz",
                    "https://population.un.org/wup/assets/Download/Countries%20and%20Aggregates/"
                    "WUP2025-DB-National-Definitions-Population-Data.csv.gz",
                ),
            ),
        ),
        Source(
            id="wb-gbmd",
            title="Global Bilateral Migration Database: migrant stocks by origin, destination "
            "and sex, 1960-2000",
            publisher="World Bank",
            edition="DataBank export (checksum in sources.lock.json)",
            url="https://databank.worldbank.org/source/global-bilateral-migration",
            license="CC BY 4.0",
            citation=(
                "Özden, Ç., Parsons, C. R., Schiff, M. and Walmsley, T. L. (2011). Where on "
                "Earth is Everybody? The Evolution of Global Bilateral Migration 1960-2000. "
                "World Bank Economic Review 25(1): 12-56. Data: World Bank, Global Bilateral "
                "Migration Database."
            ),
        ),
        Source(
            id="broadbent-2026",
            title="Childhood socioeconomic circumstances and adult mortality: a systematic "
            "review and meta-analysis",
            publisher="The Lancet Public Health",
            edition="vol. 11, no. 10 (2026)",
            url="https://doi.org/10.1016/S2468-2667(26)00187-8",
            license="CC BY 4.0",
            citation=(
                "Broadbent, P., Carr, A., Igelström, E., Calderon, M., Hainey, K., Campbell, M. "
                "et al. (2026) Childhood socioeconomic circumstances and adult mortality: a "
                "systematic review and meta-analysis. Lancet Public Health 11(10): e753-e766."
            ),
        ),
        Source(
            id="pip-percentiles",
            title="Poverty and Inequality Platform: Percentiles (survey years, 2021 PPP)",
            publisher="World Bank",
            edition="2026-09",
            url="https://datacatalog.worldbank.org/search/dataset/0063646",
            license="CC BY 4.0",
            citation="World Bank (2026). Poverty and Inequality Platform (PIP): Percentiles.",
            files=(
                RemoteFile(
                    "world_100bin_2021ppp.csv",
                    "https://datacatalogfiles.worldbank.org/ddh-published/0063646/DR0090357/"
                    "world_100bin.csv",
                ),
            ),
        ),
        Source(
            id="pip-lineup",
            title="Poverty and Inequality Platform: country estimates for every year "
            "(line-up, 2021 PPP)",
            publisher="World Bank",
            edition="retrieved at fetch time (checksum in sources.lock.json)",
            url="https://pip.worldbank.org/",
            license="CC BY 4.0",
            citation="World Bank (2026). Poverty and Inequality Platform. pip.worldbank.org",
            files=(
                RemoteFile(
                    "pip_lineup_2021ppp.csv",
                    "https://api.worldbank.org/pip/v1/pip?country=all&year=all&fill_gaps=true"
                    "&povline=3&format=csv&ppp_version=2021",
                ),
            ),
        ),
        Source(
            id="maddison-2023",
            title="Maddison Project Database 2023: GDP per capita",
            publisher="Groningen Growth and Development Centre",
            edition="2023",
            url="https://www.rug.nl/ggdc/historicaldevelopment/maddison/releases/maddison-project-database-2023",
            license="CC BY 4.0",
            citation=(
                "Bolt, J. and van Zanden, J. L. (2024). Maddison style estimates of the "
                "evolution of the world economy: A new 2023 update. Journal of Economic "
                "Surveys, 1-41."
            ),
            files=(
                RemoteFile("mpd2023_web.xlsx", "https://dataverse.nl/api/access/datafile/421302"),
            ),
        ),
        Source(
            id="wid",
            title="World Inequality Database: top 1% pre-tax national income shares",
            publisher="World Inequality Lab",
            edition="retrieved at fetch time (checksum in sources.lock.json)",
            url="https://wid.world/",
            license="CC BY 4.0",
            citation="World Inequality Database (2026). https://wid.world",
            files=(
                RemoteFile("wid_all_data.zip", "https://wid.world/bulk_download/wid_all_data.zip"),
            ),
        ),
        # Registered microdata: downloaded by hand (README), never redistributed. Only tables
        # that passed the disclosure stage are derived from it.
        Source(
            id="unicef-mics",
            title="Multiple Indicator Cluster Surveys (MICS6): birth histories and household "
            "rosters, as aggregated tables",
            publisher="UNICEF and national statistical offices",
            edition="per survey (listed in each country's data)",
            url="https://mics.unicef.org/surveys",
            license="UNICEF MICS terms of use (registered access; aggregated results only)",
            citation=(
                "UNICEF and the national statistical offices of each survey country. Multiple "
                "Indicator Cluster Surveys, round 6. https://mics.unicef.org/surveys"
            ),
        ),
    ]
}
