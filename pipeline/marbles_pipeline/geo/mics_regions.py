"""MICS survey regions: display names and their match to the stable admin-1 set.

MICS publishes no region boundaries, so each survey's regions are listed here by hand, keyed by
the survey's own region label (``HH7``). A region that is one admin-1 unit names it (``admin1``,
as named in the stable set from Natural Earth); a region that groups several units (Viet Nam's
six socio-economic regions, Algeria's programming regions) has ``admin1=None`` and is shown as
the region itself. Splitting a grouped region into its provinces needs population shares (a
population grid), a later refinement.

Cities that are their own first-level unit but sit inside another unit in Natural Earth (Osh
city, Ashgabat) map to the surrounding unit and keep their own display name.
"""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl

from ..paths import INTERIM_DIR


@dataclass(frozen=True)
class Place:
    label: str  # the survey's HH7 label, matched case-insensitively
    name: str  # short display name
    name_in: str  # as used after "in"/"of": "the Red River Delta", "Baghdad Governorate"
    admin1: str | None = None  # name of the matching unit in the stable admin-1 set, if one


def _gov(label: str, name: str, admin1: str) -> Place:
    return Place(label, name, f"{name} Governorate", admin1)


def _prov(label: str, name: str, admin1: str) -> Place:
    return Place(label, name, f"{name} Province", admin1)


def _group(label: str, name: str, name_in: str | None = None) -> Place:
    return Place(label, name, name_in or f"the {name}")


