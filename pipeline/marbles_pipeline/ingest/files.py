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


@contextmanager
def locate(folder: Path, pattern: str) -> Iterator[Path | None]:
    """Yield the one file matching ``pattern`` in ``folder`` (or in a zip there), else None."""
    direct = [p for p in folder.iterdir() if _matches(p.name, pattern)]
    if len(direct) > 1:
        raise ValueError(f"{folder}: several files match {pattern}: {[p.name for p in direct]}")
    if direct:
        yield direct[0]
        return
    for z in sorted(folder.glob("*.[zZ][iI][pP]")):
        with zipfile.ZipFile(z) as zf:
            members = [m for m in zf.namelist() if _matches(m, pattern)]
            if not members:
                continue
            RESTRICTED_DIR.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=RESTRICTED_DIR, prefix=".unzip-") as tmp:
                yield Path(zf.extract(members[0], tmp))
            return
    yield None


def read_stat(path: Path, columns: list[str]) -> tuple[pl.DataFrame, ValueLabels]:
    """Read the named columns that exist (case-insensitive) from a .dta or .sav file.

    Returns lower-cased column names and the value labels of the columns read.
    """
    reader = pyreadstat.read_sav if path.suffix.lower() == ".sav" else pyreadstat.read_dta
    _, meta = reader(str(path), metadataonly=True)
    by_lower = {c.lower(): c for c in meta.column_names}
    use = [by_lower[c.lower()] for c in columns if c.lower() in by_lower]
    pdf, meta = reader(str(path), usecols=use, apply_value_formats=False)
    df = pl.from_pandas(pdf).rename({c: c.lower() for c in use})
    labels: ValueLabels = {
        var.lower(): {int(k): str(v) for k, v in values.items()}
        for var, values in (meta.variable_value_labels or {}).items()
    }
    return df, labels
