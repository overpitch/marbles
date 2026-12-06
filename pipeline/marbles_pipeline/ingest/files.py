"""Locate and read survey files (Stata, SPSS) from a survey folder or the zips it holds.

Microdata stays under ``data/restricted``: zips are unpacked into a temporary folder there, never
into a system temp directory, and the folder is removed after reading.
"""

from __future__ import annotations

import fnmatch
import tempfile
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import polars as pl
import pyreadstat

from ..paths import RESTRICTED_DIR

ValueLabels = dict[str, dict[int, str]]


def _matches(name: str, pattern: str) -> bool:
    return fnmatch.fnmatch(Path(name).name.lower(), pattern.lower())


def _visible(p: Path, folder: Path) -> bool:
    parts = p.relative_to(folder).parts
    return not any(part.startswith((".", "__MACOSX")) for part in parts)


@contextmanager
def locate(folder: Path, pattern: str) -> Iterator[Path | None]:
    """Yield the one file matching ``pattern`` anywhere under ``folder``, else from a zip there.

    Downloads arrive in different shapes (zips, zips the browser unpacked into nested folders,
    or both side by side), so unpacked files are searched first, at any depth, and zips after.
    """
    direct = [
        p
        for p in sorted(folder.rglob("*"))
        if p.is_file() and _visible(p, folder) and _matches(p.name, pattern)
    ]
    if len(direct) > 1:
        names = [str(p.relative_to(folder)) for p in direct]
        raise ValueError(f"{folder}: several files match {pattern}: {names}")
    if direct:
        yield direct[0]
        return
    zips = [
        p for p in sorted(folder.rglob("*")) if p.suffix.lower() == ".zip" and _visible(p, folder)
    ]
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            members = [m for m in zf.namelist() if _matches(m, pattern) and "__MACOSX" not in m]
            if not members:
                continue
            if len(members) > 1:
                raise ValueError(f"{z.name}: several files match {pattern}: {members}")
            RESTRICTED_DIR.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=RESTRICTED_DIR, prefix=".unzip-") as tmp:
                yield Path(zf.extract(members[0], tmp))
            return
    yield None


# SPSS files from older or non-Latin surveys are often not UTF-8. Try these in order; the first
# that decodes every label is used. Labels matter (regions, education levels), so a wrong but
# "successful" decode of non-ASCII text is possible; the encoding used is reported.
SAV_ENCODINGS = (None, "cp1252", "cp1251", "cp1256", "latin1")


def _sav_encoding(path: Path) -> str | None:
    last: Exception | None = None
    for enc in SAV_ENCODINGS:
        try:
            pyreadstat.read_sav(str(path), metadataonly=True, encoding=enc)
            return enc
        except pyreadstat.ReadstatError as e:
            last = e
    raise ValueError(f"{path.name}: no known text encoding works") from last


def read_stat(path: Path, columns: list[str]) -> tuple[pl.DataFrame, ValueLabels]:
    """Read the named columns that exist (case-insensitive) from a .dta or .sav file.

    Returns lower-cased column names and the value labels of the columns read.
    """
    sav = path.suffix.lower() == ".sav"
    enc = _sav_encoding(path) if sav else None
    if enc:
        print(f"  {path.name}: read with {enc} encoding")
    if sav:
        _, meta = pyreadstat.read_sav(str(path), metadataonly=True, encoding=enc)
    else:
        _, meta = pyreadstat.read_dta(str(path), metadataonly=True)
    by_lower = {c.lower(): c for c in meta.column_names}
    use = [by_lower[c.lower()] for c in columns if c.lower() in by_lower]
    if sav:
        pdf, meta = pyreadstat.read_sav(
            str(path), usecols=use, apply_value_formats=False, encoding=enc
        )
    else:
        pdf, meta = pyreadstat.read_dta(str(path), usecols=use, apply_value_formats=False)
    df = pl.from_pandas(pdf).rename({c: c.lower() for c in use})
    labels: ValueLabels = {
        var.lower(): {int(k): str(v) for k, v in values.items()}
        for var, values in (meta.variable_value_labels or {}).items()
    }
    return df, labels