PLACES: dict[str, list[Place]] = {
    "IRQ": [
        _gov("DUHOK", "Dohuk", "Duhok"), _gov("NAINAWA", "Nineveh", "Nineveh"),
        _gov("SULAIMANIYA", "Sulaymaniyah", "Sulaymaniyah"), _gov("KIRKUK", "Kirkuk", "Kirkuk"),
        _gov("ERBIL", "Erbil", "Erbil"), _gov("DIALA", "Diyala", "Diyala"),
        _gov("ANBAR", "Anbar", "Al Anbar"), _gov("BAGHDAD", "Baghdad", "Baghdad"),
        _gov("BABIL", "Babil", "Babylon"), _gov("KARBALAH", "Karbala", "Karbala"),
        _gov("WASIT", "Wasit", "Wasit"), _gov("SALAHADDIN", "Salah al-Din", "Saladin"),
        _gov("NAJAF", "Najaf", "Najaf"), _gov("QADISYAH", "Al-Qadisiyah", "Al-Qādisiyyah"),
        _gov("MUTHANA", "Muthanna", "Al Muthanna"), _gov("THIQAR", "Dhi Qar", "Dhi Qar"),
        _gov("MISAN", "Maysan", "Maysan"), _gov("BASRAH", "Basra", "Basra"),
    ],
    "LAO": [
        Place("VIENTIANE CAPITAL", "Vientiane Capital", "Vientiane Capital",
              "Vientiane Prefecture"),
        _prov("PHONGSALY", "Phongsaly", "Phongsaly"),
        _prov("LUANGNAMTHA", "Luang Namtha", "Luang Namtha"),
        _prov("OUDOMXAY", "Oudomxay", "Oudomxay"), _prov("BOKEO", "Bokeo", "Bokeo"),
        _prov("LUANGPRABANG", "Luang Prabang", "Luang Prabang"),
        _prov("HUAPHANH", "Houaphanh", "Houaphanh"),
        _prov("XAYABURY", "Xayaboury", "Sainyabuli"),
        _prov("XIENGKHUANG", "Xiangkhouang", "Xiangkhouang"),
        _prov("VIENTIANE", "Vientiane", "Vientiane"),
        _prov("BORIKHAMXAY", "Bolikhamxay", "Bolikhamsai"),
        _prov("KHAMMUAN", "Khammouane", "Khammouane"),
        _prov("SAVANNAKHET", "Savannakhet", "Savannakhet"),
        _prov("SARAVANE", "Salavan", "Salavan"), _prov("SEKONG", "Sekong", "Sekong"),
        _prov("CHAMPASACK", "Champasak", "Champasak"), _prov("ATTAPEU", "Attapeu", "Attapeu"),
        # Xaisomboun (2013) is not in Natural Earth 5.1.2: shown as itself, with no admin-1 unit.
        Place("XAYSOMBOUN", "Xaisomboun", "Xaisomboun Province"),
    ],
    "KGZ": [
        Place("Batken", "Batken", "Batken Region", "Batken"),
        Place("Jalal-Abad", "Jalal-Abad", "Jalal-Abad Region", "Jalal-Abad"),
        Place("Issyk-kul", "Issyk-Kul", "Issyk-Kul Region", "Issyk-Kul"),
        Place("Naryn", "Naryn", "Naryn Region", "Naryn"),
        Place("Osh", "Osh Region", "Osh Region", "Osh"),
        Place("Talas", "Talas", "Talas Region", "Talas"),
        Place("Chui", "Chuy", "Chuy Region", "Chuy"),
        Place("Bishkek c", "Bishkek", "Bishkek", "Bishkek"),
        Place("Osh c", "Osh", "the city of Osh", "Osh"),
    ],
    "TKM": [
        Place("ASHGABAT CITY", "Ashgabat", "Ashgabat", "Ahal"),
        _prov("AKHAL VELAYAT", "Ahal", "Ahal"), _prov("BALKAN VELAYAT", "Balkan", "Balkan"),
        _prov("DASHOGUZ VELAYAT", "Daşoguz", "Daşoguz"), _prov("LEBAP VELAYAT", "Lebap", "Lebap"),
        _prov("MARY VELAYAT", "Mary", "Mary"),
    ],
    "MNG": [
        _group("Western", "Western region"), _group("Khangai", "Khangai region"),
        _group("Central", "Central region"), _group("Eastern", "Eastern region"),
        Place("Ulaanbaatar", "Ulaanbaatar", "Ulaanbaatar", "Ulaanbaatar"),
    ],
    "VNM": [
        _group("RED RIVER DELTA", "Red River Delta"),
        _group("NORTHERN MIDLANDS AND MOUNTAIN", "Northern Midlands and Mountain Areas"),
        _group("NORTH CENTRAL AND CENTRAL COASTAL", "North Central and Central Coastal Areas"),
        _group("CENTRAL HIGHLANDS", "Central Highlands"),
        _group("SOUTH EAST", "South East"),
        _group("MEKONG RIVER DELTA", "Mekong River Delta"),
    ],
    "DZA": [
        _group("NORD CENTRE", "North-Central region"), _group("NORD EST", "North-East region"),
        _group("NORD OUEST", "North-West region"),
        _group("HAUT PLATEAU CENTRE", "Central High Plateaux"),
        _group("HAUT PLATEAU EST", "Eastern High Plateaux"),
        _group("HAUT PLATEAU OUEST", "Western High Plateaux"),
        _group("SUD", "South"),
    ],
    "TUN": [
        _group("DISTRICT TUNIS", "District of Tunis"), _group("NORD EST", "North-East"),
        _group("NORD OUEST", "North-West"), _group("CENTRE EST", "Centre-East"),
        _group("CENTRE OUEST", "Centre-West"), _group("SUD EST", "South-East"),
        _group("SUD OUEST", "South-West"),
    ],
}  # fmt: skip


def places(iso3: str) -> list[Place]:
    if iso3 not in PLACES:
        raise KeyError(f"{iso3}: no MICS region list in geo/mics_regions.py")
    return PLACES[iso3]


def place_index(iso3: str, label: str | None) -> int | None:
    """Index of the place with this survey label (case-insensitive), or None."""
    if label is None:
        return None
    key = label.strip().casefold()
    for i, p in enumerate(places(iso3)):
        if p.label.casefold() == key:
            return i
    return None


def admin1_ids(iso3: str) -> list[str | None]:
    """The stable admin-1 id for each place (None for grouped regions)."""
    path = INTERIM_DIR / "geo" / "admin1.parquet"
    units = pl.read_parquet(path, columns=["iso3", "admin1_id", "name"]).filter(
        pl.col("iso3") == iso3
    )
    by_name = dict(zip(units["name"].to_list(), units["admin1_id"].to_list(), strict=True))
    out: list[str | None] = []
    for p in places(iso3):
        if p.admin1 is None:
            out.append(None)
        elif p.admin1 in by_name:
            out.append(by_name[p.admin1])
        else:
            raise ValueError(f"{iso3}: {p.admin1!r} is not an admin-1 name in the stable set")
    return out
